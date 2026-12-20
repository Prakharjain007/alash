"""Billing: letterheads, passcode lock, invoices (GST, numbering, revisions), payments with
receipts, expenses (booking, general, crew and team pay), client account book and summary.

Read access needs FINANCE_READ; changes need BILLING_MANAGE. When the studio has set a
billing passcode, every billing endpoint also needs the session to be unlocked (15 idle minutes).
"""

import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core import rate_limit, security
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.pagination import Page, PageParams
from app.core.permissions import Capability
from app.core.region import format_money, region_of
from app.features.audit import service as audit
from app.features.auth.models import AuthSession, User
from app.features.billing import gst, schemas
from app.features.billing.images import screenshot_bytes as proof_bytes
from app.features.billing.models import (
    BusinessProfile,
    CreditNote,
    Expense,
    Invoice,
    InvoiceLine,
    InvoiceRevision,
    InvoiceStatus,
    Payment,
    PaymentMethod,
    TaxMode,
)
from app.features.bookings.models import Order
from app.features.clients.models import Client
from app.features.crew.models import CrewMember
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Membership, MembershipStatus, Studio
from app.integrations.storage import get_storage, sniff_image

UNLOCK_WINDOW = timedelta(minutes=15)


def _now() -> datetime:
    return datetime.now(UTC)


# --- access -------------------------------------------------------------------------------


def require_read(ctx: StudioContext) -> None:
    ctx.require(Capability.FINANCE_READ)


def require_manage(ctx: StudioContext) -> None:
    ctx.require(Capability.BILLING_MANAGE)


async def ensure_unlocked(db: AsyncSession, ctx: StudioContext, session: AuthSession) -> None:
    """Raises 403 `billing_locked` unless no passcode is set or this session unlocked recently.
    Each successful check slides the window forward (relock after 15 idle minutes)."""
    if not ctx.studio.billing_passcode_hash:
        return
    now = _now()
    if session.billing_unlocked_until is None or session.billing_unlocked_until < now:
        raise ForbiddenError("Enter the billing passcode to continue.", code="billing_locked")
    session.billing_unlocked_until = now + UNLOCK_WINDOW
    await db.commit()


async def lock_status(ctx: StudioContext, session: AuthSession) -> schemas.LockStatus:
    until = session.billing_unlocked_until
    return schemas.LockStatus(
        passcode_set=ctx.studio.billing_passcode_hash is not None,
        unlocked_until=until if until and until > _now() else None,
    )


async def unlock(
    db: AsyncSession, ctx: StudioContext, session: AuthSession, passcode: str
) -> schemas.LockStatus:
    require_read(ctx)
    await rate_limit.hit(f"billing-unlock:{session.id}", limit=5, window_seconds=900)
    if not ctx.studio.billing_passcode_hash:
        return await lock_status(ctx, session)
    if not security.verify_password(ctx.studio.billing_passcode_hash, passcode):
        audit.record(db, "billing.unlock_failed", actor_user_id=ctx.user.id, studio_id=ctx.studio_id)
        await db.commit()
        raise UnprocessableError("That passcode is incorrect.", code="wrong_passcode")
    session.billing_unlocked_until = _now() + UNLOCK_WINDOW
    await db.commit()
    return await lock_status(ctx, session)


async def lock_now(db: AsyncSession, session: AuthSession) -> None:
    session.billing_unlocked_until = None
    await db.commit()


async def billing_settings(ctx: StudioContext) -> schemas.BillingSettings:
    require_read(ctx)
    return schemas.BillingSettings(
        auto_invoice_on_booking=ctx.studio.auto_invoice_on_booking,
        quote_price_display=price_display_of(ctx.studio),
    )


def price_display_of(studio: Studio) -> schemas.PriceDisplay:
    """The studio's default for showing quotation prices (itemised unless set to total only)."""
    return "total_only" if studio.quote_price_display == "total_only" else "itemised"


async def save_billing_settings(
    db: AsyncSession, ctx: StudioContext, data: schemas.BillingSettingsIn
) -> schemas.BillingSettings:
    require_manage(ctx)
    ctx.studio.auto_invoice_on_booking = data.auto_invoice_on_booking
    if data.quote_price_display is not None:
        ctx.studio.quote_price_display = data.quote_price_display
    audit.record(
        db,
        "billing.settings_saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
        data={
            "auto_invoice_on_booking": data.auto_invoice_on_booking,
            "quote_price_display": ctx.studio.quote_price_display,
        },
    )
    await db.commit()
    return await billing_settings(ctx)


def invoice_layout_of(studio: Studio) -> schemas.InvoiceLayout:
    try:
        return schemas.InvoiceLayout.model_validate(studio.invoice_layout or {})
    except ValueError:  # an old design that no longer fits: ours
        return schemas.InvoiceLayout()


def invoice_look_now(studio: Studio) -> dict[str, Any]:
    """The look a newly issued invoice keeps (Invoice.look)."""
    return {"layout": invoice_layout_of(studio).model_dump(mode="json"), "brand": studio.brand_color}


async def invoice_design(ctx: StudioContext) -> schemas.InvoiceDesign:
    require_read(ctx)
    return schemas.InvoiceDesign(layout=invoice_layout_of(ctx.studio))


async def require_builder(db: AsyncSession, ctx: StudioContext) -> None:
    """A new own design (template look, colours, fonts) needs the builder in the plan or as an
    add-on. Standard quotations and GST invoices are on every plan; a design already saved keeps
    working."""
    from app.features.subscriptions import entitlements

    await entitlements.require(db, ctx.studio_id, entitlements.Feature.DOCUMENT_BUILDER)


async def save_invoice_design(
    db: AsyncSession, ctx: StudioContext, data: schemas.InvoiceDesign
) -> schemas.InvoiceDesign:
    """How every invoice prints (also invoices already made: they're drawn when opened)."""
    require_manage(ctx)
    if data.layout.design is not None and data.layout.design.model_dump(mode="json") != (
        (ctx.studio.invoice_layout or {}).get("design")
    ):
        await require_builder(db, ctx)
    ctx.studio.invoice_layout = data.layout.model_dump(mode="json")
    audit.record(
        db,
        "billing.invoice_design_saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
    )
    await db.commit()
    return await invoice_design(ctx)


async def quote_layout_default(ctx: StudioContext) -> schemas.QuoteLayoutDefault:
    require_read(ctx)
    saved = ctx.studio.quote_layout_default
    return schemas.QuoteLayoutDefault(layout=schemas.QuoteLayout.model_validate(saved) if saved else None)


async def save_quote_layout_default(
    db: AsyncSession, ctx: StudioContext, data: schemas.QuoteLayoutDefault
) -> schemas.QuoteLayoutDefault:
    """The design every new quotation starts with (itemised or total-only prices, sections, look)."""
    require_manage(ctx)
    if data.layout is not None and data.layout.design is not None:
        old = (ctx.studio.quote_layout_default or {}).get("design")
        if data.layout.design.model_dump(mode="json") != old:
            await require_builder(db, ctx)
    ctx.studio.quote_layout_default = data.layout.model_dump(mode="json") if data.layout else None
    audit.record(
        db,
        "billing.quote_design_default_saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
    )
    await db.commit()
    return await quote_layout_default(ctx)


async def set_passcode(
    db: AsyncSession, ctx: StudioContext, session: AuthSession, data: schemas.PasscodeSet
) -> schemas.LockStatus:
    ctx.require(Capability.STUDIO_MANAGE)
    require_manage(ctx)
    current = ctx.studio.billing_passcode_hash
    if current and not (data.current_passcode and security.verify_password(current, data.current_passcode)):
        raise UnprocessableError("Enter the current passcode to change it.", code="wrong_passcode")
    ctx.studio.billing_passcode_hash = security.hash_password(data.passcode) if data.passcode else None
    session.billing_unlocked_until = _now() + UNLOCK_WINDOW if data.passcode else None
    audit.record(
        db,
        "billing.passcode_changed",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        data={"enabled": data.passcode is not None},
    )
    await db.commit()
    return await lock_status(ctx, session)


