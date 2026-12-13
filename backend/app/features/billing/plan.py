"""Payment plans, the family's "I've paid" reports and the wedding tracking link.

A booking may have a payment plan: instalments with a label, a due date and an amount (owner decision
2026-12-06, reversing the earlier "no instalment schedules"). Payments are never tied to an instalment:
the money received on the booking fills the instalments in due order, so a payment recorded anywhere
in the app moves the plan forward. The family reports a payment on its link; nothing changes until the
studio approves it, which records the payment and its receipt.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.features.ai_entry.service import Extraction
from app.features.audit import service as audit
from app.features.billing import reminders, schemas
from app.features.billing import service as billing
from app.features.billing.images import screenshot_bytes
from app.features.billing.models import (
    BusinessProfile,
    Invoice,
    InvoiceStatus,
    Payment,
    PaymentMethod,
    PaymentPlanItem,
    PaymentReport,
    Quotation,
    ShareDocument,
    ShareLink,
)
from app.features.bookings.models import Order, OrderStatus
from app.features.notifications.service import notify
from app.features.profile import reviews as family_reviews
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio

MAX_PENDING_REPORTS = 10


def plan_status(items: list[PaymentPlanItem], received: int, today: date) -> list[schemas.PlanItemOut]:
    """Each instalment with the money that has reached it: received money fills them in due order
    (dated ones by date, undated ones last, then by position)."""
    ordered = sorted(items, key=lambda i: (i.due_on is None, i.due_on or date.max, i.position))
    left = received
    out: dict[uuid.UUID, schemas.PlanItemOut] = {}
    for item in ordered:
        paid = min(left, item.amount_paise)
        left -= paid
        status: schemas.PlanStatus
        if paid >= item.amount_paise:
            status = "paid"
        elif item.due_on is not None and item.due_on < today:
            status = "overdue"
        elif paid:
            status = "part_paid"
        else:
            status = "due"
        out[item.id] = schemas.PlanItemOut(
            id=item.id,
            label=item.label,
            due_on=item.due_on,
            amount_paise=item.amount_paise,
            paid_paise=paid,
            status=status,
        )
    return [out[i.id] for i in sorted(items, key=lambda i: i.position)]


async def _order(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, *, lock: bool = False) -> Order:
    query = select(Order).where(Order.id == order_id, Order.studio_id == ctx.studio_id)
    order = await db.scalar(query.with_for_update() if lock else query)
    if order is None:
        raise NotFoundError("Booking not found.")
    return order


async def _items(db: AsyncSession, studio_id: uuid.UUID, order_id: uuid.UUID) -> list[PaymentPlanItem]:
    rows = await db.scalars(
        select(PaymentPlanItem)
        .where(PaymentPlanItem.studio_id == studio_id, PaymentPlanItem.order_id == order_id)
        .order_by(PaymentPlanItem.position)
    )
    return list(rows)


async def _received(db: AsyncSession, order_id: uuid.UUID) -> int:
    return (await billing.paid_for_orders(db, [order_id])).get(order_id, 0)


async def _reports(
    db: AsyncSession, studio_id: uuid.UUID, order_id: uuid.UUID, labels: dict[uuid.UUID, str]
) -> list[schemas.PaymentReportOut]:
    rows = await db.execute(
        select(PaymentReport, PaymentReport.image.is_not(None))
        .where(PaymentReport.studio_id == studio_id, PaymentReport.order_id == order_id)
        .order_by(PaymentReport.created_at.desc())
        .limit(100)
    )
    listed = list(rows)
    dupes = await _duplicates(db, studio_id, [r for r, _ in listed if r.status == "pending"])
    return [
        schemas.PaymentReportOut(
            id=r.id,
            plan_item_id=r.plan_item_id,
            plan_label=labels.get(r.plan_item_id) if r.plan_item_id else None,
            name=r.name,
            amount_paise=r.amount_paise,
            paid_on=r.paid_on,
            method=r.method,
            reference=r.reference,
            status=r.status,
            has_image=has_image,
            payment_id=r.payment_id,
            created_at=r.created_at,
            duplicate=dupes.get(r.id),
        )
        for r, has_image in listed
    ]


def _norm_ref(column: Any) -> Any:
    return func.upper(func.replace(func.trim(column), " ", ""))


def norm_ref(text: str | None) -> str:
    return "".join((text or "").split()).upper()


async def _duplicates(
    db: AsyncSession, studio_id: uuid.UUID, reports: list[PaymentReport]
) -> dict[uuid.UUID, str]:
    """For each pending report with a reference (UTR), what else in the studio already has it: a
    recorded payment (its receipt) or another report. A warning for the studio, never a block."""
    refs = {norm_ref(r.reference) for r in reports if norm_ref(r.reference)}
    if not refs:
        return {}
    payments = (
        await db.execute(
            select(_norm_ref(Payment.reference), Payment.receipt_number, Payment.id).where(
                Payment.studio_id == studio_id,
                Payment.voided_at.is_(None),
                _norm_ref(Payment.reference).in_(refs),
            )
        )
    ).all()
    others = (
        await db.execute(
            select(_norm_ref(PaymentReport.reference), PaymentReport.id, PaymentReport.name).where(
                PaymentReport.studio_id == studio_id,
                PaymentReport.status != "declined",
                _norm_ref(PaymentReport.reference).in_(refs),
            )
        )
    ).all()
    out: dict[uuid.UUID, str] = {}
    for r in reports:
        ref = norm_ref(r.reference)
        if not ref:
            continue
        hit = next((num for pref, num, _pid in payments if pref == ref), None)
        if hit is not None:
            out[r.id] = f"Receipt {hit} already has this reference."
            continue
        twin = next((name for pref, rid, name in others if pref == ref and rid != r.id), None)
        if twin is not None:
            out[r.id] = f"Another report (by {twin}) has this reference."
    return out


async def _studio_today(db: AsyncSession, studio_id: uuid.UUID) -> date:
    from app.features.billing.documents import _studio_today

    return _studio_today(await db.get_one(Studio, studio_id))


async def get_plan(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> schemas.PaymentPlanOut:
    billing.require_read(ctx)
    order = await _order(db, ctx, order_id)
    items = await _items(db, ctx.studio_id, order.id)
    received = await _received(db, order.id)
    return schemas.PaymentPlanOut(
        items=plan_status(items, received, await _studio_today(db, ctx.studio_id)),
        planned_paise=sum(i.amount_paise for i in items),
        total_paise=order.total_amount_paise,
        received_paise=received,
        reports=await _reports(db, ctx.studio_id, order.id, {i.id: i.label for i in items}),
        reminders=await reminders.for_order(db, ctx.studio, order.id),
    )


async def save_plan(
    db: AsyncSession,
    ctx: StudioContext,
    order_id: uuid.UUID,
    data: schemas.PaymentPlanIn,
    *,
    commit: bool = True,
) -> schemas.PaymentPlanOut:
    """Replaces the plan. Reports already made keep their amounts; their instalment link is dropped
    when that instalment goes."""
    billing.require_manage(ctx)
    order = await _order(db, ctx, order_id)
    planned = sum(i.amount_paise for i in data.items)
    if planned > max(order.total_amount_paise, 0) and order.total_amount_paise > 0:
        raise UnprocessableError(
            "The instalments add up to more than the booking total.", code="plan_exceeds_total"
        )
    await db.execute(
        delete(PaymentPlanItem).where(
            PaymentPlanItem.studio_id == ctx.studio_id, PaymentPlanItem.order_id == order.id
        )
    )
    for n, item in enumerate(data.items):
        db.add(
            PaymentPlanItem(
                studio_id=ctx.studio_id,
                order_id=order.id,
                label=item.label,
                due_on=item.due_on,
                amount_paise=item.amount_paise,
                position=n,
            )
        )
    audit.record(
        db,
        "booking.payment_plan_saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=order.id,
        data={"items": len(data.items), "planned_paise": planned},
    )
    if commit:
        await db.commit()
    else:
        await db.flush()
    return await get_plan(db, ctx, order.id)


async def review_report(
    db: AsyncSession,
    ctx: StudioContext,
    order_id: uuid.UUID,
    report_id: uuid.UUID,
    data: schemas.ReviewPaymentReport,
) -> schemas.PaymentPlanOut:
    """Approve: records the payment (with its receipt) on the booking, with any corrections the
    studio made to the family's figures. Decline: nothing is recorded."""
    decision = data.decision
    billing.require_manage(ctx)
    # The booking is locked so two approvals (or an approval and a report) see the same balance.
    order = await _order(db, ctx, order_id, lock=True)
    report = await db.scalar(
        select(PaymentReport)
        .where(
            PaymentReport.id == report_id,
            PaymentReport.order_id == order.id,
            PaymentReport.studio_id == ctx.studio_id,
        )
        .with_for_update()
    )
    if report is None:
        raise NotFoundError("Payment report not found.")
    target = "approved" if decision == "approve" else "declined"
    if report.status == target:
        return await get_plan(db, ctx, order.id)
    if report.status != "pending":
        raise ConflictError("This payment report has already been reviewed.", code="report_reviewed")
    if decision == "approve":
        # The studio's corrections (typed, or drafted by Read with AI) are what gets recorded.
        report.amount_paise = data.amount_paise or report.amount_paise
        report.paid_on = data.paid_on or report.paid_on
        report.reference = data.reference or report.reference
        due = order.total_amount_paise - await _received(db, order.id)
        if order.total_amount_paise > 0 and report.amount_paise > due:
            from app.core.region import format_money

            raise ConflictError(
                f"Approving this would take the booking past its total: only "
                f"{format_money(max(due, 0), ctx.studio.country)} is still due. If you've already "
                "recorded this payment, decline the report.",
                code="report_exceeds_due",
            )
        payment = await billing.record_payment(
            db,
            ctx,
            schemas.PaymentIn(
                order_id=order.id,
                method=PaymentMethod(report.method),
                amount_paise=report.amount_paise,
                paid_on=report.paid_on,
                reference=report.reference,
                notes=f"Reported by {report.name}"[:500],
                payer_name=data.payer_name or report.name,
            ),
            commit=False,
        )
        report.payment_id = payment.id
    report.status = target
    report.reviewed_by = ctx.user.id
    audit.record(
        db,
        f"booking.payment_report_{target}",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=order.id,
        data={"report_id": str(report.id), "amount_paise": report.amount_paise},
    )
    await db.commit()
    return await get_plan(db, ctx, order.id)


