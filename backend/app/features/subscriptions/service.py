"""Studio subscriptions (PRD O): trial, plans, AI event packs, Razorpay checkout (cards and UPI
AutoPay), server-side signature verification, idempotent webhooks, renewals, failed-payment
grace, cancel, upgrade/downgrade, and the platform's GST invoices.

Plans, prices and limits come from the database (set by the platform admin); nothing here
hardcodes a price.

How plan changes work (Razorpay can't change the plan of a UPI AutoPay mandate, so every change
is a new Razorpay subscription that replaces the old one once paid):
- During the trial, a paid plan is authorised now and first charged when the trial ends.
- With no paid period running (expired, cancelled, free), the plan is charged at checkout.
- Upgrade: the new plan applies at once; checkout charges the prorated difference for the rest
  of the period as an upfront add-on, and the new plan renews from the old period end.
- Downgrade (or picking a plan again after cancelling): applies from the period end.
- Free: no checkout. Takes over when the trial or paid period ends (renewal is cancelled).
- Cancel: stops renewal; access runs to the period end, then Free (if offered) or nothing.
- A failed renewal keeps access for `subscription_grace_days` while Razorpay retries.
"""

import asyncio
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.billing import gst, pdf
from app.features.gallery.models import Gallery
from app.features.notifications import service as notifications
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.features.subscriptions import entitlements
from app.features.subscriptions.entitlements import Limit
from app.features.subscriptions.models import (
    AiPack,
    InvoiceCounter,
    PaymentEvent,
    Plan,
    PlatformPayment,
    Subscription,
    SubscriptionCheckout,
)
from app.features.subscriptions.schemas import (
    CatalogueOut,
    ChangeKind,
    ChangeQuoteOut,
    CheckoutOut,
    EntitlementsOut,
    PackOut,
    PlanOut,
    PlatformPaymentOut,
    SubscriptionOut,
    VerifyIn,
)
from app.integrations import razorpay_client
from app.jobs.queue import enqueue

log = structlog.get_logger(__name__)
GST_RATE = 18
PERIOD_DAYS = {"month": 30, "year": 365}
RAZORPAY_PERIOD = {"month": "monthly", "year": "yearly"}
TOTAL_CYCLES = {"month": 120, "year": 10}  # ten years of renewals
# Razorpay needs start_at in the future; closer than this, the plan just starts at checkout.
MIN_DEFERRED_START = timedelta(minutes=15)


def _now() -> datetime:
    return datetime.now(UTC)


def _gst(price: int | None) -> int | None:
    return None if price is None else (price * GST_RATE + 50) // 100


def _gross(price: int) -> int:
    return price + (_gst(price) or 0)


def _gst_in(gross: int) -> int:
    """GST inside a GST-inclusive amount."""
    return gross - (gross * 100 + (100 + GST_RATE) // 2) // (100 + GST_RATE)


def _grace() -> timedelta:
    return timedelta(days=get_settings().subscription_grace_days)


def _on_sale(price: int | None, placeholder: bool, public: bool) -> bool:
    """A placeholder price is never sold in production (pricing isn't decided)."""
    return public and price is not None and not (placeholder and get_settings().is_production)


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
        gallery_days=p.gallery_days,
        price_placeholder=p.price_placeholder,
        on_sale=_on_sale(p.price_paise, p.price_placeholder, p.is_public),
        features=sorted(k for k, v in _features(p).items() if v and k not in _SOON),
        coming_soon=sorted(k for k, v in _features(p).items() if v and k in _SOON),
        limits=entitlements.clean_limits(p.limits),
    )


_SOON = {f.value for f in entitlements.COMING_SOON}


def _features(p: Plan) -> dict[str, bool]:
    return entitlements.clean_features(p.features)


# Packs the plan page sells: Spotlight events and more weddings (AI credit packs are offered by the
# usage bar).
_SPOTLIGHT_PACKS = (
    select(AiPack)
    .where(AiPack.is_public.is_(True), AiPack.kind.in_(("spotlight", "weddings")))
    .order_by(AiPack.kind, AiPack.events)
)


