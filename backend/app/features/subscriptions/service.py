"""Studio subscriptions (PRD O): trial, plans, AI event packs, Razorpay checkout (cards and UPI
AutoPay), server-side signature verification, idempotent webhooks, and the platform's GST
invoices. Plans and prices come from the database (set by the platform admin)."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.billing import gst, pdf
from app.features.gallery.models import Gallery
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.features.subscriptions.models import (
    AiPack,
    InvoiceCounter,
    PaymentEvent,
    Plan,
    PlatformPayment,
    Subscription,
)
from app.integrations import razorpay_client

log = structlog.get_logger(__name__)
GST_RATE = 18
ACTIVE = ("trialing", "active")


def _now() -> datetime:
    return datetime.now(UTC)


# --- schemas ---------------------------------------------------------------------------------


class PlanOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    description: str | None
    price_paise: int | None
    gst_paise: int | None
    interval: str
    max_active_events: int | None
    ai_events_included: int
    on_sale: bool


class PackOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    events: int
    price_paise: int | None
    gst_paise: int | None
    on_sale: bool


class SubscriptionOut(BaseModel):
    plan: PlanOut
    status: str
    trial_ends_at: datetime | None
    current_period_end: datetime | None
    ai_credits: int
    active_events: int
    payments_configured: bool
    razorpay_key_id: str | None
    plans: list[PlanOut]
    packs: list[PackOut]


class CheckoutOut(BaseModel):
    key_id: str
    subscription_id: str | None = None
    order_id: str | None = None
    amount_paise: int | None = None
    name: str


class VerifyIn(BaseModel):
    razorpay_payment_id: str
    razorpay_signature: str
    razorpay_subscription_id: str | None = None
    razorpay_order_id: str | None = None


class PlatformPaymentOut(BaseModel):
    id: uuid.UUID
    kind: str
    amount_paise: int
    gst_paise: int
    status: str
    invoice_number: str | None
    created_at: datetime


def _gst(price: int | None) -> int | None:
    return None if price is None else (price * GST_RATE + 50) // 100


def plan_out(p: Plan) -> PlanOut:
    return PlanOut(
        id=p.id,
        code=p.code,
        name=p.name,
        description=p.description,
        price_paise=p.price_paise,
        gst_paise=_gst(p.price_paise),
        interval=p.interval,
        max_active_events=p.max_active_events,
        ai_events_included=p.ai_events_included,
        on_sale=bool(p.price_paise and p.razorpay_plan_id and p.is_public),
    )


# --- subscription state ---------------------------------------------------------------------


async def ensure(db: AsyncSession, studio: Studio) -> Subscription:
    """Every studio has a subscription row; new studios start a trial on the best public plan."""
    sub = await db.scalar(select(Subscription).where(Subscription.studio_id == studio.id))
    if sub is not None:
        return sub
    plan = await db.scalar(
        select(Plan)
        .where(Plan.is_public.is_(True))
        .order_by(Plan.ai_events_included.desc(), Plan.sort_order.desc())
        .limit(1)
    )
    if plan is None:
        plan = Plan(code="trial", name="Trial", interval="month", ai_events_included=1, is_public=False)
        db.add(plan)
        await db.flush()
    settings = get_settings()
    days = settings.trial_days + (settings.referral_bonus_days if studio.referred_by_studio_id else 0)
    # Parallel requests (e.g. several uploads at once) can all get here: insert once, then read.
    await db.execute(
        pg_insert(Subscription)
        .values(
            studio_id=studio.id,
            plan_id=plan.id,
            status="trialing",
            trial_ends_at=_now() + timedelta(days=days),
            ai_credits=max(plan.ai_events_included, 1),
        )
        .on_conflict_do_nothing(index_elements=[Subscription.studio_id])
    )
    sub = await db.scalar(
        select(Subscription)
        .where(Subscription.studio_id == studio.id)
        .execution_options(populate_existing=True)
    )
    assert sub is not None
    return sub


def is_active(sub: Subscription) -> bool:
    if sub.status == "trialing":
        return bool(sub.trial_ends_at and sub.trial_ends_at > _now())
    return sub.status == "active" and (
        sub.current_period_end is None or sub.current_period_end > _now() - timedelta(days=3)
    )


async def require_active(db: AsyncSession, studio: Studio) -> Subscription:
    if studio.suspended_at:
        raise ForbiddenError("This studio is suspended. Contact support.", code="studio_suspended")
    sub = await ensure(db, studio)
    if not is_active(sub):
        raise ConflictError(
            "Your plan has ended. Choose a plan to keep publishing and uploading.",
            code="subscription_required",
        )
    return sub


async def check_event_limit(db: AsyncSession, studio: Studio, gallery: Gallery) -> None:
    sub = await require_active(db, studio)
    plan = await db.get_one(Plan, sub.plan_id)
    if plan.max_active_events is None or gallery.published:
        return
    active = await db.scalar(
        select(func.count())
        .select_from(Gallery)
        .where(Gallery.studio_id == studio.id, Gallery.published.is_(True), Gallery.expires_at > _now())
    )
    if (active or 0) >= plan.max_active_events:
        raise ConflictError(
            f"Your plan allows {plan.max_active_events} live galleries. Unpublish one or upgrade.",
            code="plan_limit",
        )


async def enable_ai(db: AsyncSession, studio: Studio, gallery: Gallery) -> None:
    """Turns on face matching for one event, using one AI event credit."""
    if gallery.ai_enabled:
        return
    sub = await require_active(db, studio)
    if sub.ai_credits < 1:
        raise ConflictError(
            "You've used your AI events. Buy an AI event pack to turn on face matching.",
            code="no_ai_credits",
        )
    sub.ai_credits -= 1
    gallery.ai_enabled = True


async def status(db: AsyncSession, ctx: StudioContext) -> SubscriptionOut:
    sub = await ensure(db, ctx.studio)
    await db.commit()
    plan = await db.get_one(Plan, sub.plan_id)
    plans = list(await db.scalars(select(Plan).where(Plan.is_public.is_(True)).order_by(Plan.sort_order)))
    packs = list(await db.scalars(select(AiPack).where(AiPack.is_public.is_(True)).order_by(AiPack.events)))
    active_events = await db.scalar(
        select(func.count())
        .select_from(Gallery)
        .where(
            Gallery.studio_id == ctx.studio_id,
            Gallery.published.is_(True),
            Gallery.expires_at > _now(),
        )
    )
    settings = get_settings()
    return SubscriptionOut(
        plan=plan_out(plan),
        status=sub.status if is_active(sub) or sub.status != "trialing" else "expired",
        trial_ends_at=sub.trial_ends_at,
        current_period_end=sub.current_period_end,
        ai_credits=sub.ai_credits,
        active_events=int(active_events or 0),
        payments_configured=razorpay_client.configured(),
        razorpay_key_id=settings.razorpay_key_id,
        plans=[plan_out(p) for p in plans],
        packs=[
            PackOut(
                id=k.id,
                code=k.code,
                name=k.name,
                events=k.events,
                price_paise=k.price_paise,
                gst_paise=_gst(k.price_paise),
                on_sale=bool(k.price_paise),
            )
            for k in packs
        ],
    )


# --- checkout and verification --------------------------------------------------------------


async def checkout_plan(db: AsyncSession, ctx: StudioContext, plan_code: str) -> CheckoutOut:
    ctx.require(Capability.STUDIO_MANAGE)
    plan = await db.scalar(select(Plan).where(Plan.code == plan_code, Plan.is_public.is_(True)))
    if plan is None or not (plan.price_paise and plan.razorpay_plan_id):
        raise UnprocessableError("This plan isn't available to buy yet.", code="plan_not_on_sale")
    sub = await ensure(db, ctx.studio)
    created = await razorpay_client.create_subscription(
        plan.razorpay_plan_id,
        total_count=10 if plan.interval == "year" else 120,
        notes={"studio_id": str(ctx.studio_id), "plan": plan.code},
    )
    sub.razorpay_subscription_id, sub.pending_plan_id = str(created["id"]), plan.id
    await db.commit()
    key_id, _ = razorpay_client._auth()
    return CheckoutOut(key_id=key_id, subscription_id=sub.razorpay_subscription_id, name=plan.name)


async def checkout_pack(db: AsyncSession, ctx: StudioContext, pack_code: str) -> CheckoutOut:
    ctx.require(Capability.STUDIO_MANAGE)
    pack = await db.scalar(select(AiPack).where(AiPack.code == pack_code, AiPack.is_public.is_(True)))
    if pack is None or not pack.price_paise:
        raise UnprocessableError("This pack isn't available to buy yet.", code="pack_not_on_sale")
    tax = _gst(pack.price_paise) or 0
    amount = pack.price_paise + tax  # computed on the server, never sent by the browser
    order = await razorpay_client.create_order(
        amount,
        f"pack-{uuid.uuid4().hex[:12]}",
        {"studio_id": str(ctx.studio_id), "pack": pack.code},
    )
    db.add(
        PlatformPayment(
            studio_id=ctx.studio_id,
            kind="ai_pack",
            reference_id=pack.id,
            razorpay_order_id=str(order["id"]),
            amount_paise=amount,
            gst_paise=tax,
            status="created",
        )
    )
    await db.commit()
    key_id, _ = razorpay_client._auth()
    return CheckoutOut(key_id=key_id, order_id=str(order["id"]), amount_paise=amount, name=pack.name)


async def _next_invoice_number(db: AsyncSession) -> str:
    now = _now()
    start = now.year if now.month >= 4 else now.year - 1
    fy = f"{start}-{str(start + 1)[2:]}"
    counter = await db.scalar(
        select(InvoiceCounter).where(InvoiceCounter.financial_year == fy).with_for_update()
    )
    if counter is None:
        counter = InvoiceCounter(financial_year=fy, next_number=1)
        db.add(counter)
        await db.flush()
    number = f"PLT/{fy}/{counter.next_number:04d}"
    counter.next_number += 1
    return number


async def _capture(db: AsyncSession, payment: PlatformPayment, payment_id: str) -> None:
    if payment.status == "captured":
        return
    payment.status, payment.razorpay_payment_id, payment.captured_at = (
        "captured",
        payment_id,
        _now(),
    )
    payment.invoice_number = await _next_invoice_number(db)
    if payment.kind == "ai_pack" and payment.reference_id:
        pack = await db.get_one(AiPack, payment.reference_id)
        studio = await db.get_one(Studio, payment.studio_id)
        sub = await ensure(db, studio)
        sub.ai_credits += pack.events


async def _activate(db: AsyncSession, sub: Subscription, payment_id: str | None) -> None:
    plan = await db.get_one(Plan, sub.pending_plan_id or sub.plan_id)
    first_payment = sub.status != "active"
    sub.plan_id, sub.pending_plan_id, sub.status = plan.id, None, "active"
    base = max(sub.current_period_end or _now(), _now())
    sub.current_period_end = base + (timedelta(days=365) if plan.interval == "year" else timedelta(days=31))
    sub.ai_credits += plan.ai_events_included
    if payment_id and not await db.scalar(
        select(PlatformPayment.id).where(PlatformPayment.razorpay_payment_id == payment_id)
    ):
        price = plan.price_paise or 0
        tax = _gst(price) or 0
        payment = PlatformPayment(
            studio_id=sub.studio_id,
            kind="subscription",
            reference_id=plan.id,
            amount_paise=price + tax,
            gst_paise=tax,
            status="created",
        )
        db.add(payment)
        await db.flush()
        await _capture(db, payment, payment_id)
    if first_payment:
        await _reward_referrer(db, sub.studio_id)


async def _reward_referrer(db: AsyncSession, studio_id: uuid.UUID) -> None:
    studio = await db.get_one(Studio, studio_id)
    if not studio.referred_by_studio_id:
        return
    referrer = await db.get(Studio, studio.referred_by_studio_id)
    if referrer is None:
        return
    sub = await ensure(db, referrer)
    bonus = timedelta(days=30)
    if sub.status == "active" and sub.current_period_end:
        sub.current_period_end += bonus
    elif sub.trial_ends_at:
        sub.trial_ends_at = max(sub.trial_ends_at, _now()) + bonus
    from app.features.notifications.service import notify

    notify(
        db,
        referrer.id,
        "referral_reward",
        f"{studio.name} joined with your referral",
        "30 days were added to your plan.",
        "/settings/plan",
    )


async def verify(db: AsyncSession, ctx: StudioContext, data: VerifyIn) -> SubscriptionOut:
    """Checkout success is trusted only after the HMAC signature checks out (ADR 0011)."""
    if data.razorpay_subscription_id:
        sub = await db.scalar(
            select(Subscription).where(
                Subscription.studio_id == ctx.studio_id,
                Subscription.razorpay_subscription_id == data.razorpay_subscription_id,
            )
        )
        if sub is None or not razorpay_client.verify_subscription_signature(
            data.razorpay_payment_id, data.razorpay_subscription_id, data.razorpay_signature
        ):
            raise UnprocessableError("We couldn't confirm that payment.", code="bad_signature")
        await _activate(db, sub, data.razorpay_payment_id)
    elif data.razorpay_order_id:
        payment = await db.scalar(
            select(PlatformPayment).where(
                PlatformPayment.studio_id == ctx.studio_id,
                PlatformPayment.razorpay_order_id == data.razorpay_order_id,
            )
        )
        if payment is None or not razorpay_client.verify_order_signature(
            data.razorpay_order_id, data.razorpay_payment_id, data.razorpay_signature
        ):
            raise UnprocessableError("We couldn't confirm that payment.", code="bad_signature")
        await _capture(db, payment, data.razorpay_payment_id)
    else:
        raise UnprocessableError("Missing payment details.", code="bad_signature")
    audit.record(db, "subscription.payment_verified", actor_user_id=ctx.user.id, studio_id=ctx.studio_id)
    await db.commit()
    return await status(db, ctx)


async def handle_webhook(db: AsyncSession, body: bytes, signature: str, event: dict[str, Any]) -> None:
    if not razorpay_client.verify_webhook(body, signature):
        raise ForbiddenError("Invalid signature.", code="bad_signature")
    event_id = str(event.get("id") or event.get("event_id") or "")
    if not event_id:
        raise UnprocessableError("Missing event id.")
    if await db.scalar(
        select(PaymentEvent.id).where(PaymentEvent.provider == "razorpay", PaymentEvent.event_id == event_id)
    ):
        return  # replay: already handled
    record = PaymentEvent(
        provider="razorpay", event_id=event_id, event_type=str(event.get("event")), payload=event
    )
    db.add(record)
    await db.flush()
    kind = record.event_type
    entity = event.get("payload", {})
    try:
        if kind in ("subscription.activated", "subscription.charged"):
            sub_id = entity["subscription"]["entity"]["id"]
            payment_id = entity.get("payment", {}).get("entity", {}).get("id")
            sub = await db.scalar(select(Subscription).where(Subscription.razorpay_subscription_id == sub_id))
            if sub:
                await _activate(db, sub, payment_id)
        elif kind in ("subscription.halted", "subscription.pending"):
            sub_id = entity["subscription"]["entity"]["id"]
            sub = await db.scalar(select(Subscription).where(Subscription.razorpay_subscription_id == sub_id))
            if sub:
                sub.status = "past_due"
        elif kind == "subscription.cancelled":
            sub_id = entity["subscription"]["entity"]["id"]
            sub = await db.scalar(select(Subscription).where(Subscription.razorpay_subscription_id == sub_id))
            if sub:
                sub.status = "cancelled"
        elif kind == "payment.captured":
            pay = entity["payment"]["entity"]
            payment = await db.scalar(
                select(PlatformPayment).where(PlatformPayment.razorpay_order_id == pay.get("order_id"))
            )
            if payment:
                await _capture(db, payment, str(pay["id"]))
        elif kind == "refund.processed":
            refund = entity["refund"]["entity"]
            payment = await db.scalar(
                select(PlatformPayment).where(PlatformPayment.razorpay_payment_id == refund.get("payment_id"))
            )
            if payment:
                payment.refunded_paise = min(
                    payment.amount_paise, payment.refunded_paise + int(refund.get("amount", 0))
                )
                if payment.refunded_paise >= payment.amount_paise:
                    payment.status = "refunded"
        record.processed_at = _now()
    except (KeyError, TypeError) as exc:
        record.error = f"malformed payload: {exc}"[:300]
    await db.commit()


async def payments(db: AsyncSession, ctx: StudioContext) -> list[PlatformPaymentOut]:
    ctx.require(Capability.FINANCE_READ)
    rows = await db.scalars(
        select(PlatformPayment)
        .where(PlatformPayment.studio_id == ctx.studio_id, PlatformPayment.status != "created")
        .order_by(PlatformPayment.created_at.desc())
    )
    return [
        PlatformPaymentOut(
            id=p.id,
            kind=p.kind,
            amount_paise=p.amount_paise,
            gst_paise=p.gst_paise,
            status=p.status,
            invoice_number=p.invoice_number,
            created_at=p.created_at,
        )
        for p in rows
    ]


async def invoice_pdf(db: AsyncSession, ctx: StudioContext, payment_id: uuid.UUID) -> tuple[str, bytes]:
    """The platform's GST tax invoice for a subscription or pack payment."""
    ctx.require(Capability.FINANCE_READ)
    payment = await db.scalar(
        select(PlatformPayment).where(
            PlatformPayment.id == payment_id,
            PlatformPayment.studio_id == ctx.studio_id,
            PlatformPayment.invoice_number.is_not(None),
        )
    )
    if payment is None or payment.invoice_number is None:
        raise NotFoundError("Invoice not found.")
    settings = get_settings()
    from app.features.billing.service import default_profile

    buyer = await default_profile(db, ctx)
    place = buyer.state_code or settings.platform_state_code
    intra = place == settings.platform_state_code
    taxable = payment.amount_paise - payment.gst_paise
    item = "Studio plan subscription" if payment.kind == "subscription" else "AI event pack"
    data = pdf.InvoiceData(
        letterhead=pdf.Letterhead(
            name=settings.platform_legal_name,
            address=settings.platform_address,
            phone=None,
            email=None,
            gstin=settings.platform_gstin,
            state_code=settings.platform_state_code,
            bank_details=None,
        ),
        number=payment.invoice_number,
        issue_date=(payment.captured_at or payment.created_at).date(),
        due_date=None,
        client_name=buyer.name + (f" (GSTIN {buyer.gstin})" if buyer.gstin else ""),
        client_address=buyer.address,
        client_phone=buyer.phone,
        place_of_supply=place,
        tax_mode="exclusive",
        lines=[
            pdf.InvoiceLineData(
                description=item,
                sac_code="998314",
                quantity=1,
                unit_price_paise=taxable,
                gst_rate=GST_RATE,
                taxable_paise=taxable,
                tax_paise=payment.gst_paise,
            )
        ],
        subtotal_paise=taxable,
        cgst_paise=payment.gst_paise // 2 if intra else 0,
        sgst_paise=payment.gst_paise - payment.gst_paise // 2 if intra else 0,
        igst_paise=0 if intra else payment.gst_paise,
        total_paise=payment.amount_paise,
        paid_paise=payment.amount_paise - payment.refunded_paise,
        notes=None,
        cancelled=payment.status == "refunded",
        version=1,
    )
    assert gst.STATES  # place of supply names come from the shared state list
    return f"{payment.invoice_number.replace('/', '-')}.pdf", pdf.invoice_pdf(data)