async def read_report(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, report_id: uuid.UUID
) -> Extraction:
    """Read with AI: drafts amount, date and UTR from the family's screenshot for the studio to
    check in the approval form. Nothing is saved; it counts against the studio's daily AI limit."""
    from app.features.ai_entry import service as ai

    billing.require_manage(ctx)
    order = await _order(db, ctx, order_id)
    image = await db.scalar(
        select(PaymentReport.image).where(
            PaymentReport.id == report_id,
            PaymentReport.order_id == order.id,
            PaymentReport.studio_id == ctx.studio_id,
        )
    )
    if not image:
        raise NotFoundError("This report has no screenshot to read.", code="no_screenshot")
    # Stored screenshots are always re-encoded as JPEG (proofs.screenshot_bytes).
    return await ai.extract_image(ctx, "payment", image, "image/jpeg")


async def report_image(db: AsyncSession, ctx: StudioContext, report_id: uuid.UUID) -> bytes:
    billing.require_manage(ctx)
    data = await db.scalar(
        select(PaymentReport.image).where(
            PaymentReport.id == report_id, PaymentReport.studio_id == ctx.studio_id
        )
    )
    if not data:
        raise NotFoundError("Screenshot not found.")
    return data


# --- saved plans (presets) ---------------------------------------------------------------------


