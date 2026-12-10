"""Automatic invoices that follow a booking (billing setting "Create the invoice when a booking is
marked booked").

- Booked: an invoice is made from the agreed made-in-app quotation when its items add up to the
  booking total, else one line for the booking total with the quotation's (or the letterhead's
  default) GST. Payments already received for the booking count towards it.
- Booking total changed: an invoice still managed automatically is revised (same number, the old
  version kept); one edited by hand is left alone and flagged as "booking changed".
- Booking cancelled: an automatic invoice with no payments is cancelled.

These run as studio policy inside the booking action's transaction and never commit themselves.
"""

import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.features.audit import service as audit
from app.features.billing import gst, schemas
from app.features.billing import service as billing
from app.features.billing.models import BusinessProfile, Invoice, InvoiceRevision, InvoiceStatus, TaxMode
from app.features.bookings.models import Order, OrderStatus
from app.features.studios.dependencies import StudioContext


def _today(ctx: StudioContext) -> datetime:
    return datetime.now(ZoneInfo(ctx.studio.timezone or "Asia/Kolkata"))


async def _invoice_data(
    db: AsyncSession, ctx: StudioContext, order: Order, profile: BusinessProfile
) -> schemas.InvoiceIn | None:
    """What the booking's invoice should say now; None when it can't be made automatically."""
    from app.features.billing import documents

    quotation_id, content = await documents.order_quote_content(db, ctx, order.id)
    lines: list[schemas.LineIn] = []
    rate: float
    if content is not None:
        mode, rate = content.tax_mode, content.gst_rate
        total_only = documents.price_display(content, ctx.studio) == "total_only"
        quoted = documents.content_lines(content, total_only=total_only)
        if quoted and sum(li.quantity * li.unit_price_paise for li in quoted) == order.total_amount_paise:
            lines = quoted
    else:
        mode, rate = TaxMode(profile.default_tax_mode), profile.default_gst_rate
    if not lines:
        description = " - ".join(x for x in (order.package_name, order.title) if x)
        lines = [
            schemas.LineIn(
                description=description[:300],
                unit_price_paise=order.total_amount_paise,
                gst_rate=rate if mode != TaxMode.NONE else 0,
            )
        ]
    if billing.tax_needs_state(ctx, mode, profile):
        return None  # GST needs the letterhead's state; the studio invoices by hand instead
    return schemas.InvoiceIn(
        business_profile_id=profile.id,
        client_id=order.client_id,
        order_id=order.id,
        quotation_id=quotation_id,
        issue_date=_today(ctx).date(),
        tax_mode=mode,
        lines=lines,
    )


async def _issued(db: AsyncSession, order_id: uuid.UUID) -> list[Invoice]:
    return list(
        await db.scalars(
            select(Invoice)
            .where(Invoice.order_id == order_id, Invoice.status == InvoiceStatus.ISSUED)
            .options(selectinload(Invoice.lines))
            .order_by(Invoice.created_at)
        )
    )


def _audit(db: AsyncSession, ctx: StudioContext, action: str, invoice: Invoice, **data: object) -> None:
    audit.record(
        db,
        action,
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="invoice",
        entity_id=invoice.id,
        data={"number": invoice.number, **data},
    )


async def on_order_booked(db: AsyncSession, ctx: StudioContext, order: Order) -> Invoice | None:
    """Creates the booking's invoice, unless the studio turned this off or it already has one."""
    if not ctx.studio.auto_invoice_on_booking or order.total_amount_paise <= 0:
        return None
    if await _issued(db, order.id):
        return None
    profile = await billing.default_profile(db, ctx)
    data = await _invoice_data(db, ctx, order, profile)
    if data is None:
        return None
    place = profile.state_code or "00"
    invoice = Invoice(
        studio_id=ctx.studio_id,
        business_profile_id=profile.id,
        client_id=order.client_id,
        order_id=order.id,
        quotation_id=data.quotation_id,
        number=await billing._next_invoice_number(db, profile.id),
        issue_date=data.issue_date,
        place_of_supply=place,
        tax_mode=data.tax_mode,
        status=InvoiceStatus.ISSUED,
        version=1,
        auto_managed=True,
        source_total_paise=order.total_amount_paise,
        look=billing.invoice_look_now(ctx.studio),
    )
    billing._apply_lines(invoice, data, intra_state=billing.intra_state(ctx, place, profile))
    db.add(invoice)
    await db.flush()
    await billing.link_open_payments(db, invoice)
    _audit(db, ctx, "invoice.auto_created", invoice)
    return invoice


async def on_order_total_changed(db: AsyncSession, ctx: StudioContext, order: Order) -> None:
    """Keeps an automatic invoice in step with the booking total."""
    invoices = await _issued(db, order.id)
    if not invoices:
        if order.status in (OrderStatus.CONFIRMED, OrderStatus.COMPLETED):
            await on_order_booked(db, ctx, order)
        return
    if len(invoices) != 1:
        return
    invoice = invoices[0]
    if not invoice.auto_managed or invoice.source_total_paise == order.total_amount_paise:
        return
    if order.total_amount_paise <= 0:
        return  # left as is; the invoice page shows that the booking changed
    profile = await db.get_one(BusinessProfile, invoice.business_profile_id)
    data = await _invoice_data(db, ctx, order, profile)
    if data is None:
        return
    place = invoice.place_of_supply
    amounts = [
        gst.line_amounts(li.quantity, li.unit_price_paise, li.gst_rate, data.tax_mode) for li in data.lines
    ]
    new_total = gst.totals(amounts, intra_state=billing.intra_state(ctx, place, profile)).total_paise
    paid = (await billing.paid_by_invoice(db, [invoice.id])).get(invoice.id, 0)
    if paid > new_total:
        return  # more already received than the new total; the studio sorts this out by hand
    db.add(
        InvoiceRevision(
            invoice_id=invoice.id,
            version=invoice.version,
            snapshot=billing._snapshot(invoice),
            created_by=ctx.user.id,
        )
    )
    invoice.tax_mode = data.tax_mode
    invoice.quotation_id = data.quotation_id or invoice.quotation_id
    invoice.version += 1
    invoice.source_total_paise = order.total_amount_paise
    billing._apply_lines(invoice, data, intra_state=billing.intra_state(ctx, place, profile))
    await db.flush()
    await billing.link_open_payments(db, invoice)
    _audit(db, ctx, "invoice.auto_revised", invoice, version=invoice.version)


async def on_order_cancelled(db: AsyncSession, ctx: StudioContext, order: Order) -> None:
    """Cancels automatic invoices nothing has been paid against."""
    invoices = [inv for inv in await _issued(db, order.id) if inv.auto_managed]
    paid = await billing.paid_by_invoice(db, [inv.id for inv in invoices])
    for inv in invoices:
        if paid.get(inv.id, 0) == 0:
            inv.status = InvoiceStatus.CANCELLED
            _audit(db, ctx, "invoice.auto_cancelled", inv)