def pack_out(k: AiPack) -> PackOut:
    return PackOut(
        id=k.id,
        code=k.code,
        name=k.name,
        events=k.events,
        kind=k.kind,
        price_paise=k.price_paise,
        gst_paise=_gst(k.price_paise),
        price_placeholder=k.price_placeholder,
        on_sale=_on_sale(k.price_paise, k.price_placeholder, k.is_public) and bool(k.price_paise),
    )


# --- subscription state ---------------------------------------------------------------------


async def ensure(db: AsyncSession, studio: Studio) -> Subscription:
    """Every studio has a subscription row; new studios start a trial on the best public plan."""
    sub = await db.scalar(select(Subscription).where(Subscription.studio_id == studio.id))
    if sub is not None:
        await _settle(db, sub)
        return sub
    plan = await entitlements.trial_plan(db)
    if plan is None:
        plan = Plan(code="trial", name="Trial", interval="month", ai_events_included=1, is_public=False)
        db.add(plan)
        await db.flush()
    # Parallel requests (e.g. several uploads at once) can all get here: insert once, then read.
    await db.execute(
        pg_insert(Subscription)
        .values(
            studio_id=studio.id,
            plan_id=plan.id,
            status="trialing",
            trial_ends_at=_now() + timedelta(days=get_settings().trial_days),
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


def _trial_running(sub: Subscription) -> bool:
    return sub.status == "trialing" and bool(sub.trial_ends_at and sub.trial_ends_at > _now())


async def _paid_period_running(db: AsyncSession, sub: Subscription) -> bool:
    if sub.status not in ("active", "past_due", "cancelled") or sub.current_period_end is None:
        return False
    plan = await db.get_one(Plan, sub.plan_id)
    return bool(plan.price_paise) and sub.current_period_end > _now()


def _switch_to(sub: Subscription, plan: Plan) -> None:
    """Moves to a plan with nothing to pay (Free): no period, no Razorpay subscription."""
    sub.plan_id, sub.status, sub.current_period_end = plan.id, "active", None
    sub.razorpay_subscription_id = sub.pending_plan_id = sub.scheduled_plan_id = None
    sub.cancel_at_period_end, sub.grace_ends_at = False, None
    sub.ai_credits += plan.ai_events_included


async def _settle(db: AsyncSession, sub: Subscription) -> None:
    """Applies a scheduled move to Free once the trial or paid period is over (also covers a
    missed cancellation webhook)."""
    ends = sub.trial_ends_at if sub.status == "trialing" else sub.current_period_end
    if ends is None or ends > _now():
        return
    if sub.scheduled_plan_id is not None:
        if sub.status == "trialing" and sub.razorpay_subscription_id:
            return  # a paid plan was chosen after Free; its first charge decides
        _switch_to(sub, await db.get_one(Plan, sub.scheduled_plan_id))
    elif sub.cancel_at_period_end:
        sub.status, sub.cancel_at_period_end = "cancelled", False
        sub.razorpay_subscription_id = sub.pending_plan_id = None


def is_active(sub: Subscription) -> bool:
    now = _now()
    if sub.status == "trialing":
        end = sub.trial_ends_at
        if end is not None and sub.razorpay_subscription_id:
            end += _grace()  # a plan was chosen: its first charge is on its way
        return bool(end and end > now)
    if sub.status == "active":
        # Renewal webhooks can lag the period end; a failed charge moves to past_due.
        return sub.current_period_end is None or sub.current_period_end + _grace() > now
    if sub.status == "past_due":
        return bool(sub.grace_ends_at and sub.grace_ends_at > now)
    if sub.status == "cancelled":
        return bool(sub.current_period_end and sub.current_period_end > now)
    return False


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


async def _live_events(db: AsyncSession, studio_id: uuid.UUID) -> int:
    count = await db.scalar(
        select(func.count())
        .select_from(Gallery)
        .where(Gallery.studio_id == studio_id, Gallery.published.is_(True), Gallery.expires_at > _now())
    )
    return int(count or 0)


async def check_event_limit(db: AsyncSession, studio: Studio, gallery: Gallery) -> Plan:
    """Before publishing: the plan must be active and have room for another live event."""
    sub = await require_active(db, studio)
    plan = await db.get_one(Plan, sub.plan_id)
    if gallery.published:
        return plan
    if gallery.first_published_at is None:
        used = await entitlements.yearly_used(db, studio.id, Limit.WEDDINGS_PER_YEAR)
        allowed = await entitlements.allowance(db, studio.id, Limit.WEDDINGS_PER_YEAR)
        if allowed is not None and used >= allowed:
            # Past the plan's weddings this year: a bought wedding, else the upgrade prompt.
            if sub.extra_weddings < 1:
                await entitlements.require_room(db, studio.id, Limit.WEDDINGS_PER_YEAR, used)
            sub.extra_weddings -= 1
        gallery.first_published_at = _now()
    if plan.max_active_events is None:
        return plan
    if await _live_events(db, studio.id) >= plan.max_active_events:
        raise ConflictError(
            f"Your plan allows {plan.max_active_events} live galleries. Unpublish one or upgrade.",
            code="plan_limit",
        )
    return plan


async def gallery_expiry_limit(db: AsyncSession, studio: Studio) -> datetime:
    """The latest expiry the studio's plan allows for a gallery published now."""
    sub = await ensure(db, studio)
    plan = await db.get_one(Plan, sub.plan_id)
    return _now() + timedelta(days=plan.gallery_days)


async def enable_ai(db: AsyncSession, studio: Studio, gallery: Gallery) -> None:
    """Turns on Spotlight (face matching) for one event: from the plan's Spotlight events this
    year, then from bought AI event credits. An event counts once, however often it's switched."""
    if gallery.ai_enabled:
        return
    sub = await require_active(db, studio)
    if gallery.ai_enabled_at is None:
        used = await entitlements.yearly_used(db, studio.id, Limit.SPOTLIGHT_EVENTS_PER_YEAR)
        allowed = await entitlements.allowance(db, studio.id, Limit.SPOTLIGHT_EVENTS_PER_YEAR)
        if allowed is not None and used >= allowed:
            if sub.ai_credits < 1:
                await entitlements.require_room(db, studio.id, Limit.SPOTLIGHT_EVENTS_PER_YEAR, used)
            sub.ai_credits -= 1
        gallery.ai_enabled_at = _now()
    gallery.ai_enabled = True


async def catalogue(db: AsyncSession) -> CatalogueOut:
    """Public plans and AI packs, in display order, as the pricing page shows them."""
    plans = await db.scalars(select(Plan).where(Plan.is_public.is_(True)).order_by(Plan.sort_order))
    packs = await db.scalars(_SPOTLIGHT_PACKS)
    return CatalogueOut(
        plans=[plan_out(p) for p in plans],
        packs=[pack_out(k) for k in packs],
        trial_days=get_settings().trial_days,
    )


async def status(db: AsyncSession, ctx: StudioContext) -> SubscriptionOut:
    sub = await ensure(db, ctx.studio)
    await db.commit()
    plan = await db.get_one(Plan, sub.plan_id)
    renews = await db.get(Plan, sub.pending_plan_id) if sub.pending_plan_id else None
    scheduled = await db.get(Plan, sub.scheduled_plan_id) if sub.scheduled_plan_id else None
    plans = list(await db.scalars(select(Plan).where(Plan.is_public.is_(True)).order_by(Plan.sort_order)))
    packs = list(await db.scalars(_SPOTLIGHT_PACKS))
    settings = get_settings()
    return SubscriptionOut(
        plan=plan_out(plan),
        status=sub.status if is_active(sub) else "expired",
        trial_ends_at=sub.trial_ends_at,
        trial_days=settings.trial_days,
        current_period_end=sub.current_period_end,
        grace_ends_at=sub.grace_ends_at if sub.status == "past_due" else None,
        cancel_at_period_end=sub.cancel_at_period_end,
        can_cancel=bool(sub.razorpay_subscription_id) and not sub.cancel_at_period_end,
        renews_with=plan_out(renews) if renews else None,
        scheduled_plan=plan_out(scheduled) if scheduled else None,
        ai_credits=sub.ai_credits,
        active_events=await _live_events(db, ctx.studio_id),
        entitlements=EntitlementsOut.model_validate(
            await entitlements.summary(db, ctx.studio_id, ctx.studio.timezone)
        ),
        payments_configured=razorpay_client.configured(),
        razorpay_key_id=settings.razorpay_key_id,
        plans=[plan_out(p) for p in plans],
        packs=[pack_out(k) for k in packs],
    )


# --- choosing a plan ------------------------------------------------------------------------


@dataclass
class _Quote:
    kind: ChangeKind
    starts_at: datetime
    start_at: datetime | None  # Razorpay start_at (first plan charge), None = at checkout
    upfront: int  # including GST
    upfront_gst: int


async def _public_plan(db: AsyncSession, code: str) -> Plan:
    plan = await db.scalar(select(Plan).where(Plan.code == code, Plan.is_public.is_(True)))
    if plan is None or not _on_sale(plan.price_paise, plan.price_placeholder, plan.is_public):
        raise UnprocessableError("This plan isn't available to buy yet.", code="plan_not_on_sale")
    return plan


async def _quote(db: AsyncSession, sub: Subscription, plan: Plan) -> _Quote:
    now = _now()
    current = await db.get_one(Plan, sub.plan_id)
    paid_running = await _paid_period_running(db, sub)
    trial_end = sub.trial_ends_at if _trial_running(sub) else None
    period_end = sub.current_period_end if paid_running else None
    if not plan.price_paise:  # Free: never a checkout
        return _Quote("free", trial_end or period_end or now, None, 0, 0)
    if trial_end and trial_end - now > MIN_DEFERRED_START:
        if sub.razorpay_subscription_id and sub.pending_plan_id == plan.id:
            return _Quote("current", now, None, 0, 0)
        return _Quote("trial", now, trial_end, 0, 0)
    if period_end and sub.razorpay_subscription_id and period_end - now > MIN_DEFERRED_START:
        renewing = sub.pending_plan_id or current.id
        if plan.id == current.id == renewing and not sub.cancel_at_period_end:
            return _Quote("current", now, None, 0, 0)
        old_daily = (current.price_paise or 0) / PERIOD_DAYS.get(current.interval, 365)
        new_daily = plan.price_paise / PERIOD_DAYS.get(plan.interval, 365)
        if plan.id != current.id and new_daily > old_daily:
            days_left = (period_end - now).total_seconds() / 86400
            net = round((new_daily - old_daily) * days_left)
            return _Quote("upgrade", now, period_end, _gross(net), _gst(net) or 0)
        return _Quote("change", period_end, period_end, 0, 0)
    return _Quote("new", now, None, _gross(plan.price_paise), _gst(plan.price_paise) or 0)


async def quote(db: AsyncSession, ctx: StudioContext, plan_code: str) -> ChangeQuoteOut:
    ctx.require(Capability.STUDIO_MANAGE)
    plan = await _public_plan(db, plan_code)
    sub = await ensure(db, ctx.studio)
    await db.commit()  # keeps a newly started trial
    q = await _quote(db, sub, plan)
    current = await db.get_one(Plan, sub.plan_id)
    warnings: list[str] = []
    live = await _live_events(db, ctx.studio_id)
    if plan.max_active_events is not None and live > plan.max_active_events:
        warnings.append(
            f"You have {live} live galleries and this plan allows {plan.max_active_events}. "
            "They stay live, but you can't publish more until you're under the limit."
        )
    if plan.gallery_days < current.gallery_days:
        warnings.append(f"Galleries published on this plan stay live for {plan.gallery_days} days.")
    if q.kind == "upgrade":
        warnings.append("Your current plan's renewal is replaced by the new plan.")
    return ChangeQuoteOut(
        plan=plan_out(plan),
        kind=q.kind,
        payment_required=q.kind not in ("free", "current"),
        charge_now_paise=q.upfront,
        charge_now_gst_paise=q.upfront_gst,
        recurring_paise=_gross(plan.price_paise or 0),
        starts_at=q.starts_at,
        first_charge_at=None if not plan.price_paise else (q.start_at or q.starts_at),
        warnings=warnings,
    )


async def _razorpay_plan(db: AsyncSession, plan: Plan) -> str:
    """Razorpay plans are immutable, so one is made per price (the admin clears it on change)."""
    if plan.razorpay_plan_id:
        return plan.razorpay_plan_id
    created = await razorpay_client.create_plan(
        RAZORPAY_PERIOD.get(plan.interval, "yearly"),
        _gross(plan.price_paise or 0),
        plan.name,
        {"plan": plan.code},
    )
    plan.razorpay_plan_id = str(created["id"])
    await db.flush()
    return plan.razorpay_plan_id


async def _stop_renewal(sub: Subscription) -> None:
    """Cancels the live Razorpay subscription: at cycle end if it is charging, at once if its
    first plan charge hasn't happened yet (Razorpay refuses a cycle-end cancel then)."""
    if not sub.razorpay_subscription_id:
        return
    if sub.pending_plan_id is not None:
        await razorpay_client.cancel_subscription(sub.razorpay_subscription_id, at_cycle_end=False)
        sub.razorpay_subscription_id = sub.pending_plan_id = None
    elif not sub.cancel_at_period_end:
        await razorpay_client.cancel_subscription(sub.razorpay_subscription_id, at_cycle_end=True)


async def _free_plan(db: AsyncSession) -> Plan | None:
    return await db.scalar(
        select(Plan).where(Plan.is_public.is_(True), Plan.price_paise == 0).order_by(Plan.sort_order).limit(1)
    )


async def _choose_free(db: AsyncSession, sub: Subscription, plan: Plan) -> None:
    if _trial_running(sub) or await _paid_period_running(db, sub):
        await _stop_renewal(sub)
        sub.scheduled_plan_id = plan.id
        sub.cancel_at_period_end = sub.status != "trialing"
    else:
        await _stop_renewal(sub)
        _switch_to(sub, plan)


async def checkout_plan(db: AsyncSession, ctx: StudioContext, plan_code: str) -> CheckoutOut:
    ctx.require(Capability.STUDIO_MANAGE)
    plan = await _public_plan(db, plan_code)
    sub = await ensure(db, ctx.studio)
    q = await _quote(db, sub, plan)
    if q.kind == "current":
        raise ConflictError("You're already on this plan.", code="already_on_plan")
    if q.kind == "free":
        await _choose_free(db, sub, plan)
        audit.record(
            db,
            "subscription.plan_chosen",
            actor_user_id=ctx.user.id,
            studio_id=ctx.studio_id,
            data={"plan": plan.code, "kind": q.kind},
        )
        await db.commit()
        return CheckoutOut(name=plan.name, payment_required=False)
    key_id, _ = razorpay_client._auth()
    created = await razorpay_client.create_subscription(
        await _razorpay_plan(db, plan),
        total_count=TOTAL_CYCLES.get(plan.interval, 10),
        notes={"studio_id": str(ctx.studio_id), "plan": plan.code, "kind": q.kind},
        start_at=int(q.start_at.timestamp()) if q.start_at else None,
        upfront=(f"Upgrade to {plan.name} for the rest of this period", q.upfront)
        if q.kind == "upgrade" and q.upfront > 0
        else None,
    )
    checkout = SubscriptionCheckout(
        studio_id=ctx.studio_id,
        plan_id=plan.id,
        razorpay_subscription_id=str(created["id"]),
        kind=q.kind,
        start_at=q.start_at,
        upfront_paise=q.upfront if q.kind == "upgrade" else 0,
        upfront_gst_paise=q.upfront_gst if q.kind == "upgrade" else 0,
        status="created",
    )
    db.add(checkout)
    audit.record(
        db,
        "subscription.checkout_started",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        data={"plan": plan.code, "kind": q.kind},
    )
    await db.commit()
    return CheckoutOut(
        key_id=key_id,
        subscription_id=checkout.razorpay_subscription_id,
        amount_paise=q.upfront,
        name=plan.name,
    )


async def cancel(db: AsyncSession, ctx: StudioContext) -> SubscriptionOut:
    """Stops renewal. Access runs to the end of the trial or paid period, then Free (if
    offered) takes over."""
    ctx.require(Capability.STUDIO_MANAGE)
    sub = await ensure(db, ctx.studio)
    if not sub.razorpay_subscription_id or sub.cancel_at_period_end:
        raise ConflictError("There's no renewal to cancel.", code="nothing_to_cancel")
    trial = sub.status == "trialing"
    await _stop_renewal(sub)
    sub.cancel_at_period_end = not trial
    free = await _free_plan(db)
    sub.scheduled_plan_id = free.id if free else None
    audit.record(db, "subscription.cancelled", actor_user_id=ctx.user.id, studio_id=ctx.studio_id)
    await db.commit()
    return await status(db, ctx)


async def checkout_pack(db: AsyncSession, ctx: StudioContext, pack_code: str) -> CheckoutOut:
    ctx.require(Capability.STUDIO_MANAGE)
    pack = await db.scalar(select(AiPack).where(AiPack.code == pack_code, AiPack.is_public.is_(True)))
    if pack is None or not pack_out(pack).on_sale or not pack.price_paise:
        raise UnprocessableError("This pack isn't available to buy yet.", code="pack_not_on_sale")
    if pack.kind == "assistant":
        await entitlements.require(db, ctx.studio_id, entitlements.Feature.AI_CREDIT_ADDON)
    if (
        pack.kind == "weddings"
        and await entitlements.allowance(db, ctx.studio_id, Limit.WEDDINGS_PER_YEAR) is None
    ):
        raise ConflictError("Your plan already has unlimited weddings.", code="pack_not_needed")
    tax = _gst(pack.price_paise) or 0
    amount = pack.price_paise + tax  # computed on the server, never sent by the browser
    key_id, _ = razorpay_client._auth()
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
    return CheckoutOut(key_id=key_id, order_id=str(order["id"]), amount_paise=amount, name=pack.name)


# --- payments, renewals and webhooks --------------------------------------------------------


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
        if pack.kind == "assistant":
            sub.ai_addon_credits += pack.events
        elif pack.kind == "weddings":
            sub.extra_weddings += pack.events
        else:
            sub.ai_credits += pack.events


async def _paid(db: AsyncSession, payment_id: str) -> bool:
    return bool(
        await db.scalar(select(PlatformPayment.id).where(PlatformPayment.razorpay_payment_id == payment_id))
    )


async def _record_payment(
    db: AsyncSession, sub: Subscription, kind: str, plan: Plan, payment_id: str, gross: int, tax: int
) -> None:
    payment = PlatformPayment(
        studio_id=sub.studio_id,
        kind=kind,
        reference_id=plan.id,
        amount_paise=gross,
        gst_paise=tax,
        status="created",
    )
    db.add(payment)
    await db.flush()
    await _capture(db, payment, payment_id)


async def _charged(
    db: AsyncSession,
    sub: Subscription,
    payment_id: str | None,
    amount: int | None,
    period_end: datetime | None,
) -> None:
    """A plan charge (first or renewal). Each Razorpay payment applies once: replays and the
    verify-then-webhook pair only resync the period end."""
    if period_end is not None:
        sub.current_period_end = period_end
    if not payment_id or await _paid(db, payment_id):
        return
    plan = await db.get_one(Plan, sub.pending_plan_id or sub.plan_id)
    sub.plan_id, sub.pending_plan_id, sub.status, sub.grace_ends_at = plan.id, None, "active", None
    if period_end is None:
        base = max(sub.current_period_end or _now(), _now())
        sub.current_period_end = base + timedelta(days=PERIOD_DAYS.get(plan.interval, 365))
    sub.ai_credits += plan.ai_events_included
    gross = amount if amount is not None else _gross(plan.price_paise or 0)
    await _record_payment(db, sub, "subscription", plan, payment_id, gross, _gst_in(gross))


async def _complete_checkout(
    db: AsyncSession, checkout: SubscriptionCheckout, payment_id: str | None, amount: int | None = None
) -> None:
    """The checkout's Razorpay subscription becomes the live one. Idempotent: the row is re-read
    under a lock so verify and the webhook arriving together apply it once."""
    checkout = (
        await db.execute(
            select(SubscriptionCheckout)
            .where(SubscriptionCheckout.id == checkout.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one()
    if checkout.status == "done":
        return
    sub = await db.scalar(
        select(Subscription).where(Subscription.studio_id == checkout.studio_id).with_for_update()
    )
    if sub is None:
        return
    plan = await db.get_one(Plan, checkout.plan_id)
    old, old_already_cancelled = sub.razorpay_subscription_id, sub.cancel_at_period_end
    sub.razorpay_subscription_id = checkout.razorpay_subscription_id
    sub.cancel_at_period_end, sub.scheduled_plan_id = False, None
    if checkout.kind == "new":
        if payment_id:
            sub.pending_plan_id = plan.id
            await _charged(db, sub, payment_id, amount, None)
        else:
            sub.pending_plan_id = plan.id  # the charge webhook activates it
    elif checkout.kind == "upgrade":
        current = await db.get_one(Plan, sub.plan_id)
        sub.ai_credits += max(plan.ai_events_included - current.ai_events_included, 0)
        sub.plan_id = sub.pending_plan_id = plan.id
        if payment_id and checkout.upfront_paise and not await _paid(db, payment_id):
            await _record_payment(
                db, sub, "upgrade", plan, payment_id, checkout.upfront_paise, checkout.upfront_gst_paise
            )
    else:  # trial | change: first plan charge at start_at
        sub.pending_plan_id = plan.id
    checkout.status, checkout.completed_at = "done", _now()
    if old and old != checkout.razorpay_subscription_id and not old_already_cancelled:
        # Retried by the worker: the replaced subscription must never charge again.
        await enqueue("subscriptions.cancel_replaced", lock=f"rzp-cancel-{old}", razorpay_subscription_id=old)


async def cancel_replaced(razorpay_subscription_id: str) -> None:
    """Job: cancels a Razorpay subscription that a newer checkout replaced."""
    await razorpay_client.cancel_subscription(razorpay_subscription_id, at_cycle_end=False)


async def verify(db: AsyncSession, ctx: StudioContext, data: VerifyIn) -> SubscriptionOut:
    """Checkout success is trusted only after the HMAC signature checks out (ADR 0011). The
    subscription id signed is our own (from the checkout row), never the browser's alone."""
    if data.razorpay_subscription_id:
        checkout = await db.scalar(
            select(SubscriptionCheckout).where(
                SubscriptionCheckout.studio_id == ctx.studio_id,
                SubscriptionCheckout.razorpay_subscription_id == data.razorpay_subscription_id,
            )
        )
        if checkout is None or not razorpay_client.verify_subscription_signature(
            data.razorpay_payment_id, checkout.razorpay_subscription_id, data.razorpay_signature
        ):
            raise UnprocessableError("We couldn't confirm that payment.", code="bad_signature")
        await _complete_checkout(db, checkout, data.razorpay_payment_id)
    elif data.razorpay_order_id:
        payment = await db.scalar(
            select(PlatformPayment)
            .where(
                PlatformPayment.studio_id == ctx.studio_id,
                PlatformPayment.razorpay_order_id == data.razorpay_order_id,
            )
            .with_for_update()  # verify and the capture webhook can arrive together: credit once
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


def _ts(value: Any) -> datetime | None:
    return datetime.fromtimestamp(int(value), UTC) if value else None


def _payment_failed(db: AsyncSession, sub: Subscription) -> None:
    if sub.status == "past_due":
        return  # Razorpay sends this on every retry
    base = max(sub.current_period_end or sub.trial_ends_at or _now(), _now())
    sub.status, sub.grace_ends_at = "past_due", base + _grace()
    notifications.notify(
        db,
        sub.studio_id,
        "plan_payment_failed",
        "Your plan payment didn't go through",
        f"Razorpay will try again. Check your card or UPI AutoPay before "
        f"{sub.grace_ends_at:%d %b %Y} to keep uploading and publishing.",
        "/settings/plan",
    )


def _ended(sub: Subscription) -> None:
    """The live Razorpay subscription is over (cancelled at cycle end, or completed)."""
    sub.razorpay_subscription_id = sub.pending_plan_id = None
    sub.cancel_at_period_end = False
    if sub.status != "trialing":
        sub.status = "cancelled"


async def _subscription_event(db: AsyncSession, kind: str, payload: dict[str, Any]) -> None:
    entity = payload["subscription"]["entity"]
    rzp_id = str(entity["id"])
    pay = (payload.get("payment") or {}).get("entity") or {}
    payment_id = str(pay["id"]) if pay.get("id") else None
    amount = int(pay["amount"]) if pay.get("amount") else None
    checkout = await db.scalar(
        select(SubscriptionCheckout).where(SubscriptionCheckout.razorpay_subscription_id == rzp_id)
    )
    if checkout is not None and kind in ("subscription.authenticated", "subscription.activated"):
        # The browser may have closed before verify: the webhook completes the checkout.
        await _complete_checkout(db, checkout, payment_id if checkout.kind != "new" else None)
        return
    if checkout is not None and kind == "subscription.charged" and checkout.status != "done":
        # Only a "new" checkout's first charge is the plan payment itself.
        await _complete_checkout(db, checkout, payment_id if checkout.kind == "new" else None, amount)
    sub = await db.scalar(select(Subscription).where(Subscription.razorpay_subscription_id == rzp_id))
    if sub is None:
        return  # a replaced or abandoned subscription: nothing of ours depends on it
    if kind == "subscription.charged":
        await _charged(db, sub, payment_id, amount, _ts(entity.get("current_end")))
    elif kind in ("subscription.pending", "subscription.halted"):
        _payment_failed(db, sub)
    elif kind in ("subscription.cancelled", "subscription.completed"):
        _ended(sub)
        await _settle(db, sub)


async def handle_webhook(db: AsyncSession, body: bytes, signature: str, *, event_id: str = "") -> None:
    """Razorpay names each event in the `X-Razorpay-Event-Id` header (the body has no id); a body
    `id` is accepted as a fallback. The body is parsed only after its signature checks out."""
    if not razorpay_client.verify_webhook(body, signature):
        raise ForbiddenError("Invalid signature.", code="bad_signature")
    try:
        event = json.loads(body or b"{}")
    except ValueError as exc:
        raise UnprocessableError("Malformed event.") from exc
    if not isinstance(event, dict):
        raise UnprocessableError("Malformed event.")
    event_id = (event_id or str(event.get("id") or event.get("event_id") or ""))[:80]
    if not event_id:
        raise UnprocessableError("Missing event id.")
    # Claimed with ON CONFLICT DO NOTHING so a retry racing the first delivery is a no-op, not a 500.
    claimed = await db.scalar(
        pg_insert(PaymentEvent)
        .values(
            id=uuid.uuid4(),
            provider="razorpay",
            event_id=event_id,
            event_type=str(event.get("event"))[:60],
            payload=event,
        )
        .on_conflict_do_nothing(index_elements=["provider", "event_id"])
        .returning(PaymentEvent.id)
    )
    if claimed is None:
        return  # replay: already handled
    record = await db.get_one(PaymentEvent, claimed)
    kind = record.event_type
    entity = event.get("payload", {})
    try:
        if kind.startswith("subscription."):
            await _subscription_event(db, kind, entity)
        elif kind == "payment.captured":
            pay = entity["payment"]["entity"]
            payment = await db.scalar(
                select(PlatformPayment)
                .where(PlatformPayment.razorpay_order_id == pay.get("order_id"))
                .with_for_update()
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
    except (KeyError, TypeError, ValueError) as exc:
        record.error = f"malformed payload: {exc}"[:300]
    await db.commit()


# --- payments and invoices ------------------------------------------------------------------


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


INVOICE_ITEM = {
    "subscription": "Studio Slate plan subscription",
    "upgrade": "Plan upgrade for the rest of the billing period",
    "ai_pack": "AI event pack",
}


async def invoice_pdf(db: AsyncSession, ctx: StudioContext, payment_id: uuid.UUID) -> tuple[str, bytes]:
    """The platform's GST tax invoice for a subscription, upgrade or pack payment."""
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
    item = INVOICE_ITEM.get(payment.kind, "Studio Slate subscription")
    if payment.kind in ("subscription", "upgrade") and payment.reference_id:
        plan = await db.get(Plan, payment.reference_id)
        if plan is not None:
            item = f"{item}: {plan.name}"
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
    return f"{payment.invoice_number.replace('/', '-')}.pdf", await asyncio.to_thread(pdf.invoice_pdf, data)