def presets_of(studio: Studio) -> list[schemas.PlanPreset]:
    out = []
    for raw in studio.payment_plan_presets or []:
        try:
            out.append(schemas.PlanPreset.model_validate(raw))
        except ValueError:
            continue
    return out


async def get_presets(ctx: StudioContext) -> list[schemas.PlanPreset]:
    billing.require_read(ctx)
    return presets_of(ctx.studio)


async def save_presets(
    db: AsyncSession, ctx: StudioContext, data: schemas.PlanPresetsIn
) -> list[schemas.PlanPreset]:
    billing.require_manage(ctx)
    kept = [p.model_copy(update={"id": p.id or uuid.uuid4()}) for p in data.presets]
    ctx.studio.payment_plan_presets = [p.model_dump(mode="json") for p in kept]
    audit.record(
        db,
        "billing.plan_presets_saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
        data={"presets": len(kept)},
    )
    await db.commit()
    return kept


def preset_items(
    preset: schemas.PlanPreset, total_paise: int, today: date, first: date | None, last: date | None
) -> list[schemas.PlanItemIn]:
    """The preset's parts as instalments: whole-rupee amounts (the last part takes the remainder,
    so they add up to the total exactly) and dates worked out from the function dates."""
    items: list[schemas.PlanItemIn] = []
    left = total_paise
    for n, part in enumerate(preset.parts):
        last_part = n == len(preset.parts) - 1
        amount = left if last_part else total_paise * part.percent // 100 // 100 * 100
        left -= amount
        due: date | None
        if part.anchor == "booking":
            due = today + timedelta(days=part.days)
        elif part.anchor == "before_first":
            due = first - timedelta(days=part.days) if first else None
            if due is not None and due < today:
                due = today
        elif part.anchor == "after_last":
            due = last + timedelta(days=part.days) if last else None
        else:
            due = None
        if amount > 0:
            items.append(schemas.PlanItemIn(label=part.label, due_on=due, amount_paise=amount))
    return items


