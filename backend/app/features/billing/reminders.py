"""Payment reminders that follow the booking's payment plan (beat-Wedza B1, owner decision O5).

The studio sets one rule (e.g. 3 days before the due date, on the day, 3 days after, then weekly
twice). The hourly maintenance run makes a reminder row for each unpaid, dated instalment whose
step has come; each is a ready WhatsApp draft the studio sends from its own phone in one tap
(free). When the studio turns automatic sending on, the run also sends it as a WhatsApp template
message, counted against a per-studio monthly cap that comes from configuration (per plan). A
reminder stops the moment its instalment is paid. Every step is idempotent: one row per
(instalment, step), and the hourly job runs under a queueing lock.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import structlog
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.region import format_money
from app.features.audit import service as audit
from app.features.billing import schemas
from app.features.billing import service as billing
from app.features.billing.models import (
    BusinessProfile,
    PaymentPlanItem,
    PaymentReminder,
    ShareDocument,
    ShareLink,
)
from app.features.bookings.models import Order, OrderStatus
from app.features.clients.models import Client
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.features.subscriptions import entitlements
from app.features.subscriptions.entitlements import Feature, Limit

log = structlog.get_logger(__name__)

TRACKED = (OrderStatus.CONFIRMED, OrderStatus.COMPLETED)
# A step whose day passed more than this long ago is not made late (e.g. a plan saved after the
# fact): the family gets the step that fits today, not a burst of old ones.
STALE_AFTER_DAYS = 6
# Automatic sends go out only in the day, and only for reminders made in the last two days.
SEND_HOURS = (10, 19)
AUTO_WITHIN_DAYS = 2
HISTORY = 10


# --- the rule ----------------------------------------------------------------------------------


def rule_of(studio: Studio) -> schemas.ReminderRule:
    try:
        return schemas.ReminderRule.model_validate(studio.payment_reminder_rule or {})
    except ValueError:  # a rule saved by an older version that no longer validates: ours instead
        return schemas.ReminderRule()


def steps(rule: schemas.ReminderRule) -> list[int]:
    """Days from the due date for each step, in order."""
    out = sorted(set(rule.offsets))
    last = out[-1]
    out += [last + 7 * (n + 1) for n in range(rule.weekly_after)]
    return out


def step_words(days: int) -> str:
    if days == 0:
        return "On the due date"
    unit = "day" if abs(days) == 1 else "days"
    return f"{abs(days)} {unit} {'before' if days < 0 else 'after'}"


async def auto_cap(db: AsyncSession, studio_id: uuid.UUID) -> int:
    """Automatic WhatsApp messages a studio may send per month: 0 unless its plan includes automatic
    reminders, then the plan's monthly allowance (shared with selection reminders), under the
    platform-wide ceiling."""
    ceiling = get_settings().auto_reminder_monthly_cap
    if not await entitlements.has(db, studio_id, Feature.AUTO_PAYMENT_REMINDERS):
        return 0
    allowed = await entitlements.allowance(db, studio_id, Limit.WHATSAPP_AUTO_PER_MONTH)
    return ceiling if allowed is None else min(allowed, ceiling)


def _month_start(studio: Studio, now: datetime) -> datetime:
    local = now.astimezone(_zone(studio))
    return local.replace(day=1, hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)


def _zone(studio: Studio) -> ZoneInfo:
    try:
        return ZoneInfo(studio.timezone)
    except Exception:
        return ZoneInfo("UTC")


async def auto_used(db: AsyncSession, studio: Studio, now: datetime | None = None) -> int:
    """Automatic WhatsApp messages sent this calendar month (payment and selection reminders)."""
    return await entitlements.monthly_used(db, studio.id, studio.timezone, Limit.WHATSAPP_AUTO_PER_MONTH, now)


async def get_rule(db: AsyncSession, ctx: StudioContext) -> schemas.ReminderRuleOut:
    billing.require_read(ctx)
    rule = rule_of(ctx.studio)
    return schemas.ReminderRuleOut(
        **rule.model_dump(),
        auto_cap=await auto_cap(db, ctx.studio_id),
        auto_used=await auto_used(db, ctx.studio),
        whatsapp_ready=get_settings().whatsapp_enabled,
    )


async def save_rule(
    db: AsyncSession, ctx: StudioContext, data: schemas.ReminderRule
) -> schemas.ReminderRuleOut:
    billing.require_manage(ctx)
    if data.auto_send:
        await entitlements.require(db, ctx.studio_id, Feature.AUTO_PAYMENT_REMINDERS)
        if not rule_of(ctx.studio).auto_send:
            # Turning them on with this month's automatic payment reminders already used (Basic).
            limit = Limit.AUTO_PAYMENT_REMINDERS_PER_MONTH
            used = await entitlements.monthly_used(db, ctx.studio_id, ctx.studio.timezone, limit)
            await entitlements.require_room(db, ctx.studio_id, limit, used)
    if data.auto_send and await auto_cap(db, ctx.studio_id) <= 0:
        raise ForbiddenError(
            "Automatic reminders aren't part of your plan. Reminder drafts you send yourself are free.",
            code="auto_reminders_unavailable",
        )
    ctx.studio.payment_reminder_rule = data.model_dump()
    audit.record(
        db,
        "billing.reminder_rule_saved",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
        data=data.model_dump(),
    )
    await db.commit()
    return await get_rule(db, ctx)


# --- the family's link and the draft's figures ---------------------------------------------------


async def tracking_token(
    db: AsyncSession, studio_id: uuid.UUID, order_id: uuid.UUID, *, create: bool
) -> str | None:
    """The booking's live family link; made (with no user as its author) when `create` is set."""
    from app.features.billing.documents import SHARE_TTL, _now

    token = await db.scalar(
        select(ShareLink.token)
        .where(
            ShareLink.studio_id == studio_id,
            ShareLink.document_type == ShareDocument.ORDER,
            ShareLink.document_id == order_id,
            ShareLink.revoked_at.is_(None),
            ShareLink.expires_at > _now(),
        )
        .order_by(ShareLink.created_at.desc())
        .limit(1)
    )
    if token is not None or not create:
        return token
    import secrets

    link = ShareLink(
        studio_id=studio_id,
        document_type=ShareDocument.ORDER,
        document_id=order_id,
        token=secrets.token_urlsafe(16),
        created_by=None,
        expires_at=_now() + SHARE_TTL,
    )
    db.add(link)
    await db.flush()
    return link.token