# --- business profiles ----------------------------------------------------------------------


def profile_out(p: BusinessProfile) -> schemas.ProfileOut:
    return schemas.ProfileOut(
        id=p.id,
        name=p.name,
        gstin=p.gstin,
        state_code=p.state_code,
        address=p.address,
        phone=p.phone,
        email=p.email,
        bank_details=p.bank_details,
        upi_id=p.upi_id,
        quote_payment_terms=p.quote_payment_terms,
        quote_terms=p.quote_terms,
        invoice_prefix=p.invoice_prefix,
        next_invoice_number=p.next_invoice_number,
        receipt_prefix=p.receipt_prefix,
        next_receipt_number=p.next_receipt_number,
        quote_prefix=p.quote_prefix,
        next_quote_number=p.next_quote_number,
        quote_valid_days=p.quote_valid_days,
        signature_url=get_storage().presign_download(p.signature_key, 3600) if p.signature_key else None,
        is_default=p.is_default,
        default_tax_mode=TaxMode(p.default_tax_mode),
        default_gst_rate=p.default_gst_rate,
    )


async def default_profile(db: AsyncSession, ctx: StudioContext) -> BusinessProfile:
    """The studio's default letterhead; created from the studio's details on first use."""
    profile = await db.scalar(
        select(BusinessProfile)
        .where(BusinessProfile.studio_id == ctx.studio_id)
        .order_by(BusinessProfile.is_default.desc(), BusinessProfile.created_at)
        .limit(1)
    )
    if profile is None:
        profile = BusinessProfile(
            studio_id=ctx.studio_id,
            name=ctx.studio.name,
            phone=ctx.studio.phone,
            email=ctx.studio.email,
            address=ctx.studio.address,
            invoice_prefix="INV-",
            next_invoice_number=1,
            receipt_prefix="RCPT-",
            next_receipt_number=1,
            quote_prefix="QT-",
            next_quote_number=1,
            quote_valid_days=30,
            is_default=True,
            default_tax_mode=TaxMode.NONE,  # no GSTIN yet
        )
        db.add(profile)
        await db.flush()
    return profile


async def get_profile(db: AsyncSession, ctx: StudioContext, profile_id: uuid.UUID | None) -> BusinessProfile:
    if profile_id is None:
        return await default_profile(db, ctx)
    profile = await db.scalar(
        select(BusinessProfile).where(
            BusinessProfile.id == profile_id, BusinessProfile.studio_id == ctx.studio_id
        )
    )
    if profile is None:
        raise UnprocessableError("Letterhead not found.", code="invalid_profile")
    return profile


async def list_profiles(db: AsyncSession, ctx: StudioContext) -> list[schemas.ProfileOut]:
    require_read(ctx)
    await default_profile(db, ctx)
    await db.commit()
    rows = await db.scalars(
        select(BusinessProfile)
        .where(BusinessProfile.studio_id == ctx.studio_id)
        .order_by(BusinessProfile.is_default.desc(), BusinessProfile.name)
    )
    return [profile_out(p) for p in rows]


async def _clear_default(db: AsyncSession, ctx: StudioContext, keep: uuid.UUID) -> None:
    for other in await db.scalars(
        select(BusinessProfile).where(BusinessProfile.studio_id == ctx.studio_id, BusinessProfile.id != keep)
    ):
        other.is_default = False


async def save_profile(
    db: AsyncSession,
    ctx: StudioContext,
    data: schemas.ProfileIn,
    profile_id: uuid.UUID | None = None,
) -> schemas.ProfileOut:
    require_manage(ctx)
    check_tax_rates(ctx, [data.default_gst_rate])
    if region_of(ctx.studio.country).gst and data.default_tax_mode != TaxMode.NONE and not data.state_code:
        raise UnprocessableError(
            "Choose the state before charging GST on automatic invoices.", code="profile_state_missing"
        )
    if profile_id is None:
        profile = BusinessProfile(studio_id=ctx.studio_id, **data.model_dump(mode="json"))
        db.add(profile)
        await db.flush()
    else:
        profile = await get_profile(db, ctx, profile_id)
        for field, value in data.model_dump(mode="json").items():
            setattr(profile, field, value)
    if data.is_default:
        await _clear_default(db, ctx, profile.id)
    audit.record(
        db,
        "billing.profile_saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="business_profile",
        entity_id=profile.id,
    )
    await db.commit()
    await db.refresh(profile)
    return profile_out(profile)


async def _lock_profile(db: AsyncSession, profile_id: uuid.UUID) -> BusinessProfile:
    """Row lock so concurrent invoices or receipts never get the same number."""
    return (
        await db.execute(select(BusinessProfile).where(BusinessProfile.id == profile_id).with_for_update())
    ).scalar_one()


async def _next_invoice_number(db: AsyncSession, profile_id: uuid.UUID) -> str:
    profile = await _lock_profile(db, profile_id)
    number = f"{profile.invoice_prefix}{profile.next_invoice_number:04d}"
    profile.next_invoice_number += 1
    return number


async def _next_receipt_number(db: AsyncSession, profile_id: uuid.UUID) -> str:
    profile = await _lock_profile(db, profile_id)
    number = f"{profile.receipt_prefix}{profile.next_receipt_number:04d}"
    profile.next_receipt_number += 1
    return number


async def next_quote_number(db: AsyncSession, profile_id: uuid.UUID) -> str:
    profile = await _lock_profile(db, profile_id)
    number = f"{profile.quote_prefix}{profile.next_quote_number:04d}"
    profile.next_quote_number += 1
    return number


# --- signature image (printed on documents; not an e-signature) ------------------------------

_SIGNATURE_EXT = {"image/png": "png", "image/jpeg": "jpg"}


def _signature_prefix(ctx: StudioContext, profile_id: uuid.UUID) -> str:
    return f"studios/{ctx.studio_id}/signatures/{profile_id}/"


async def signature_upload(
    db: AsyncSession, ctx: StudioContext, profile_id: uuid.UUID, data: schemas.SignatureUploadIn
) -> schemas.UploadTicket:
    require_manage(ctx)
    profile = await get_profile(db, ctx, profile_id)
    key = f"{_signature_prefix(ctx, profile.id)}{uuid.uuid4().hex}.{_SIGNATURE_EXT[data.content_type]}"
    signed = get_storage().presign_upload(key, data.content_type, schemas.SIGNATURE_MAX_BYTES)
    return schemas.UploadTicket(
        key=key,
        upload_url=signed.url,
        method=signed.method,
        headers=signed.headers,
        expires_in=signed.expires_in,
    )


async def set_signature(
    db: AsyncSession, ctx: StudioContext, profile_id: uuid.UUID, key: str | None
) -> schemas.ProfileOut:
    """Saves an uploaded signature image (checked to be a small PNG or JPEG under this letterhead's
    prefix), or removes it with `key=None`. The old image is deleted."""
    require_manage(ctx)
    profile = await get_profile(db, ctx, profile_id)
    storage = get_storage()
    if key is not None:
        if not key.startswith(_signature_prefix(ctx, profile.id)):
            raise UnprocessableError("Upload not found.", code="invalid_upload")
        info = await storage.head(key)
        if info is None:
            raise UnprocessableError("Upload not found. Please upload the file again.", code="invalid_upload")
        kind = sniff_image(await storage.read_prefix(key, 16))
        if info.size > schemas.SIGNATURE_MAX_BYTES or kind not in _SIGNATURE_EXT:
            await storage.delete(key)
            raise UnprocessableError(
                "The signature must be a PNG or JPG image under 1 MB.", code="invalid_image"
            )
    old_key = profile.signature_key
    profile.signature_key = key
    audit.record(
        db,
        "billing.signature_updated" if key else "billing.signature_removed",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="business_profile",
        entity_id=profile.id,
    )
    await db.commit()
    if old_key and old_key != key:
        await storage.delete(old_key)
    await db.refresh(profile)
    return profile_out(profile)