async def apply_preset(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, preset_id: uuid.UUID
) -> schemas.PaymentPlanIn:
    """A preset worked out for this booking, for the studio to check and save. Nothing is saved."""
    billing.require_manage(ctx)
    query = select(Order).where(Order.id == order_id, Order.studio_id == ctx.studio_id)
    order = await db.scalar(query.options(selectinload(Order.functions)))
    if order is None:
        raise NotFoundError("Booking not found.")
    preset = next((p for p in presets_of(ctx.studio) if p.id == preset_id), None)
    if preset is None:
        raise NotFoundError("That saved plan no longer exists.", code="preset_not_found")
    if order.total_amount_paise <= 0:
        raise UnprocessableError("Set the booking total first.", code="plan_needs_total")
    dates = sorted(f.event_date for f in order.functions if f.event_date is not None)
    today = await _studio_today(db, ctx.studio_id)
    return schemas.PaymentPlanIn(
        items=preset_items(
            preset, order.total_amount_paise, today, dates[0] if dates else None, dates[-1] if dates else None
        )
    )


# --- the family's link -------------------------------------------------------------------------

TRACKED = (OrderStatus.CONFIRMED, OrderStatus.COMPLETED)


async def linked_order(db: AsyncSession, link: ShareLink) -> Order | None:
    """The booking a link tracks: a booking link always; a quotation link once its booking is booked."""
    order_id: uuid.UUID | None = None
    if link.document_type == ShareDocument.ORDER:
        order_id = link.document_id
    elif link.document_type == ShareDocument.QUOTATION:
        order_id = await db.scalar(
            select(Quotation.order_id).where(
                Quotation.id == link.document_id, Quotation.studio_id == link.studio_id
            )
        )
    if order_id is None:
        return None
    order = await db.scalar(
        select(Order)
        .where(Order.id == order_id, Order.studio_id == link.studio_id)
        .options(selectinload(Order.functions))
    )
    if order is None:
        return None
    if link.document_type == ShareDocument.QUOTATION and order.status not in TRACKED:
        return None
    return order


def _file_url(token: str, kind: str, doc_id: uuid.UUID | None = None) -> str:
    base = f"{get_settings().api_public_url.rstrip('/')}/api/v1/share/{token}/files/{kind}"
    return f"{base}/{doc_id}" if doc_id else base


def _time(fn: object) -> str | None:
    start, end = getattr(fn, "start_time", None), getattr(fn, "end_time", None)
    if start is None:
        return None
    label = start.strftime("%H:%M")
    return f"{label} to {end.strftime('%H:%M')}" if end else f"from {label}"