def tracking_url(token: str | None) -> str | None:
    return f"{get_settings().frontend_url}/q/{token}" if token else None


async def _profile(db: AsyncSession, studio_id: uuid.UUID) -> BusinessProfile | None:
    return await db.scalar(
        select(BusinessProfile)
        .where(BusinessProfile.studio_id == studio_id)
        .order_by(BusinessProfile.is_default.desc(), BusinessProfile.created_at)
        .limit(1)
    )


def upi_for(profile: BusinessProfile | None, studio: Studio, amount_paise: int, note: str) -> str | None:
    """The exact-amount UPI link (India) for an instalment, reusing the invoice's UPI code."""
    from app.features.billing.upi import pay_uri

    if profile is None or not profile.upi_id or studio.country != "IN" or amount_paise <= 0:
        return None
    return pay_uri(profile.upi_id, profile.name, amount_paise, note)


async def _outs(
    db: AsyncSession, studio: Studio, rows: list[PaymentReminder]
) -> list[schemas.PaymentReminderOut]:
    """Reminder rows with the instalment's current due amount, link and UPI. Ready reminders whose
    instalment is paid by now are left out (the next hourly run marks them stopped)."""
    from app.features.billing.documents import _studio_today
    from app.features.billing.plan import plan_status

    if not rows:
        return []
    order_ids = list({r.order_id for r in rows})
    orders = {o.id: o for o in await db.scalars(select(Order).where(Order.id.in_(order_ids)))}
    clients = {
        c.id: c
        for c in await db.scalars(select(Client).where(Client.id.in_({o.client_id for o in orders.values()})))
    }
    items_by_order: dict[uuid.UUID, list[PaymentPlanItem]] = {}
    for item in await db.scalars(select(PaymentPlanItem).where(PaymentPlanItem.order_id.in_(order_ids))):
        items_by_order.setdefault(item.order_id, []).append(item)
    received = await billing.paid_for_orders(db, order_ids)
    today = _studio_today(studio)
    status = {
        p.id: p
        for oid, items in items_by_order.items()
        for p in plan_status(items, received.get(oid, 0), today)
    }
    profile = await _profile(db, studio.id)
    rule = rule_of(studio)
    offsets = steps(rule)
    tokens: dict[uuid.UUID, str | None] = {}
    out: list[schemas.PaymentReminderOut] = []
    for r in rows:
        line = status.get(r.plan_item_id)
        order = orders.get(r.order_id)
        if line is None or order is None:
            continue
        due = line.amount_paise - line.paid_paise
        if r.status == "ready" and due <= 0:
            continue
        if order.id not in tokens:
            tokens[order.id] = await tracking_token(db, studio.id, order.id, create=False)
        client = clients.get(order.client_id)
        shown = due if r.status == "ready" else r.amount_paise
        out.append(
            schemas.PaymentReminderOut(
                id=r.id,
                order_id=order.id,
                order_title=order.title,
                client_name=client.full_name if client else "",
                phone=(client.phone if client else None) or order.couple_phone,
                plan_item_id=line.id,
                plan_label=line.label,
                due_on=line.due_on,
                remind_on=r.remind_on,
                when=step_words(offsets[r.step]) if r.step < len(offsets) else "Reminder",
                amount_paise=shown,
                status=r.status,
                sent_at=r.sent_at,
                tracking_url=tracking_url(tokens[order.id]),
                upi_link=upi_for(profile, studio, due, f"{order.number} {line.label}")
                if r.status == "ready"
                else None,
            )
        )
    return out


