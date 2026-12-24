"""Platform super-admin rules and queries (PRD P). Callers must already have checked `is_superadmin`."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError, UnprocessableError
from app.features.admin import schemas
from app.features.audit.models import AuditLog
from app.features.auth.models import OtpCode, User
from app.features.bookings.models import CLOSED_STATUSES, EventFunction, Order
from app.features.faces.models import Face, Guest
from app.features.gallery.models import Gallery
from app.features.media.models import DriveConnection, DriveStatus, Photo
from app.features.notifications.models import MessageLog
from app.features.studios.models import Membership, MembershipStatus, Studio
from app.features.subscriptions.models import AiPack, PaymentEvent, Plan, PlatformPayment, Subscription
from app.features.subscriptions.service import ensure
from app.integrations import razorpay_client

# Unit costs for the cost dashboard (₹, paise). Tune from real bills; they are estimates.
COST_R2_PAISE_PER_GB_MONTH = 125
COST_WEB_COPY_MB = 0.45
# Meta's India rate for utility and authentication templates (about ₹0.115); we send no marketing ones.
COST_WHATSAPP_PAISE = 12
COST_FACE_CPU_PAISE_PER_1000 = 300


def _now() -> datetime:
    return datetime.now(UTC)


async def _count(db: AsyncSession, model: Any, *where: Any) -> int:
    return int(await db.scalar(select(func.count()).select_from(model).where(*where)) or 0)


async def overview(db: AsyncSession) -> schemas.Overview:
    now = _now()
    since = now - timedelta(days=30)
    revenue = await db.scalar(
        select(
            func.coalesce(func.sum(PlatformPayment.amount_paise - PlatformPayment.refunded_paise), 0)
        ).where(
            PlatformPayment.status.in_(["captured", "refunded"]),
            PlatformPayment.captured_at >= since,
        )
    )
    active = await db.scalar(
        select(func.count(func.distinct(AuditLog.studio_id))).where(
            AuditLog.studio_id.is_not(None), AuditLog.created_at >= since
        )
    )
    return schemas.Overview(
        studios=await _count(db, Studio),
        paying=await _count(db, Subscription, Subscription.status == "active"),
        trialing=await _count(db, Subscription, Subscription.status == "trialing"),
        suspended=await _count(db, Studio, Studio.suspended_at.is_not(None)),
        new_30d=await _count(db, Studio, Studio.created_at >= since),
        active_30d=int(active or 0),
        revenue_30d_paise=int(revenue or 0),
        attention=schemas.Attention(
            trials_ending=await _count(db, Subscription, *_trial_ending(now)),
            past_due=await _count(db, Subscription, Subscription.status == "past_due"),
            drive_issue=int(
                await db.scalar(
                    select(func.count(func.distinct(DriveConnection.studio_id))).where(
                        DriveConnection.status == DriveStatus.ERROR
                    )
                )
                or 0
            ),
            webhooks_failed_7d=await _count(
                db,
                PaymentEvent,
                PaymentEvent.error.is_not(None),
                PaymentEvent.created_at >= now - timedelta(days=7),
            ),
        ),
    )


def _trial_ending(now: datetime) -> tuple[Any, ...]:
    return (
        Subscription.status == "trialing",
        Subscription.trial_ends_at >= now,
        Subscription.trial_ends_at < now + timedelta(days=7),
    )


async def _rows(db: AsyncSession, studios: list[Studio]) -> list[schemas.StudioRow]:
    """Rows for many studios with a fixed number of queries (no per-studio round trips)."""
    if not studios:
        return []
    ids = [s.id for s in studios]
    subs = {}
    for studio in studios:
        subs[studio.id] = await ensure(db, studio)  # creates a missing trial subscription
    plans = {p.id: p.name for p in await db.scalars(select(Plan))}
    owners = {
        sid: (name, email)
        for sid, name, email in await db.execute(
            select(Membership.studio_id, User.full_name, User.email)
            .join(User, User.id == Membership.user_id)
            .where(Membership.studio_id.in_(ids), Membership.role == "owner")
        )
    }
    photos = dict(
        (
            await db.execute(
                select(Photo.studio_id, func.count())
                .where(Photo.studio_id.in_(ids))
                .group_by(Photo.studio_id)
            )
        )
        .tuples()
        .all()
    )
    last_active = dict(
        (
            await db.execute(
                select(AuditLog.studio_id, func.max(AuditLog.created_at))
                .where(AuditLog.studio_id.in_(ids))
                .group_by(AuditLog.studio_id)
            )
        )
        .tuples()
        .all()
    )
    drive_issue = set(
        await db.scalars(
            select(DriveConnection.studio_id).where(
                DriveConnection.studio_id.in_(ids), DriveConnection.status == DriveStatus.ERROR
            )
        )
    )
    out = []
    for studio in studios:
        sub = subs[studio.id]
        owner_name, owner_email = owners.get(studio.id, (None, None))
        out.append(
            schemas.StudioRow(
                id=studio.id,
                name=studio.name,
                city=studio.city,
                owner_name=owner_name,
                owner_email=owner_email,
                plan=plans.get(sub.plan_id, ""),
                status=sub.status,
                trial_ends_at=sub.trial_ends_at,
                current_period_end=sub.current_period_end,
                ai_credits=sub.ai_credits,
                ai_addon_credits=sub.ai_addon_credits,
                extra_weddings=sub.extra_weddings,
                addons=list(sub.addons or []),
                photos=int(photos.get(studio.id, 0)),
                suspended=studio.suspended_at is not None,
                drive_issue=studio.id in drive_issue,
                last_active_at=last_active.get(studio.id),
                created_at=studio.created_at,
            )
        )
    return out


async def _studio_row(db: AsyncSession, studio: Studio) -> schemas.StudioRow:
    return (await _rows(db, [studio]))[0]


async def list_studios(
    db: AsyncSession, q: str | None, show: schemas.StudioFilter | None = None
) -> list[schemas.StudioRow]:
    query = (
        select(Studio)
        .outerjoin(Subscription, Subscription.studio_id == Studio.id)
        .order_by(Studio.created_at.desc())
        .limit(200)
    )
    if q:
        term = f"%{q.replace('%', '').replace('_', '')}%"
        owner_match = (
            select(Membership.studio_id)
            .join(User, User.id == Membership.user_id)
            .where(Membership.role == "owner", User.email.ilike(term))
        )
        query = query.where(Studio.name.ilike(term) | Studio.city.ilike(term) | Studio.id.in_(owner_match))
    now = _now()
    if show == "trial":
        query = query.where(Subscription.status == "trialing")
    elif show == "trial_ending":
        query = query.where(*_trial_ending(now))
    elif show == "paying":
        query = query.where(Subscription.status == "active")
    elif show == "past_due":
        query = query.where(Subscription.status == "past_due")
    elif show == "suspended":
        query = query.where(Studio.suspended_at.is_not(None))
    elif show == "drive_issue":
        query = query.where(
            Studio.id.in_(
                select(DriveConnection.studio_id).where(DriveConnection.status == DriveStatus.ERROR)
            )
        )
    rows = await _rows(db, list(await db.scalars(query)))
    await db.commit()  # `ensure` may have created a missing trial subscription
    return rows


async def studio_detail(db: AsyncSession, studio_id: uuid.UUID) -> schemas.StudioDetail:
    studio = await db.get(Studio, studio_id)
    if studio is None:
        raise NotFoundError("Studio not found.")
    row = await _studio_row(db, studio)
    await db.commit()
    now = _now()
    owner_phone = await db.scalar(
        select(User.phone)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.studio_id == studio.id, Membership.role == "owner")
        .limit(1)
    )
    drives = await db.scalars(
        select(DriveConnection)
        .where(DriveConnection.studio_id == studio.id)
        .order_by(DriveConnection.is_default.desc())
    )
    return schemas.StudioDetail(
        studio=row,
        owner_phone=owner_phone,
        studio_phone=studio.phone,
        studio_email=studio.email,
        usage=schemas.StudioUsage(
            team=await _count(
                db,
                Membership,
                Membership.studio_id == studio.id,
                Membership.status == MembershipStatus.ACTIVE,
            ),
            bookings=await _count(
                db, Order, Order.studio_id == studio.id, Order.status.not_in(CLOSED_STATUSES)
            ),
            upcoming_functions=await _count(
                db,
                EventFunction,
                EventFunction.studio_id == studio.id,
                EventFunction.event_date >= now.date(),
            ),
            live_galleries=await _count(
                db,
                Gallery,
                Gallery.studio_id == studio.id,
                Gallery.published.is_(True),
                Gallery.expires_at > now,
            ),
            guests=int(
                await db.scalar(
                    select(func.count())
                    .select_from(Guest)
                    .join(Gallery, Gallery.id == Guest.gallery_id)
                    .where(Gallery.studio_id == studio.id)
                )
                or 0
            ),
            storage_gb_estimate=round(row.photos * COST_WEB_COPY_MB / 1024, 2),
        ),
        drives=[
            schemas.DriveAccount(email=d.google_email, status=d.status, is_default=d.is_default)
            for d in drives
        ],
        recent=(await audit_log(db, studio.id, None))[:10],
    )


async def update_studio(
    db: AsyncSession, admin: User, studio_id: uuid.UUID, body: schemas.StudioPatch
) -> schemas.StudioRow:
    studio = await db.get(Studio, studio_id)
    if studio is None:
        raise NotFoundError("Studio not found.")
    sub = await ensure(db, studio)
    if body.suspended is not None:
        studio.suspended_at = _now() if body.suspended else None
    if body.plan_code:
        plan = await db.scalar(select(Plan).where(Plan.code == body.plan_code))
        if plan is None:
            raise UnprocessableError("Plan not found.")
        sub.plan_id = plan.id
    if body.extend_days:
        if sub.status == "active" and sub.current_period_end:
            sub.current_period_end += timedelta(days=body.extend_days)
        else:
            sub.status = "trialing"
            sub.trial_ends_at = max(sub.trial_ends_at or _now(), _now()) + timedelta(days=body.extend_days)
    if body.add_ai_credits:
        sub.ai_credits += body.add_ai_credits
    if body.add_assistant_credits:
        sub.ai_addon_credits += body.add_assistant_credits
    if body.add_weddings:
        sub.extra_weddings += body.add_weddings
    if body.addons is not None:
        sub.addons = sorted({a.value for a in body.addons})
    db.add(
        AuditLog(
            action="admin.studio_updated",
            actor_user_id=admin.id,
            studio_id=studio.id,
            data=body.model_dump(exclude_none=True),
        )
    )
    await db.commit()
    return await _studio_row(db, studio)


async def list_plans(db: AsyncSession) -> list[schemas.PlanIn]:
    return [
        schemas.PlanIn.model_validate(p, from_attributes=True)
        for p in await db.scalars(select(Plan).order_by(Plan.sort_order))
    ]


async def save_plan(db: AsyncSession, admin: User, body: schemas.PlanIn) -> schemas.PlanIn:
    plan = await db.scalar(select(Plan).where(Plan.code == body.code))
    if plan is None:
        plan = Plan(code=body.code)
        db.add(plan)
    values = body.model_dump()
    if (plan.price_paise, plan.interval) != (body.price_paise, body.interval) and (
        body.razorpay_plan_id == plan.razorpay_plan_id
    ):
        # Razorpay plans are immutable: a new price gets a new Razorpay plan at next checkout.
        values["razorpay_plan_id"] = None
    for field, value in values.items():
        setattr(plan, field, value)
    plan.price_placeholder = False  # saving in the admin confirms the price
    db.add(AuditLog(action="admin.plan_saved", actor_user_id=admin.id, data={"code": body.code}))
    await db.commit()
    return body


async def list_packs(db: AsyncSession) -> list[schemas.PackIn]:
    return [
        schemas.PackIn.model_validate(p, from_attributes=True)
        for p in await db.scalars(select(AiPack).order_by(AiPack.events))
    ]


async def save_pack(db: AsyncSession, admin: User, body: schemas.PackIn) -> schemas.PackIn:
    pack = await db.scalar(select(AiPack).where(AiPack.code == body.code))
    if pack is None:
        pack = AiPack(code=body.code)
        db.add(pack)
    for field, value in body.model_dump().items():
        setattr(pack, field, value)
    pack.price_placeholder = False  # saving in the admin confirms the price
    db.add(AuditLog(action="admin.pack_saved", actor_user_id=admin.id, data={"code": body.code}))
    await db.commit()
    return body


def _payment_row(p: PlatformPayment, studio_name: str) -> schemas.PaymentRow:
    return schemas.PaymentRow(
        id=p.id,
        studio_name=studio_name,
        kind=p.kind,
        amount_paise=p.amount_paise,
        refunded_paise=p.refunded_paise,
        status=p.status,
        invoice_number=p.invoice_number,
        razorpay_payment_id=p.razorpay_payment_id,
        created_at=p.created_at,
    )


async def list_payments(db: AsyncSession) -> list[schemas.PaymentRow]:
    rows = await db.execute(
        select(PlatformPayment, Studio.name)
        .join(Studio, Studio.id == PlatformPayment.studio_id)
        .where(PlatformPayment.status != "created")
        .order_by(PlatformPayment.created_at.desc())
        .limit(300)
    )
    return [_payment_row(p, name) for p, name in rows]


async def refund(
    db: AsyncSession, admin: User, payment_id: uuid.UUID, body: schemas.RefundIn
) -> schemas.PaymentRow:
    payment = await db.get(PlatformPayment, payment_id)
    if payment is None or payment.status != "captured" or not payment.razorpay_payment_id:
        raise UnprocessableError("Only captured payments can be refunded.", code="not_refundable")
    if payment.refunded_paise + body.amount_paise > payment.amount_paise:
        raise UnprocessableError("That's more than what's left to refund.", code="refund_too_large")
    await razorpay_client.refund(payment.razorpay_payment_id, body.amount_paise)
    payment.refunded_paise += body.amount_paise
    if payment.refunded_paise >= payment.amount_paise:
        payment.status = "refunded"
    db.add(
        AuditLog(
            action="admin.refund",
            actor_user_id=admin.id,
            studio_id=payment.studio_id,
            data={"payment": str(payment.id), "amount_paise": body.amount_paise},
        )
    )
    await db.commit()
    studio_name = await db.scalar(select(Studio.name).where(Studio.id == payment.studio_id))
    return _payment_row(payment, studio_name or "")


async def usage(db: AsyncSession) -> schemas.Usage:

    photos_total = await _count(db, Photo, Photo.display_key.is_not(None))
    storage_gb = round(photos_total * COST_WEB_COPY_MB / 1024, 2)
    month_ago = _now() - timedelta(days=30)
    whatsapp_30 = await _count(
        db, MessageLog, MessageLog.channel == "whatsapp", MessageLog.created_at >= month_ago
    )
    # Guest sign-in codes are sent inline (not logged, the code is secret); count them from OTP rows.
    whatsapp_30 += await _count(
        db, OtpCode, OtpCode.phone.startswith("guest:"), OtpCode.created_at >= month_ago
    )
    faces_30 = await _count(db, Face, Face.created_at >= month_ago)
    breakdown = {
        "r2_storage": int(storage_gb * COST_R2_PAISE_PER_GB_MONTH),
        "whatsapp": whatsapp_30 * COST_WHATSAPP_PAISE,
        "face_cpu": faces_30 * COST_FACE_CPU_PAISE_PER_1000 // 1000,
    }
    return schemas.Usage(
        photos_total=photos_total,
        storage_gb_estimate=storage_gb,
        monthly_cost_estimate_paise=sum(breakdown.values()),
        cost_breakdown_paise=breakdown,
    )


async def audit_log(
    db: AsyncSession, studio_id: uuid.UUID | None, action: str | None, sign_ins: bool = False
) -> list[schemas.AuditRow]:
    """Newest first, with the studio and the person who acted. Sign-ins and sign-outs are routine,
    so they are left out unless asked for (or searched for by action)."""
    query = (
        select(AuditLog, Studio.name, User.email)
        .outerjoin(Studio, Studio.id == AuditLog.studio_id)
        .outerjoin(User, User.id == AuditLog.actor_user_id)
        .order_by(AuditLog.created_at.desc())
        .limit(300)
    )
    if studio_id:
        query = query.where(AuditLog.studio_id == studio_id)
    if action:
        query = query.where(AuditLog.action.startswith(action))
    elif not sign_ins:
        query = query.where(AuditLog.action.not_in(("auth.login", "auth.logout")))
    return [
        schemas.AuditRow(
            when=a.created_at,
            action=a.action,
            studio_id=a.studio_id,
            studio_name=studio_name,
            actor_user_id=a.actor_user_id,
            actor_email=email,
            entity_type=a.entity_type,
            data=a.data,
        )
        for a, studio_name, email in (await db.execute(query)).all()
    ]


def _last_months(now: datetime, n: int = 12) -> list[str]:
    y, m = now.year, now.month
    out = []
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return out[::-1]


async def _by_month(
    db: AsyncSession, column: Any, value: Any, *where: Any, since: datetime
) -> dict[str, int]:
    month = func.to_char(func.date_trunc("month", column), "YYYY-MM")
    rows = await db.execute(select(month, value).where(column >= since, *where).group_by(month))
    return {str(k): int(v or 0) for k, v in rows}


async def _per_studio(db: AsyncSession, query: Any) -> dict[uuid.UUID, int]:
    return {sid: int(n) for sid, n in await db.execute(query) if sid is not None}


async def insights(db: AsyncSession) -> schemas.Insights:
    from app.features.assistant.models import AssistantExchange
    from app.features.support.models import SupportQuestion

    now = _now()
    months = _last_months(now)
    year_start = datetime(int(months[0][:4]), int(months[0][5:]), 1, tzinfo=UTC)
    since = now - timedelta(days=30)
    net = PlatformPayment.amount_paise - PlatformPayment.refunded_paise
    paid = PlatformPayment.status.in_(["captured", "refunded"])
    revenue = await _by_month(db, PlatformPayment.captured_at, func.sum(net), paid, since=year_start)
    signups = await _by_month(db, Studio.created_at, func.count(), since=year_start)
    total = await db.scalar(select(func.coalesce(func.sum(net), 0)).where(paid))

    plans = []
    counts: dict[tuple[uuid.UUID, str], int] = {
        (pid, status): int(n)
        for pid, status, n in await db.execute(
            select(Subscription.plan_id, Subscription.status, func.count()).group_by(
                Subscription.plan_id, Subscription.status
            )
        )
    }
    for plan in await db.scalars(select(Plan).order_by(Plan.price_paise.nulls_first(), Plan.code)):
        plans.append(
            schemas.PlanMix(
                code=plan.code,
                name=plan.name,
                price_paise=plan.price_paise,
                interval=plan.interval,
                active=counts.get((plan.id, "active"), 0),
                trialing=counts.get((plan.id, "trialing"), 0),
                past_due=counts.get((plan.id, "past_due"), 0),
                cancelled=counts.get((plan.id, "cancelled"), 0),
            )
        )

    assistant_q = (
        select(Membership.studio_id, func.count())
        .join(AssistantExchange, AssistantExchange.membership_id == Membership.id)
        .where(AssistantExchange.created_at >= since)
        .group_by(Membership.studio_id)
    )
    assistant = await _per_studio(db, assistant_q)
    ai = schemas.AiUsage(
        assistant_questions_30d=sum(assistant.values()),
        faces_indexed_30d=await _count(db, Face, Face.created_at >= since),
        guests_matched_30d=await _count(db, Guest, Guest.last_match_at >= since),
        ai_credits_left=int(
            await db.scalar(select(func.coalesce(func.sum(Subscription.ai_credits), 0))) or 0
        ),
    )

    actions = await _per_studio(
        db,
        select(AuditLog.studio_id, func.count())
        .where(AuditLog.studio_id.is_not(None), AuditLog.created_at >= since)
        .group_by(AuditLog.studio_id),
    )
    last_active = {
        sid: when
        for sid, when in await db.execute(
            select(AuditLog.studio_id, func.max(AuditLog.created_at))
            .where(AuditLog.studio_id.is_not(None))
            .group_by(AuditLog.studio_id)
        )
    }
    bookings = await _per_studio(
        db, select(Order.studio_id, func.count()).where(Order.created_at >= since).group_by(Order.studio_id)
    )
    photos = await _per_studio(
        db, select(Photo.studio_id, func.count()).where(Photo.created_at >= since).group_by(Photo.studio_id)
    )
    subs = {s.studio_id: (s.plan_id, s.status) for s in await db.scalars(select(Subscription))}
    plan_names = {p.id: p.name for p in await db.scalars(select(Plan))}
    rows = []
    for studio in await db.scalars(select(Studio).where(Studio.suspended_at.is_(None))):
        plan_id, status = subs.get(studio.id, (None, "none"))
        rows.append(
            schemas.StudioActivity(
                id=studio.id,
                name=studio.name,
                plan=plan_names.get(plan_id, "-") if plan_id else "-",
                status=status,
                signed_up_at=studio.created_at,
                actions_30d=actions.get(studio.id, 0),
                bookings_30d=bookings.get(studio.id, 0),
                photos_30d=photos.get(studio.id, 0),
                assistant_30d=assistant.get(studio.id, 0),
                last_active_at=last_active.get(studio.id),
            )
        )

    def score(r: schemas.StudioActivity) -> tuple[int, int, int]:
        return (r.actions_30d + 5 * r.bookings_30d, r.photos_30d, r.assistant_30d)

    settled = [r for r in rows if r.signed_up_at <= now - timedelta(days=14)]
    return schemas.Insights(
        revenue_total_paise=int(total or 0),
        revenue_by_month=[schemas.MonthValue(month=m, value=revenue.get(m, 0)) for m in months],
        signups_by_month=[schemas.MonthValue(month=m, value=signups.get(m, 0)) for m in months],
        plans=plans,
        ai=ai,
        top_studios=sorted(rows, key=score, reverse=True)[:8],
        least_active=sorted(settled, key=lambda r: (score(r), r.last_active_at or r.signed_up_at))[:8],
        open_questions=await _count(db, SupportQuestion, SupportQuestion.status == "open"),
    )