async def tracking(db: AsyncSession, link: ShareLink, order: Order) -> schemas.WeddingTracking:
    from app.features.billing.documents import _studio_today
    from app.features.billing.upi import pay_uri, qr_data_uri
    from app.features.bookings.deliverables import STATUS_LABEL, Deliverable
    from app.features.gallery.models import Gallery

    studio = await db.get_one(Studio, link.studio_id)
    today = _studio_today(studio)
    token = link.token
    profile = await db.scalar(
        select(BusinessProfile)
        .where(BusinessProfile.studio_id == studio.id)
        .order_by(BusinessProfile.is_default.desc(), BusinessProfile.created_at)
        .limit(1)
    )
    items = await _items(db, studio.id, order.id)
    received = await _received(db, order.id)
    plan = plan_status(items, received, today)
    balance = max(0, order.total_amount_paise - received)
    labels = {i.id: i.label for i in items}

    reports = await db.scalars(
        select(PaymentReport)
        .where(PaymentReport.order_id == order.id, PaymentReport.studio_id == studio.id)
        .order_by(PaymentReport.created_at.desc())
        .limit(20)
    )
    next_due = next((p for p in plan if p.status != "paid"), None)
    upi_amount = min((next_due.amount_paise - next_due.paid_paise) if next_due else balance, balance)
    upi_link = upi_qr = None
    if profile and profile.upi_id and studio.country == "IN" and balance and upi_amount > 0:
        note = f"{order.number} {next_due.label}" if next_due else order.number
        upi_link = pay_uri(profile.upi_id, profile.name, upi_amount, note)
        upi_qr = qr_data_uri(upi_link)

    docs: list[schemas.TrackDocument] = []
    q = await db.scalar(
        select(Quotation)
        .where(Quotation.order_id == order.id, Quotation.studio_id == studio.id)
        .options(selectinload(Quotation.versions))
    )
    if q is not None and _quote_version(q) is not None:
        docs.append(
            schemas.TrackDocument(
                kind="quotation",
                label=f"Quotation {q.number}" if q.number else "Quotation",
                detail=f"Version {_quote_version(q)}",
                url=_file_url(token, "quotation"),
            )
        )
    docs.append(
        schemas.TrackDocument(
            kind="booking", label="Booking summary", detail=order.number, url=_file_url(token, "booking")
        )
    )
    invoices = await db.scalars(
        select(Invoice)
        .where(
            Invoice.order_id == order.id,
            Invoice.studio_id == studio.id,
            Invoice.status == InvoiceStatus.ISSUED,
        )
        .order_by(Invoice.created_at)
    )
    for inv in invoices:
        docs.append(
            schemas.TrackDocument(
                kind="invoice",
                label=f"Invoice {inv.number}",
                amount_paise=inv.total_paise,
                url=_file_url(token, "invoice", inv.id),
            )
        )
    payments = await db.scalars(
        select(Payment)
        .where(Payment.order_id == order.id, Payment.studio_id == studio.id, Payment.voided_at.is_(None))
        .order_by(Payment.paid_on)
    )
    for p in payments:
        docs.append(
            schemas.TrackDocument(
                kind="receipt",
                label=f"Receipt {p.receipt_number}",
                amount_paise=p.amount_paise,
                url=_file_url(token, "receipt", p.id),
            )
        )

    deliverables = await db.scalars(
        select(Deliverable)
        .where(Deliverable.order_id == order.id, Deliverable.client_visible.is_(True))
        .order_by(Deliverable.position, Deliverable.created_at)
    )
    tracked = [
        schemas.TrackDeliverable(
            name=d.name,
            status=d.status,
            status_label=STATUS_LABEL[d.status],
            due_on=d.due_on,
            note=d.client_note,
            link=d.link if d.status in ("client_review", "ready", "delivered") else None,
        )
        for d in deliverables
    ]
    gallery = await db.scalar(select(Gallery).where(Gallery.order_id == order.id))
    gallery_url = (
        f"{get_settings().frontend_url}/g/{gallery.code}"
        if gallery is not None and gallery.expires_at.date() >= today
        else None
    )
    delivered = order.status == OrderStatus.COMPLETED or any(d.status == "delivered" for d in tracked)

    dated = sorted(
        order.functions, key=lambda f: (f.event_date is None, f.event_date or date.max, f.position)
    )
    return schemas.WeddingTracking(
        title=order.title,
        couple=" & ".join(n for n in (order.bride_name, order.groom_name) if n) or None,
        number=order.number,
        status=order.status,
        country=studio.country,
        first_date=next((f.event_date for f in dated if f.event_date), None),
        functions=[
            schemas.TrackFunction(
                name=f.name,
                event_date=f.event_date,
                tentative=f.date_tentative,
                time=_time(f),
                venue=f.venue,
                map_url=f.map_url,
            )
            for f in dated
        ],
        studio_phone=profile.phone if profile else None,
        studio_email=profile.email if profile else None,
        total_paise=order.total_amount_paise,
        received_paise=received,
        balance_paise=balance,
        plan=plan,
        reports=[
            schemas.TrackReport(
                plan_label=labels.get(r.plan_item_id) if r.plan_item_id else None,
                amount_paise=r.amount_paise,
                paid_on=r.paid_on,
                status=r.status,
            )
            for r in reports
        ],
        upi_id=profile.upi_id if profile and balance else None,
        upi_link=upi_link,
        upi_qr=upi_qr,
        upi_amount_paise=upi_amount if upi_link else None,
        upi_label=next_due.label if upi_link and next_due else None,
        bank_details=profile.bank_details if profile and balance else None,
        documents=docs,
        deliverables=tracked,
        gallery_url=gallery_url,
        review_url=studio.google_review_url if delivered else None,
        can_review=delivered,
        my_review=await family_reviews.for_order(db, order.id) if delivered else None,
    )