async def for_order(
    db: AsyncSession, studio: Studio, order_id: uuid.UUID
) -> list[schemas.PaymentReminderOut]:
    """A booking's ready reminders, then its latest sent ones."""
    ready = list(
        await db.scalars(
            select(PaymentReminder)
            .where(
                PaymentReminder.studio_id == studio.id,
                PaymentReminder.order_id == order_id,
                PaymentReminder.status == "ready",
            )
            .order_by(PaymentReminder.remind_on)
        )
    )
    sent = list(
        await db.scalars(
            select(PaymentReminder)
            .where(
                PaymentReminder.studio_id == studio.id,
                PaymentReminder.order_id == order_id,
                PaymentReminder.status.in_(("sent", "auto_sent")),
            )
            .order_by(PaymentReminder.sent_at.desc())
            .limit(HISTORY)
        )
    )
    return await _outs(db, studio, ready + sent)


async def list_ready(db: AsyncSession, ctx: StudioContext) -> list[schemas.PaymentReminderOut]:
    """Every reminder the studio can send now, oldest first."""
    billing.require_read(ctx)
    rows = list(
        await db.scalars(
            select(PaymentReminder)
            .where(PaymentReminder.studio_id == ctx.studio_id, PaymentReminder.status == "ready")
            .order_by(PaymentReminder.remind_on)
            .limit(200)
        )
    )
    return await _outs(db, ctx.studio, rows)