# --- shared validation ----------------------------------------------------------------------


async def _client(db: AsyncSession, ctx: StudioContext, client_id: uuid.UUID) -> Client:
    client = await db.scalar(select(Client).where(Client.id == client_id, Client.studio_id == ctx.studio_id))
    if client is None:
        raise UnprocessableError("Client not found.", code="invalid_client")
    return client


async def _order_total(db: AsyncSession, order_id: uuid.UUID | None) -> int | None:
    if order_id is None:
        return None
    return await db.scalar(select(Order.total_amount_paise).where(Order.id == order_id))


async def _order(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> Order:
    order = await db.scalar(select(Order).where(Order.id == order_id, Order.studio_id == ctx.studio_id))
    if order is None:
        raise UnprocessableError("Booking not found.", code="invalid_order")
    return order


# --- invoices -------------------------------------------------------------------------------


async def paid_by_invoice(db: AsyncSession, invoice_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not invoice_ids:
        return {}
    rows = await db.execute(
        select(Payment.invoice_id, func.coalesce(func.sum(Payment.amount_paise), 0))
        .where(Payment.invoice_id.in_(invoice_ids), Payment.voided_at.is_(None))
        .group_by(Payment.invoice_id)
    )
    return {inv_id: int(total) for inv_id, total in rows if inv_id is not None}


async def _credited(db: AsyncSession, invoice_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """What credit notes have taken off each invoice (B6)."""
    if not invoice_ids:
        return {}
    rows = await db.execute(
        select(CreditNote.invoice_id, func.sum(CreditNote.total_paise))
        .where(CreditNote.invoice_id.in_(invoice_ids))
        .group_by(CreditNote.invoice_id)
    )
    return {inv_id: int(total) for inv_id, total in rows}


def net_total() -> Any:
    """SQL: the invoice total less its credit notes, for queries over many invoices."""
    credited = (
        select(func.coalesce(func.sum(CreditNote.total_paise), 0))
        .where(CreditNote.invoice_id == Invoice.id)
        .correlate(Invoice)
        .scalar_subquery()
    )
    return Invoice.total_paise - credited


async def owed_on(db: AsyncSession, invoice: Invoice) -> int:
    """What the invoice still charges after credit notes (before payments)."""
    return invoice.total_paise - (await _credited(db, [invoice.id])).get(invoice.id, 0)


def payment_state(invoice: Invoice, paid: int, credited: int = 0) -> schemas.PaymentState:
    """Credit notes lower what is owed: total - credited."""
    if invoice.status == InvoiceStatus.CANCELLED:
        return "cancelled"
    owed = invoice.total_paise - credited
    if paid <= 0:
        return "credited" if owed <= 0 else "unpaid"
    return "paid" if paid >= owed else "partial"


def _invoice_out(
    invoice: Invoice,
    profile: BusinessProfile,
    client: Client,
    paid: int,
    booking_changed: bool = False,
    credited: int = 0,
) -> schemas.InvoiceOut:
    return schemas.InvoiceOut(
        id=invoice.id,
        number=invoice.number,
        issue_date=invoice.issue_date,
        due_date=invoice.due_date,
        client_id=client.id,
        client_name=client.full_name,
        order_id=invoice.order_id,
        total_paise=invoice.total_paise,
        paid_paise=paid,
        credited_paise=credited,
        status=InvoiceStatus(invoice.status),
        payment_state=payment_state(invoice, paid, credited),
        business_profile=profile_out(profile),
        quotation_id=invoice.quotation_id,
        place_of_supply=invoice.place_of_supply,
        tax_mode=TaxMode(invoice.tax_mode),
        notes=invoice.notes,
        subtotal_paise=invoice.subtotal_paise,
        cgst_paise=invoice.cgst_paise,
        sgst_paise=invoice.sgst_paise,
        igst_paise=invoice.igst_paise,
        version=invoice.version,
        created_at=invoice.created_at,
        auto_managed=invoice.auto_managed,
        booking_changed=booking_changed,
        lines=[
            schemas.LineOut(
                id=line.id,
                description=line.description,
                sac_code=line.sac_code,
                quantity=line.quantity,
                unit_price_paise=line.unit_price_paise,
                gst_rate=line.gst_rate,
                taxable_paise=line.taxable_paise,
                tax_paise=line.tax_paise,
            )
            for line in invoice.lines
        ],
    )


def _snapshot(invoice: Invoice) -> dict[str, Any]:
    return {
        "number": invoice.number,
        "issue_date": invoice.issue_date.isoformat(),
        "due_date": invoice.due_date.isoformat() if invoice.due_date else None,
        "place_of_supply": invoice.place_of_supply,
        "tax_mode": invoice.tax_mode,
        "notes": invoice.notes,
        "subtotal_paise": invoice.subtotal_paise,
        "cgst_paise": invoice.cgst_paise,
        "sgst_paise": invoice.sgst_paise,
        "igst_paise": invoice.igst_paise,
        "total_paise": invoice.total_paise,
        "lines": [
            {
                "description": line.description,
                "sac_code": line.sac_code,
                "quantity": line.quantity,
                "unit_price_paise": line.unit_price_paise,
                "gst_rate": line.gst_rate,
                "taxable_paise": line.taxable_paise,
                "tax_paise": line.tax_paise,
            }
            for line in invoice.lines
        ],
    }


def intra_state(ctx: StudioContext, place_of_supply: str, profile: BusinessProfile) -> bool:
    """GST split: CGST + SGST within the letterhead's state, IGST across states. Outside India there
    is one plain tax, kept in the IGST column (so never "intra-state")."""
    if not region_of(ctx.studio.country).gst:
        return False
    return place_of_supply == (profile.state_code or place_of_supply)


def check_tax_rates(ctx: StudioContext, rates: list[float]) -> None:
    region = region_of(ctx.studio.country)
    if not all(gst.rate_allowed(rate, region) for rate in rates):
        raise UnprocessableError("Choose a GST rate of 0, 5, 12, 18 or 28%.", code="invalid_tax_rate")


def tax_needs_state(ctx: StudioContext, mode: TaxMode, profile: BusinessProfile) -> bool:
    """India: GST can't be charged until the letterhead's state is set (it decides CGST/SGST vs IGST)."""
    return region_of(ctx.studio.country).gst and mode != TaxMode.NONE and not profile.state_code


def _apply_lines(invoice: Invoice, data: schemas.InvoiceIn, *, intra_state: bool) -> None:
    mode = data.tax_mode
    amounts = [gst.line_amounts(li.quantity, li.unit_price_paise, li.gst_rate, mode) for li in data.lines]
    t = gst.totals(amounts, intra_state=intra_state)
    invoice.lines = [
        InvoiceLine(
            position=i,
            description=li.description,
            sac_code=li.sac_code,
            quantity=li.quantity,
            unit_price_paise=li.unit_price_paise,
            gst_rate=li.gst_rate if mode != TaxMode.NONE else 0,
            taxable_paise=a.taxable_paise,
            tax_paise=a.tax_paise,
        )
        for i, (li, a) in enumerate(zip(data.lines, amounts, strict=True))
    ]
    invoice.subtotal_paise, invoice.cgst_paise, invoice.sgst_paise = (
        t.subtotal_paise,
        t.cgst_paise,
        t.sgst_paise,
    )
    invoice.igst_paise, invoice.total_paise = t.igst_paise, t.total_paise


async def _validate_invoice_refs(
    db: AsyncSession, ctx: StudioContext, data: schemas.InvoiceIn
) -> tuple[BusinessProfile, Client, str]:
    profile = await get_profile(db, ctx, data.business_profile_id)
    if data.tax_mode != TaxMode.NONE:
        check_tax_rates(ctx, [li.gst_rate for li in data.lines])
    if tax_needs_state(ctx, data.tax_mode, profile):
        raise UnprocessableError(
            "Set the state on this letterhead in Billing settings before charging GST.",
            code="profile_state_missing",
        )
    client = await _client(db, ctx, data.client_id)
    if data.order_id:
        order = await _order(db, ctx, data.order_id)
        if order.client_id != client.id:
            raise UnprocessableError("That booking belongs to a different client.", code="client_mismatch")
    if data.quotation_id:
        from app.features.billing.models import Quotation

        quote = await db.scalar(
            select(Quotation).where(Quotation.id == data.quotation_id, Quotation.studio_id == ctx.studio_id)
        )
        if quote is None:
            raise UnprocessableError("Quotation not found.", code="invalid_quotation")
        if quote.client_id != client.id or (quote.order_id is not None and quote.order_id != data.order_id):
            raise UnprocessableError(
                "The quotation belongs to a different client or booking.", code="quotation_mismatch"
            )
    place = data.place_of_supply or profile.state_code or "00"
    return profile, client, place


async def _load_invoice(db: AsyncSession, ctx: StudioContext, invoice_id: uuid.UUID) -> Invoice:
    invoice = await db.scalar(
        select(Invoice)
        .where(Invoice.id == invoice_id, Invoice.studio_id == ctx.studio_id)
        .options(selectinload(Invoice.lines))
        .execution_options(populate_existing=True)
    )
    if invoice is None:
        raise NotFoundError("Invoice not found.")
    return invoice


async def draft_invoice(
    db: AsyncSession, ctx: StudioContext, data: schemas.InvoiceIn, invoice_id: uuid.UUID | None = None
) -> tuple[Invoice, BusinessProfile, Client, Invoice | None]:
    """The editor's values as an unsaved invoice, checked and worked out exactly as saving would
    (same letterhead, GST split and line amounts), for the live PDF preview. Nothing is written: the
    invoice is never added to the session and no number is used up. Returns the draft, its
    letterhead and client, and the invoice being revised (if any)."""
    require_manage(ctx)
    existing = await _load_invoice(db, ctx, invoice_id) if invoice_id else None
    if existing is not None:
        data = data.model_copy(update={"business_profile_id": existing.business_profile_id})
    profile, client, place = await _validate_invoice_refs(db, ctx, data)
    number = existing.number if existing else f"{profile.invoice_prefix}{profile.next_invoice_number:04d}"
    draft = Invoice(
        studio_id=ctx.studio_id,
        business_profile_id=profile.id,
        client_id=client.id,
        order_id=data.order_id,
        quotation_id=data.quotation_id,
        number=number,
        issue_date=data.issue_date,
        due_date=data.due_date,
        place_of_supply=place,
        tax_mode=data.tax_mode,
        status=existing.status if existing else InvoiceStatus.ISSUED,
        notes=data.notes,
        version=existing.version + 1 if existing else 1,
        look=existing.look if existing else None,
    )
    _apply_lines(draft, data, intra_state=intra_state(ctx, place, profile))
    return draft, profile, client, existing


async def get_invoice(db: AsyncSession, ctx: StudioContext, invoice_id: uuid.UUID) -> schemas.InvoiceOut:
    require_read(ctx)
    invoice = await _load_invoice(db, ctx, invoice_id)
    profile = await db.get_one(BusinessProfile, invoice.business_profile_id)
    client = await db.get_one(Client, invoice.client_id)
    paid = (await paid_by_invoice(db, [invoice.id])).get(invoice.id, 0)
    credited = (await _credited(db, [invoice.id])).get(invoice.id, 0)
    changed = False
    if invoice.order_id and invoice.status == InvoiceStatus.ISSUED and invoice.source_total_paise is not None:
        order_total = await db.scalar(select(Order.total_amount_paise).where(Order.id == invoice.order_id))
        changed = order_total is not None and order_total != invoice.source_total_paise
    return _invoice_out(invoice, profile, client, paid, changed, credited)


async def create_invoice(db: AsyncSession, ctx: StudioContext, data: schemas.InvoiceIn) -> schemas.InvoiceOut:
    require_manage(ctx)
    profile, client, place = await _validate_invoice_refs(db, ctx, data)
    invoice = Invoice(
        studio_id=ctx.studio_id,
        business_profile_id=profile.id,
        client_id=client.id,
        order_id=data.order_id,
        quotation_id=data.quotation_id,
        number=await _next_invoice_number(db, profile.id),
        issue_date=data.issue_date,
        due_date=data.due_date,
        place_of_supply=place,
        tax_mode=data.tax_mode,
        status=InvoiceStatus.ISSUED,
        notes=data.notes,
        version=1,
        source_total_paise=await _order_total(db, data.order_id),
        look=invoice_look_now(ctx.studio),
    )
    _apply_lines(invoice, data, intra_state=intra_state(ctx, place, profile))
    db.add(invoice)
    await db.flush()
    if data.apply_payment_ids:
        await _link_payments(db, ctx, invoice, data.apply_payment_ids)
    audit.record(
        db,
        "invoice.created",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="invoice",
        entity_id=invoice.id,
        data={"number": invoice.number},
    )
    await db.commit()
    return await get_invoice(db, ctx, invoice.id)


async def update_invoice(
    db: AsyncSession, ctx: StudioContext, invoice_id: uuid.UUID, data: schemas.InvoiceIn
) -> schemas.InvoiceOut:
    """Edits keep the number; the previous state is saved as a revision (invoice versions)."""
    require_manage(ctx)
    invoice = await _load_invoice(db, ctx, invoice_id)
    if invoice.status == InvoiceStatus.CANCELLED:
        raise ConflictError("Cancelled invoices can't be edited.", code="invoice_cancelled")
    if await _credited(db, [invoice.id]):
        raise ConflictError(
            "This invoice has a credit note, so it can't be revised. Issue another credit note instead.",
            code="invoice_has_credit_notes",
        )
    if data.business_profile_id and data.business_profile_id != invoice.business_profile_id:
        raise UnprocessableError(
            "An invoice can't move to another letterhead; cancel and reissue.",
            code="profile_change",
        )
    data = data.model_copy(update={"business_profile_id": invoice.business_profile_id})
    profile, client, place = await _validate_invoice_refs(db, ctx, data)
    db.add(
        InvoiceRevision(
            invoice_id=invoice.id,
            version=invoice.version,
            snapshot=_snapshot(invoice),
            created_by=ctx.user.id,
        )
    )
    invoice.client_id, invoice.order_id, invoice.quotation_id = (
        client.id,
        data.order_id,
        data.quotation_id,
    )
    invoice.issue_date, invoice.due_date, invoice.place_of_supply = (
        data.issue_date,
        data.due_date,
        place,
    )
    invoice.tax_mode, invoice.notes, invoice.version = (
        data.tax_mode,
        data.notes,
        invoice.version + 1,
    )
    # Edited by hand: the studio owns it now, and has seen the booking as it stands.
    invoice.auto_managed = False
    invoice.source_total_paise = await _order_total(db, data.order_id)
    _apply_lines(invoice, data, intra_state=intra_state(ctx, place, profile))
    audit.record(
        db,
        "invoice.revised",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="invoice",
        entity_id=invoice.id,
        data={"version": invoice.version},
    )
    await db.commit()
    return await get_invoice(db, ctx, invoice.id)


async def cancel_invoice(db: AsyncSession, ctx: StudioContext, invoice_id: uuid.UUID) -> schemas.InvoiceOut:
    require_manage(ctx)
    invoice = await _load_invoice(db, ctx, invoice_id)
    if (await paid_by_invoice(db, [invoice.id])).get(invoice.id, 0) > 0:
        raise ConflictError(
            "Void the payments against this invoice before cancelling it.",
            code="invoice_has_payments",
        )
    if await _credited(db, [invoice.id]):
        raise ConflictError(
            "This invoice has a credit note, so it can't be cancelled. Credit the rest instead.",
            code="invoice_has_credit_notes",
        )
    invoice.status = InvoiceStatus.CANCELLED
    audit.record(
        db,
        "invoice.cancelled",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="invoice",
        entity_id=invoice.id,
    )
    await db.commit()
    return await get_invoice(db, ctx, invoice.id)


async def invoice_revisions(
    db: AsyncSession, ctx: StudioContext, invoice_id: uuid.UUID
) -> list[schemas.RevisionOut]:
    require_read(ctx)
    await _load_invoice(db, ctx, invoice_id)
    rows = await db.scalars(
        select(InvoiceRevision)
        .where(InvoiceRevision.invoice_id == invoice_id)
        .order_by(InvoiceRevision.version.desc())
    )
    return [
        schemas.RevisionOut(
            version=r.version,
            created_at=r.created_at,
            total_paise=int(r.snapshot["total_paise"]),
            snapshot=r.snapshot,
        )
        for r in rows
    ]


async def list_invoices(
    db: AsyncSession,
    ctx: StudioContext,
    page: PageParams,
    *,
    client_id: uuid.UUID | None,
    order_id: uuid.UUID | None,
    q: str | None,
    start: date | None = None,
    end: date | None = None,
) -> Page[schemas.InvoiceSummary]:
    require_read(ctx)
    query: Select[Invoice, str] = (
        select(Invoice, Client.full_name)
        .join(Client, Client.id == Invoice.client_id)
        .where(Invoice.studio_id == ctx.studio_id)
    )
    if client_id:
        query = query.where(Invoice.client_id == client_id)
    if order_id:
        query = query.where(Invoice.order_id == order_id)
    if start:
        query = query.where(Invoice.issue_date >= start)
    if end:
        query = query.where(Invoice.issue_date <= end)
    if q:
        pattern = "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        query = query.where(
            Invoice.number.ilike(pattern, escape="\\") | Client.full_name.ilike(pattern, escape="\\")
        )
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = (
        await db.execute(
            query.order_by(Invoice.issue_date.desc(), Invoice.created_at.desc())
            .limit(page.limit)
            .offset(page.offset)
        )
    ).all()
    paid = await paid_by_invoice(db, [inv.id for inv, _ in rows])
    credited = await _credited(db, [inv.id for inv, _ in rows])
    items = [
        schemas.InvoiceSummary(
            id=inv.id,
            number=inv.number,
            issue_date=inv.issue_date,
            due_date=inv.due_date,
            client_id=inv.client_id,
            client_name=name,
            order_id=inv.order_id,
            total_paise=inv.total_paise,
            paid_paise=paid.get(inv.id, 0),
            credited_paise=credited.get(inv.id, 0),
            status=InvoiceStatus(inv.status),
            payment_state=payment_state(inv, paid.get(inv.id, 0), credited.get(inv.id, 0)),
        )
        for inv, name in rows
    ]
    return Page(items=items, total=total or 0, limit=page.limit, offset=page.offset)


# --- payments -------------------------------------------------------------------------------


async def _payment_out(db: AsyncSession, payment: Payment) -> schemas.PaymentOut:
    client = await db.get_one(Client, payment.client_id)
    number = (
        await db.scalar(select(Invoice.number).where(Invoice.id == payment.invoice_id))
        if payment.invoice_id
        else None
    )
    return schemas.PaymentOut(
        id=payment.id,
        receipt_number=payment.receipt_number,
        client_id=client.id,
        client_name=client.full_name,
        order_id=payment.order_id,
        invoice_id=payment.invoice_id,
        invoice_number=number,
        amount_paise=payment.amount_paise,
        method=PaymentMethod(payment.method),
        paid_on=payment.paid_on,
        reference=payment.reference,
        notes=payment.notes,
        payer_name=payment.payer_name,
        voided=payment.voided_at is not None,
        has_proof=bool(
            await db.scalar(select(Payment.proof_image.is_not(None)).where(Payment.id == payment.id))
        ),
        created_at=payment.created_at,
        credit_note_id=payment.credit_note_id,
    )


async def _same_submission(db: AsyncSession, ctx: StudioContext, data: schemas.PaymentIn) -> Payment | None:
    if data.submission_key is None:
        return None
    return await db.scalar(
        select(Payment).where(
            Payment.studio_id == ctx.studio_id, Payment.submission_key == data.submission_key
        )
    )


async def record_payment(
    db: AsyncSession, ctx: StudioContext, data: schemas.PaymentIn, *, commit: bool = True
) -> Payment:
    """Records money received. Client, booking and invoice must agree. Allocates a receipt number."""
    require_manage(ctx)
    # The same form sent twice (double tap, retry after a dropped connection) gives one receipt.
    # Checked again after each lock below, since a racing first send may commit while we wait.
    if prior := await _same_submission(db, ctx, data):
        return prior
    proof = proof_bytes(data.proof_image)  # checked before a receipt number is taken
    client_id, order_id = data.client_id, data.order_id
    if data.invoice_id:
        # Locked so two payments recorded at once can't together pass the invoice total.
        invoice = await db.scalar(
            select(Invoice)
            .where(Invoice.id == data.invoice_id, Invoice.studio_id == ctx.studio_id)
            .with_for_update()
        )
        if invoice is None:
            raise UnprocessableError("Invoice not found.", code="invalid_invoice")
        if invoice.status == InvoiceStatus.CANCELLED:
            raise ConflictError("This invoice is cancelled.", code="invoice_cancelled")
        if client_id and client_id != invoice.client_id:
            raise UnprocessableError("That invoice belongs to a different client.", code="client_mismatch")
        if order_id and invoice.order_id and order_id != invoice.order_id:
            raise UnprocessableError("That invoice is for a different booking.", code="order_mismatch")
        if prior := await _same_submission(db, ctx, data):
            return prior
        due = await owed_on(db, invoice) - (await paid_by_invoice(db, [invoice.id])).get(invoice.id, 0)
        if data.amount_paise > due:
            raise UnprocessableError(
                f"That's more than the {format_money(max(due, 0), ctx.studio.country)} still due on "
                "this invoice. Record the extra without choosing the invoice.",
                code="payments_exceed_total",
            )
        client_id, order_id = invoice.client_id, order_id or invoice.order_id
        profile_id = data.business_profile_id or invoice.business_profile_id
    else:
        profile_id = data.business_profile_id  # type: ignore[assignment]
    if order_id:
        order = await _order(db, ctx, order_id)
        if client_id and client_id != order.client_id:
            raise UnprocessableError("That booking belongs to a different client.", code="client_mismatch")
        client_id = order.client_id
    if client_id is None:
        raise UnprocessableError("Choose the client who paid.", code="client_required")
    await _client(db, ctx, client_id)
    profile = await get_profile(db, ctx, profile_id)
    receipt_number = await _next_receipt_number(db, profile.id)
    if prior := await _same_submission(db, ctx, data):
        profile.next_receipt_number -= 1  # give the number back; numbering stays continuous
        return prior
    payment = Payment(
        studio_id=ctx.studio_id,
        business_profile_id=profile.id,
        client_id=client_id,
        order_id=order_id,
        invoice_id=data.invoice_id,
        amount_paise=data.amount_paise,
        method=data.method,
        paid_on=data.paid_on,
        reference=data.reference,
        notes=data.notes,
        payer_name=data.payer_name,
        receipt_number=receipt_number,
        submission_key=data.submission_key,
        created_by=ctx.user.id,
        proof_image=proof,
    )
    db.add(payment)
    await db.flush()
    if payment.invoice_id is None and order_id:
        await auto_link_payment(db, payment)
    audit.record(
        db,
        "payment.recorded",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="payment",
        entity_id=payment.id,
        data={"amount_paise": data.amount_paise},
    )
    if commit:
        await db.commit()
    return payment


async def create_payment(db: AsyncSession, ctx: StudioContext, data: schemas.PaymentIn) -> schemas.PaymentOut:
    payment = await record_payment(db, ctx, data)
    return await _payment_out(db, payment)


async def auto_link_payment(db: AsyncSession, payment: Payment) -> None:
    """A payment for a booking counts towards the booking's invoice when there is exactly one
    open invoice and the payment fits within what is still due on it."""
    invoices = list(
        await db.scalars(
            select(Invoice)
            .where(
                Invoice.order_id == payment.order_id,
                Invoice.client_id == payment.client_id,
                Invoice.status == InvoiceStatus.ISSUED,
            )
            .with_for_update()  # two payments at once can't both fill the same balance
        )
    )
    if len(invoices) != 1:
        return
    invoice = invoices[0]
    paid = (await paid_by_invoice(db, [invoice.id])).get(invoice.id, 0)
    if paid + payment.amount_paise <= await owed_on(db, invoice):
        payment.invoice_id = invoice.id


async def link_open_payments(db: AsyncSession, invoice: Invoice) -> None:
    """Counts the booking's payments that aren't on any invoice towards this one, oldest first,
    while they fit within its total."""
    if invoice.order_id is None:
        return
    paid = (await paid_by_invoice(db, [invoice.id])).get(invoice.id, 0)
    owed = await owed_on(db, invoice)
    for p in await db.scalars(
        select(Payment)
        .where(
            Payment.order_id == invoice.order_id,
            Payment.client_id == invoice.client_id,
            Payment.invoice_id.is_(None),
            Payment.voided_at.is_(None),
        )
        .order_by(Payment.paid_on, Payment.created_at)
    ):
        if paid + p.amount_paise > owed:
            break
        p.invoice_id = invoice.id
        paid += p.amount_paise


async def _get_payment(db: AsyncSession, ctx: StudioContext, payment_id: uuid.UUID) -> Payment:
    payment = await db.scalar(
        select(Payment).where(Payment.id == payment_id, Payment.studio_id == ctx.studio_id)
    )
    if payment is None:
        raise NotFoundError("Payment not found.")
    return payment


async def get_payment(db: AsyncSession, ctx: StudioContext, payment_id: uuid.UUID) -> schemas.PaymentOut:
    require_read(ctx)
    return await _payment_out(db, await _get_payment(db, ctx, payment_id))


async def set_payment_proof(
    db: AsyncSession, ctx: StudioContext, payment_id: uuid.UUID, image: str
) -> schemas.PaymentOut:
    """Attaches (or replaces) the screenshot or photo of a payment recorded earlier."""
    require_manage(ctx)
    payment = await _get_payment(db, ctx, payment_id)
    payment.proof_image = proof_bytes(image)
    audit.record(
        db,
        "payment.proof_added",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="payment",
        entity_id=payment.id,
    )
    await db.commit()
    return await _payment_out(db, payment)


async def payment_proof(db: AsyncSession, ctx: StudioContext, payment_id: uuid.UUID) -> bytes:
    require_read(ctx)
    data = await db.scalar(
        select(Payment.proof_image).where(Payment.id == payment_id, Payment.studio_id == ctx.studio_id)
    )
    if not data:
        raise NotFoundError("No proof is attached to this payment.")
    return data


async def _link_payments(
    db: AsyncSession, ctx: StudioContext, invoice: Invoice, payment_ids: list[uuid.UUID]
) -> None:
    """Counts payments already received towards an invoice. Each must be this studio's, for the same
    client, not voided, not on another invoice, and (when both have one) for the same booking.
    Together with what is already linked they can't exceed the invoice total."""
    if invoice.status == InvoiceStatus.CANCELLED:
        raise ConflictError("This invoice is cancelled.", code="invoice_cancelled")
    ids = list(dict.fromkeys(payment_ids))
    payments = (
        await db.scalars(select(Payment).where(Payment.id.in_(ids), Payment.studio_id == ctx.studio_id))
    ).all()
    if len(payments) != len(ids):
        raise UnprocessableError("Payment not found.", code="invalid_payment")
    for p in payments:
        if p.credit_note_id is not None:
            raise UnprocessableError(
                "A refund stays on its credit note's invoice.", code="refund_not_linkable"
            )
        if p.voided_at is not None:
            raise ConflictError(f"Receipt {p.receipt_number} is voided.", code="payment_voided")
        if p.client_id != invoice.client_id:
            raise UnprocessableError(
                f"Receipt {p.receipt_number} is from a different client.", code="client_mismatch"
            )
        if p.invoice_id is not None and p.invoice_id != invoice.id:
            raise ConflictError(
                f"Receipt {p.receipt_number} already counts towards another invoice.", code="payment_linked"
            )
        if p.order_id and invoice.order_id and p.order_id != invoice.order_id:
            raise UnprocessableError(
                f"Receipt {p.receipt_number} is for a different booking.", code="order_mismatch"
            )
    already = (await paid_by_invoice(db, [invoice.id])).get(invoice.id, 0)
    adding = sum(p.amount_paise for p in payments if p.invoice_id != invoice.id)
    if already + adding > await owed_on(db, invoice):
        raise UnprocessableError(
            "These payments add up to more than the invoice total.", code="payments_exceed_total"
        )
    for p in payments:
        p.invoice_id = invoice.id
        if p.order_id is None and invoice.order_id:
            p.order_id = invoice.order_id


async def link_payment(
    db: AsyncSession, ctx: StudioContext, payment_id: uuid.UUID, data: schemas.PaymentLinkIn
) -> schemas.PaymentOut:
    """Connects a payment recorded earlier to an invoice (or disconnects it)."""
    require_manage(ctx)
    payment = await _get_payment(db, ctx, payment_id)
    if data.invoice_id is None:
        payment.invoice_id = None
    else:
        invoice = await _load_invoice(db, ctx, data.invoice_id)
        await _link_payments(db, ctx, invoice, [payment.id])
    audit.record(
        db,
        "payment.linked" if data.invoice_id else "payment.unlinked",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="payment",
        entity_id=payment.id,
        data={"invoice_id": str(data.invoice_id) if data.invoice_id else None},
    )
    await db.commit()
    return await _payment_out(db, payment)


async def void_payment(db: AsyncSession, ctx: StudioContext, payment_id: uuid.UUID) -> schemas.PaymentOut:
    """Payments are voided, never deleted, so receipt numbers stay continuous and auditable."""
    require_manage(ctx)
    payment = await _get_payment(db, ctx, payment_id)
    if payment.voided_at is None:
        payment.voided_at = _now()
        audit.record(
            db,
            "payment.voided",
            actor_user_id=ctx.user.id,
            studio_id=ctx.studio_id,
            entity_type="payment",
            entity_id=payment.id,
        )
        await db.commit()
    return await _payment_out(db, payment)


async def list_payments(
    db: AsyncSession,
    ctx: StudioContext,
    page: PageParams,
    *,
    client_id: uuid.UUID | None,
    order_id: uuid.UUID | None,
    invoice_id: uuid.UUID | None,
    start: date | None = None,
    end: date | None = None,
    unlinked: bool = False,
) -> Page[schemas.PaymentOut]:
    require_read(ctx)
    query = select(Payment).where(Payment.studio_id == ctx.studio_id)
    if client_id:
        query = query.where(Payment.client_id == client_id)
    if order_id:
        query = query.where(Payment.order_id == order_id)
    if invoice_id:
        query = query.where(Payment.invoice_id == invoice_id)
    if start:
        query = query.where(Payment.paid_on >= start)
    if end:
        query = query.where(Payment.paid_on <= end)
    if unlinked:
        query = query.where(Payment.invoice_id.is_(None), Payment.voided_at.is_(None))
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = await db.scalars(
        query.order_by(Payment.paid_on.desc(), Payment.created_at.desc())
        .limit(page.limit)
        .offset(page.offset)
    )
    return Page(
        items=[await _payment_out(db, p) for p in rows],
        total=total or 0,
        limit=page.limit,
        offset=page.offset,
    )


async def paid_for_orders(db: AsyncSession, order_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not order_ids:
        return {}
    rows = await db.execute(
        select(Payment.order_id, func.coalesce(func.sum(Payment.amount_paise), 0))
        .where(Payment.order_id.in_(order_ids), Payment.voided_at.is_(None))
        .group_by(Payment.order_id)
    )
    return {oid: int(total) for oid, total in rows if oid is not None}


async def overdue_for_order(
    db: AsyncSession, studio_id: uuid.UUID, order_id: uuid.UUID, today: date
) -> tuple[int, date | None]:
    """Unpaid amount on the booking's issued invoices whose due date has passed, and the earliest
    such due date. Same rule as the calendar's overdue payments."""
    paid = (
        select(Payment.invoice_id, func.coalesce(func.sum(Payment.amount_paise), 0).label("paid"))
        .where(Payment.studio_id == studio_id, Payment.voided_at.is_(None))
        .group_by(Payment.invoice_id)
        .subquery()
    )
    credited = (
        select(CreditNote.invoice_id, func.sum(CreditNote.total_paise).label("credited"))
        .where(CreditNote.studio_id == studio_id)
        .group_by(CreditNote.invoice_id)
        .subquery()
    )
    balance = Invoice.total_paise - func.coalesce(paid.c.paid, 0) - func.coalesce(credited.c.credited, 0)
    row = (
        await db.execute(
            select(func.coalesce(func.sum(balance), 0), func.min(Invoice.due_date))
            .outerjoin(paid, paid.c.invoice_id == Invoice.id)
            .outerjoin(credited, credited.c.invoice_id == Invoice.id)
            .where(
                Invoice.studio_id == studio_id,
                Invoice.order_id == order_id,
                Invoice.status == InvoiceStatus.ISSUED,
                Invoice.due_date < today,
                balance > 0,
            )
        )
    ).one()
    return int(row[0]), row[1]


# --- expenses -------------------------------------------------------------------------------


async def _expense_out(db: AsyncSession, e: Expense) -> schemas.ExpenseOut:
    order_title = await db.scalar(select(Order.title).where(Order.id == e.order_id)) if e.order_id else None
    payee = None
    if e.crew_member_id:
        payee = await db.scalar(select(CrewMember.name).where(CrewMember.id == e.crew_member_id))
    elif e.membership_id:
        payee = await db.scalar(
            select(User.full_name)
            .join(Membership, Membership.user_id == User.id)
            .where(Membership.id == e.membership_id)
        )
    supplier = None
    if e.supplier_id:
        from app.features.billing.models import Supplier

        supplier = await db.scalar(select(Supplier.name).where(Supplier.id == e.supplier_id))
    custom = None
    if e.custom_category_id:
        from app.features.billing.models import CustomExpenseCategory

        custom = await db.scalar(
            select(CustomExpenseCategory.name).where(CustomExpenseCategory.id == e.custom_category_id)
        )
    return schemas.ExpenseOut(
        id=e.id,
        order_id=e.order_id,
        order_title=order_title,
        category=e.category,
        amount_paise=e.amount_paise,
        spent_on=e.spent_on,
        paid_to=e.paid_to,
        crew_member_id=e.crew_member_id,
        membership_id=e.membership_id,
        payee_name=payee or supplier or e.paid_to,
        method=PaymentMethod(e.method),
        notes=e.notes,
        supplier_id=e.supplier_id,
        supplier_name=supplier,
        gst_paise=e.gst_paise,
        bill_number=e.bill_number,
        custom_category_id=e.custom_category_id,
        custom_category_name=custom,
        created_at=e.created_at,
    )


async def _validate_expense(db: AsyncSession, ctx: StudioContext, data: schemas.ExpenseIn) -> None:
    if data.order_id:
        await _order(db, ctx, data.order_id)
    if data.crew_member_id:
        from app.features.subscriptions import entitlements

        await entitlements.require(db, ctx.studio_id, entitlements.Feature.CREW_PAYOUTS)
    if data.crew_member_id and not await db.scalar(
        select(CrewMember.id).where(
            CrewMember.id == data.crew_member_id, CrewMember.studio_id == ctx.studio_id
        )
    ):
        raise UnprocessableError("Crew member not found.", code="invalid_crew")
    if data.membership_id and not await db.scalar(
        select(Membership.id).where(
            Membership.id == data.membership_id,
            Membership.studio_id == ctx.studio_id,
            Membership.status == MembershipStatus.ACTIVE,
        )
    ):
        raise UnprocessableError("Team member not found.", code="invalid_staff")
    from app.features.billing.suppliers import check_expense_supplier

    await check_expense_supplier(db, ctx, data.supplier_id, data.amount_paise, data.gst_paise)
    if data.custom_category_id:
        from app.features.billing.overheads import get_category

        await get_category(db, ctx, data.custom_category_id)


async def save_expense(
    db: AsyncSession,
    ctx: StudioContext,
    data: schemas.ExpenseIn,
    expense_id: uuid.UUID | None = None,
) -> schemas.ExpenseOut:
    require_manage(ctx)
    await _validate_expense(db, ctx, data)
    if expense_id is None:
        expense = Expense(studio_id=ctx.studio_id, created_by=ctx.user.id, **data.model_dump())
        db.add(expense)
    else:
        expense = await _get_expense(db, ctx, expense_id)
        for field, value in data.model_dump().items():
            setattr(expense, field, value)
    await db.flush()
    audit.record(
        db,
        "expense.saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="expense",
        entity_id=expense.id,
    )
    await db.commit()
    await db.refresh(expense)
    return await _expense_out(db, expense)


async def _get_expense(db: AsyncSession, ctx: StudioContext, expense_id: uuid.UUID) -> Expense:
    expense = await db.scalar(
        select(Expense).where(Expense.id == expense_id, Expense.studio_id == ctx.studio_id)
    )
    if expense is None:
        raise NotFoundError("Expense not found.")
    return expense


async def delete_expense(db: AsyncSession, ctx: StudioContext, expense_id: uuid.UUID) -> None:
    require_manage(ctx)
    expense = await _get_expense(db, ctx, expense_id)
    await db.delete(expense)
    audit.record(
        db,
        "expense.deleted",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="expense",
        entity_id=expense_id,
    )
    await db.commit()


async def list_expenses(
    db: AsyncSession,
    ctx: StudioContext,
    page: PageParams,
    *,
    order_id: uuid.UUID | None,
    crew_member_id: uuid.UUID | None,
    start: date | None,
    end: date | None,
) -> Page[schemas.ExpenseOut]:
    require_read(ctx)
    query = select(Expense).where(Expense.studio_id == ctx.studio_id)
    if order_id:
        query = query.where(Expense.order_id == order_id)
    if crew_member_id:
        query = query.where(Expense.crew_member_id == crew_member_id)
    if start:
        query = query.where(Expense.spent_on >= start)
    if end:
        query = query.where(Expense.spent_on <= end)
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = await db.scalars(
        query.order_by(Expense.spent_on.desc(), Expense.created_at.desc())
        .limit(page.limit)
        .offset(page.offset)
    )
    return Page(
        items=[await _expense_out(db, e) for e in rows],
        total=total or 0,
        limit=page.limit,
        offset=page.offset,
    )


# --- account book and summary ---------------------------------------------------------------


async def ledger(db: AsyncSession, ctx: StudioContext, client_id: uuid.UUID) -> schemas.LedgerOut:
    """The client's account, oldest first. Charges are issued invoices, plus the agreed total of each
    booked booking that has no invoice yet (so payments against a booking don't read as money owed
    back). Payments and credit notes are credits; refunds are charges. Queries and cancelled
    bookings charge nothing."""
    require_read(ctx)
    client = await db.scalar(select(Client).where(Client.id == client_id, Client.studio_id == ctx.studio_id))
    if client is None:
        raise NotFoundError("Client not found.")
    invoices = list(
        await db.scalars(
            select(Invoice).where(Invoice.client_id == client_id, Invoice.status == InvoiceStatus.ISSUED)
        )
    )
    payments = await db.scalars(
        select(Payment).where(Payment.client_id == client_id, Payment.voided_at.is_(None))
    )
    invoiced_orders = {inv.order_id for inv in invoices if inv.order_id}
    from app.features.bookings.models import Order, OrderStatus

    booked = await db.scalars(
        select(Order).where(
            Order.studio_id == ctx.studio_id,
            Order.client_id == client_id,
            Order.status.in_([OrderStatus.CONFIRMED, OrderStatus.COMPLETED]),
            Order.total_amount_paise > 0,
        )
    )
    raw: list[tuple[date, int, schemas.LedgerEntry]] = []
    for order in booked:
        if order.id in invoiced_orders:
            continue
        when = order.created_at.date()
        raw.append(
            (
                when,
                0,
                schemas.LedgerEntry(
                    date=when,
                    kind="booking",
                    reference=order.title,
                    description="Agreed total, not invoiced yet",
                    debit_paise=order.total_amount_paise or 0,
                    credit_paise=0,
                    balance_paise=0,
                    document_id=order.id,
                ),
            )
        )
    for inv in invoices:
        raw.append(
            (
                inv.issue_date,
                0,
                schemas.LedgerEntry(
                    date=inv.issue_date,
                    kind="invoice",
                    reference=inv.number,
                    description="Invoice",
                    debit_paise=inv.total_paise,
                    credit_paise=0,
                    balance_paise=0,
                    document_id=inv.id,
                ),
            )
        )
    for cn in await db.scalars(
        select(CreditNote).where(
            CreditNote.studio_id == ctx.studio_id,
            CreditNote.invoice_id.in_([inv.id for inv in invoices]),
        )
    ):
        raw.append(
            (
                cn.issue_date,
                1,
                schemas.LedgerEntry(
                    date=cn.issue_date,
                    kind="credit_note",
                    reference=cn.number,
                    description="Credit note",
                    debit_paise=0,
                    credit_paise=cn.total_paise,
                    balance_paise=0,
                    document_id=cn.id,
                ),
            )
        )
    for pay in payments:
        refund = pay.amount_paise < 0
        raw.append(
            (
                pay.paid_on,
                2,
                schemas.LedgerEntry(
                    date=pay.paid_on,
                    kind="refund" if refund else "payment",
                    reference=pay.receipt_number,
                    description=f"{'Refund' if refund else 'Payment'} ({pay.method.replace('_', ' ')})",
                    debit_paise=-pay.amount_paise if refund else 0,
                    credit_paise=0 if refund else pay.amount_paise,
                    balance_paise=0,
                    document_id=pay.id,
                ),
            )
        )
    raw.sort(key=lambda r: (r[0], r[1]))
    balance = 0
    entries = []
    for _, _, entry in raw:
        balance += entry.debit_paise - entry.credit_paise
        entries.append(entry.model_copy(update={"balance_paise": balance}))
    invoiced = sum(e.debit_paise for e in entries if e.kind == "invoice")
    agreed = sum(e.debit_paise for e in entries if e.kind == "booking")
    received = sum(e.credit_paise for e in entries if e.kind == "payment") - sum(
        e.debit_paise for e in entries if e.kind == "refund"
    )
    credited = sum(e.credit_paise for e in entries if e.kind == "credit_note")
    return schemas.LedgerOut(
        client_id=client.id,
        client_name=client.full_name,
        invoiced_paise=invoiced,
        agreed_paise=agreed,
        received_paise=received,
        credited_paise=credited,
        balance_paise=invoiced + agreed - credited - received,
        entries=entries,
    )


def _month_starts(today: date, months: int) -> list[date]:
    """First day of each of the last `months` calendar months, oldest first, ending with this month."""
    out: list[date] = []
    y, m = today.year, today.month
    for _ in range(months):
        out.append(date(y, m, 1))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return out[::-1]


async def trends(db: AsyncSession, ctx: StudioContext, months: int, today: date) -> list[schemas.MonthTrend]:
    """Invoiced, received and spent per calendar month, for the dashboard and billing charts.
    Same rules as `summary`: issued invoices only, voided payments excluded."""
    require_read(ctx)
    starts = _month_starts(today, months)
    first = starts[0]

    async def by_month(column: Any, amount: Any, *where: Any) -> dict[str, int]:
        bucket = func.to_char(column, "YYYY-MM")
        rows = await db.execute(
            select(bucket, func.coalesce(func.sum(amount), 0)).where(column >= first, *where).group_by(bucket)
        )
        return {k: int(v) for k, v in rows.all()}

    invoiced = await by_month(
        Invoice.issue_date,
        Invoice.total_paise,
        Invoice.studio_id == ctx.studio_id,
        Invoice.status == InvoiceStatus.ISSUED,
    )
    credited = await by_month(
        CreditNote.issue_date, CreditNote.total_paise, CreditNote.studio_id == ctx.studio_id
    )
    received = await by_month(
        Payment.paid_on, Payment.amount_paise, Payment.studio_id == ctx.studio_id, Payment.voided_at.is_(None)
    )
    spent = await by_month(Expense.spent_on, Expense.amount_paise, Expense.studio_id == ctx.studio_id)
    return [
        schemas.MonthTrend(
            month=(key := d.strftime("%Y-%m")),
            invoiced_paise=invoiced.get(key, 0) - credited.get(key, 0),
            received_paise=received.get(key, 0),
            expenses_paise=spent.get(key, 0),
        )
        for d in starts
    ]


async def summary(db: AsyncSession, ctx: StudioContext, start: date, end: date) -> schemas.SummaryOut:
    require_read(ctx)
    if end < start:
        raise UnprocessableError("The end date is before the start date.", code="invalid_range")
    invoiced = await db.scalar(
        select(func.coalesce(func.sum(Invoice.total_paise), 0)).where(
            Invoice.studio_id == ctx.studio_id,
            Invoice.status == InvoiceStatus.ISSUED,
            Invoice.issue_date.between(start, end),
        )
    )
    credited = await db.scalar(
        select(func.coalesce(func.sum(CreditNote.total_paise), 0)).where(
            CreditNote.studio_id == ctx.studio_id, CreditNote.issue_date.between(start, end)
        )
    )
    all_credited = await db.scalar(
        select(func.coalesce(func.sum(CreditNote.total_paise), 0)).where(
            CreditNote.studio_id == ctx.studio_id
        )
    )
    received = await db.scalar(
        select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
            Payment.studio_id == ctx.studio_id,
            Payment.voided_at.is_(None),
            Payment.paid_on.between(start, end),
        )
    )
    spent = await db.scalar(
        select(func.coalesce(func.sum(Expense.amount_paise), 0)).where(
            Expense.studio_id == ctx.studio_id, Expense.spent_on.between(start, end)
        )
    )
    all_invoiced = await db.scalar(
        select(func.coalesce(func.sum(Invoice.total_paise), 0)).where(
            Invoice.studio_id == ctx.studio_id, Invoice.status == InvoiceStatus.ISSUED
        )
    )
    paid_against = await db.scalar(
        select(func.coalesce(func.sum(Payment.amount_paise), 0))
        .join(Invoice, Invoice.id == Payment.invoice_id)
        .where(
            Payment.studio_id == ctx.studio_id,
            Payment.voided_at.is_(None),
            Invoice.status == InvoiceStatus.ISSUED,
        )
    )
    return schemas.SummaryOut(
        start=start,
        end=end,
        invoiced_paise=int(invoiced or 0) - int(credited or 0),
        received_paise=int(received or 0),
        expenses_paise=int(spent or 0),
        outstanding_paise=int((all_invoiced or 0) - (all_credited or 0) - (paid_against or 0)),
    )


async def expenses_by_order(db: AsyncSession, order_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not order_ids:
        return {}
    totals: dict[uuid.UUID, int] = defaultdict(int)
    for oid, amount in await db.execute(
        select(Expense.order_id, func.sum(Expense.amount_paise))
        .where(Expense.order_id.in_(order_ids))
        .group_by(Expense.order_id)
    ):
        if oid is not None:
            totals[oid] = int(amount)
    return dict(totals)