def _quote_version(q: Quotation) -> int | None:
    """The version the family sees: the agreed one, else the latest one the studio sent."""
    sent = {v.version for v in q.versions if v.sent_at is not None}
    if q.accepted_version in sent:
        return q.accepted_version
    return max(sent, default=None)


async def submit_report(db: AsyncSession, token: str, data: schemas.PaymentReportIn) -> None:
    """Public: the family says it has paid. The studio is told and approves or declines it."""
    from app.features.billing.documents import _live_link

    link = await _live_link(db, token, lock=True)
    order = await linked_order(db, link)
    if order is None:
        raise NotFoundError("This link doesn't take payments.", code="not_trackable")
    # A booking can have more than one live link: lock the booking so the balance check holds.
    await db.execute(select(Order.id).where(Order.id == order.id).with_for_update())
    if data.paid_on > await _studio_today(db, order.studio_id) + timedelta(days=1):
        raise UnprocessableError("The payment date can't be in the future.", code="future_date")
    prior = await db.scalar(
        select(PaymentReport.id).where(
            PaymentReport.order_id == order.id, PaymentReport.submission_key == data.submission_key
        )
    )
    if prior:
        return
    pending = await db.scalars(
        select(PaymentReport.amount_paise).where(
            PaymentReport.order_id == order.id, PaymentReport.status == "pending"
        )
    )
    amounts = list(pending)
    if len(amounts) >= MAX_PENDING_REPORTS:
        raise ConflictError(
            "The studio hasn't checked your last payments yet. Try again once they have.",
            code="too_many_reports",
        )
    balance = order.total_amount_paise - await _received(db, order.id) - sum(amounts)
    if data.amount_paise > balance:
        raise ConflictError("That's more than the balance due.", code="report_exceeds_due")
    plan_item_id = None
    if data.plan_item_id is not None:
        plan_item_id = await db.scalar(
            select(PaymentPlanItem.id).where(
                PaymentPlanItem.id == data.plan_item_id, PaymentPlanItem.order_id == order.id
            )
        )
        if plan_item_id is None:
            raise UnprocessableError("That instalment isn't on this booking.", code="invalid_plan_item")
    db.add(
        PaymentReport(
            studio_id=order.studio_id,
            order_id=order.id,
            plan_item_id=plan_item_id,
            submission_key=data.submission_key,
            name=data.name,
            amount_paise=data.amount_paise,
            paid_on=data.paid_on,
            method=data.method,
            reference=data.reference or None,
            image=screenshot_bytes(data.screenshot),
        )
    )
    studio = await db.get_one(Studio, order.studio_id)
    from app.core.region import format_money

    notify(
        db,
        order.studio_id,
        "booking_payment_reported",
        f"{data.name} says they paid {format_money(data.amount_paise, studio.country)}"[:160],
        f"{order.title}. Check it against your bank or cash, then approve it to record the payment.",
        f"/bookings/{order.id}?tab=money",
    )
    await db.commit()