async def mark(db: AsyncSession, ctx: StudioContext, reminder_id: uuid.UUID, action: str) -> None:
    """The studio sent the draft from its own WhatsApp ("sent"), or chose not to ("dismissed")."""
    billing.require_manage(ctx)
    reminder = await db.scalar(
        select(PaymentReminder)
        .where(PaymentReminder.id == reminder_id, PaymentReminder.studio_id == ctx.studio_id)
        .with_for_update()
    )
    if reminder is None:
        raise NotFoundError("Reminder not found.")
    target = "sent" if action == "sent" else "dismissed"
    if reminder.status == target:
        return
    if reminder.status != "ready":
        raise ConflictError("This reminder has already been handled.", code="reminder_handled")
    reminder.status = target
    if target == "sent":
        reminder.sent_at = datetime.now(UTC)
        reminder.sent_by = ctx.user.id
    audit.record(
        db,
        f"booking.payment_reminder_{target}",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=reminder.order_id,
        data={"reminder_id": str(reminder.id)},
    )
    await db.commit()


# --- the hourly run ------------------------------------------------------------------------------


async def schedule(db: AsyncSession, now: datetime | None = None) -> dict[str, int]:
    """Makes the reminders that are due, stops the ones that are paid, and sends the automatic
    ones the studio turned on (within its monthly cap). Safe to run any number of times."""
    from app.features.billing.plan import plan_status
    from app.features.notifications.service import alert_once, notify, send

    now = now or datetime.now(UTC)
    counts = {"made": 0, "stopped": 0, "auto_sent": 0}

    # Bookings that are no longer live don't get reminded.
    gone = await db.execute(
        update(PaymentReminder)
        .where(
            PaymentReminder.status == "ready",
            PaymentReminder.order_id.in_(select(Order.id).where(Order.status.not_in(TRACKED))),
        )
        .values(status="stopped")
    )
    counts["stopped"] += gone.rowcount or 0  # type: ignore[attr-defined]

    rows = (
        await db.execute(
            select(PaymentPlanItem, Order, Studio)
            .join(Order, Order.id == PaymentPlanItem.order_id)
            .join(Studio, Studio.id == PaymentPlanItem.studio_id)
            .where(Order.status.in_(TRACKED), Order.studio_id == PaymentPlanItem.studio_id)
        )
    ).all()
    by_order: dict[uuid.UUID, tuple[Order, Studio, list[PaymentPlanItem]]] = {}
    for item, order, studio in rows:
        by_order.setdefault(order.id, (order, studio, []))[2].append(item)
    received = await billing.paid_for_orders(db, list(by_order))
    existing = (
        {
            (pid, step): status
            for pid, step, status in (
                await db.execute(
                    select(PaymentReminder.plan_item_id, PaymentReminder.step, PaymentReminder.status).where(
                        PaymentReminder.order_id.in_(list(by_order))
                    )
                )
            ).all()
        }
        if by_order
        else {}
    )

    auto_studios: dict[uuid.UUID, Studio] = {}
    for order, studio, items in by_order.values():
        rule = rule_of(studio)
        today = now.astimezone(_zone(studio)).date()
        offsets = steps(rule)
        made = 0
        for p in plan_status(items, received.get(order.id, 0), today):
            remaining = p.amount_paise - p.paid_paise
            if remaining <= 0 or not rule.enabled:
                stopped = await db.execute(
                    update(PaymentReminder)
                    .where(PaymentReminder.plan_item_id == p.id, PaymentReminder.status == "ready")
                    .values(status="stopped")
                )
                counts["stopped"] += stopped.rowcount or 0  # type: ignore[attr-defined]
                continue
            if p.due_on is None:
                continue
            step = _current_step(p.due_on, offsets, today)
            if step is None or (p.id, step) in existing:
                continue
            # A newer step replaces any older draft for the same instalment.
            await db.execute(
                update(PaymentReminder)
                .where(PaymentReminder.plan_item_id == p.id, PaymentReminder.status == "ready")
                .values(status="stopped")
            )
            db.add(
                PaymentReminder(
                    studio_id=studio.id,
                    order_id=order.id,
                    plan_item_id=p.id,
                    step=step,
                    remind_on=p.due_on + timedelta(days=offsets[step]),
                    amount_paise=remaining,
                    status="ready",
                )
            )
            existing[(p.id, step)] = "ready"
            made += 1
        if made:
            counts["made"] += made
            await tracking_token(db, studio.id, order.id, create=True)
            notify(
                db,
                studio.id,
                "payment_reminder_ready",
                f"Payment reminder ready for {order.title}"[:160],
                "Send it from your WhatsApp in one tap from the booking's Money tab.",
                f"/bookings/{order.id}?tab=money",
            )
        if rule.enabled and rule.auto_send:
            auto_studios[studio.id] = studio
    await db.flush()

    for studio in auto_studios.values():
        local = now.astimezone(_zone(studio))
        if not SEND_HOURS[0] <= local.hour < SEND_HOURS[1] or not get_settings().whatsapp_enabled:
            continue
        if not await entitlements.has(db, studio.id, Feature.AUTO_PAYMENT_REMINDERS):
            continue  # not in the plan (any more): ready drafts wait for the studio to send
        cap = await auto_cap(db, studio.id)
        used = await auto_used(db, studio, now)
        # Plans like Basic also cap payment reminders on their own (within the WhatsApp allowance).
        pay_limit = Limit.AUTO_PAYMENT_REMINDERS_PER_MONTH
        pay_cap = await entitlements.allowance(db, studio.id, pay_limit)
        pay_used = await entitlements.monthly_used(db, studio.id, studio.timezone, pay_limit, now)
        pending = list(
            await db.scalars(
                select(PaymentReminder)
                .where(
                    PaymentReminder.studio_id == studio.id,
                    PaymentReminder.status == "ready",
                    PaymentReminder.remind_on >= local.date() - timedelta(days=AUTO_WITHIN_DAYS),
                )
                .order_by(PaymentReminder.remind_on)
                .with_for_update(skip_locked=True)
            )
        )
        outs = {o.id: o for o in await _outs(db, studio, pending)}
        for reminder in pending:
            out = outs.get(reminder.id)
            if out is None or not out.phone:
                continue  # paid meanwhile (stopped next run), or no number to send to
            if used >= cap or (pay_cap is not None and pay_used >= pay_cap):
                await alert_once(
                    db,
                    studio.id,
                    "auto_reminders_cap",
                    "Automatic payment reminders paused for this month",
                    "You've used this month's automatic WhatsApp reminders. Ready reminders still wait on "
                    "each booking's Money tab for you to send from your own WhatsApp.",
                    "/settings/billing",
                )
                break
            first = (out.client_name or "").split(" ")[0] or "there"
            due_words = "today" if out.due_on == local.date() else f"on {out.due_on:%d %b %Y}"
            queued = await send(
                "whatsapp",
                out.phone,
                "payment_reminder",
                [
                    first,
                    studio.name,
                    format_money(out.amount_paise, studio.country),
                    f"{out.plan_label} ({out.order_title})",
                    due_words,
                    out.tracking_url or get_settings().frontend_url,
                ],
                studio_id=studio.id,
            )
            if not queued:
                break
            reminder.status = "auto_sent"
            reminder.sent_at = now
            await entitlements.count(db, studio.id, studio.timezone, Limit.WHATSAPP_AUTO_PER_MONTH, now=now)
            await entitlements.count(db, studio.id, studio.timezone, pay_limit, now=now)
            used += 1
            pay_used += 1
            counts["auto_sent"] += 1
    await db.commit()
    return counts


def _current_step(due_on: date, offsets: list[int], today: date) -> int | None:
    """The latest step whose day has come, unless it is stale."""
    current = None
    for n, days in enumerate(offsets):
        if due_on + timedelta(days=days) <= today:
            current = n
    if current is None:
        return None
    if due_on + timedelta(days=offsets[current]) < today - timedelta(days=STALE_AFTER_DAYS):
        return None
    return current


async def run(now: datetime | None = None) -> dict[str, int]:
    """Entry point for the hourly maintenance job."""
    from app.database.session import session_factory

    async with session_factory()() as db:
        return await schedule(db, now)
