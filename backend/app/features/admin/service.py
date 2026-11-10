"""Platform super-admin rules and queries (PRD P). Callers must already have checked `is_superadmin`."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError, UnprocessableError
from app.features.admin import schemas
from app.features.audit.models import AuditLog
from app.features.auth.models import User
from app.features.faces.models import Face, Guest
from app.features.media.models import Photo
from app.features.notifications.models import MessageLog
from app.features.studios.models import Membership, Studio
from app.features.subscriptions.models import AiPack, Plan, PlatformPayment, Subscription
from app.features.subscriptions.service import ensure
from app.integrations import razorpay_client

# Unit costs for the cost dashboard (₹, paise). Tune from real bills; they are estimates.
COST_R2_PAISE_PER_GB_MONTH = 125
COST_WEB_COPY_MB = 0.45
COST_WHATSAPP_PAISE = 35
COST_FACE_CPU_PAISE_PER_1000 = 300


def _now() -> datetime:
    return datetime.now(UTC)


async def _count(db: AsyncSession, model: Any, *where: Any) -> int:
    return int(await db.scalar(select(func.count()).select_from(model).where(*where)) or 0)


async def overview(db: AsyncSession) -> schemas.Overview:
    since = _now() - timedelta(days=30)
    revenue = await db.scalar(
        select(
            func.coalesce(func.sum(PlatformPayment.amount_paise - PlatformPayment.refunded_paise), 0)
        ).where(
            PlatformPayment.status.in_(["captured", "refunded"]),
            PlatformPayment.captured_at >= since,
        )
    )
    return schemas.Overview(
        studios=await _count(db, Studio),
        paying=await _count(db, Subscription, Subscription.status == "active"),
        trialing=await _count(db, Subscription, Subscription.status == "trialing"),
        suspended=await _count(db, Studio, Studio.suspended_at.is_not(None)),
        photos=await _count(db, Photo),
        faces=await _count(db, Face),
        guests=await _count(db, Guest),
        messages_30d=await _count(db, MessageLog, MessageLog.created_at >= since),
        revenue_30d_paise=int(revenue or 0),
    )


async def _studio_row(db: AsyncSession, studio: Studio) -> schemas.StudioRow:
    sub = await ensure(db, studio)
    plan = await db.get_one(Plan, sub.plan_id)
    owner = await db.scalar(
        select(User.email)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.studio_id == studio.id, Membership.role == "owner")
        .limit(1)
    )
    return schemas.StudioRow(
        id=studio.id,
        name=studio.name,
        owner_email=owner,
        plan=plan.name,
        status=sub.status,
        trial_ends_at=sub.trial_ends_at,
        ai_credits=sub.ai_credits,
        photos=await _count(db, Photo, Photo.studio_id == studio.id),
        suspended=studio.suspended_at is not None,
        created_at=studio.created_at,
    )


async def list_studios(db: AsyncSession, q: str | None) -> list[schemas.StudioRow]:
    query = select(Studio).order_by(Studio.created_at.desc()).limit(200)
    if q:
        query = query.where(Studio.name.ilike(f"%{q.replace('%', '').replace('_', '')}%"))
    rows = [await _studio_row(db, studio) for studio in await db.scalars(query)]
    await db.commit()  # `ensure` may have created a missing trial subscription
    return rows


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
    for field, value in body.model_dump().items():
        setattr(plan, field, value)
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


async def usage(db: AsyncSession, days: int) -> schemas.Usage:
    since = _now() - timedelta(days=days)

    async def per_day(column: Any, *where: Any) -> dict[str, int]:
        day = func.date_trunc("day", column)
        rows = await db.execute(select(day, func.count()).where(column >= since, *where).group_by(day))
        return {d.date().isoformat(): int(n) for d, n in rows}

    photos_by_day = await per_day(Photo.created_at)
    faces_by_day = await per_day(Face.created_at)
    messages_by_day = await per_day(MessageLog.created_at, MessageLog.status == "sent")
    all_days = sorted(set(photos_by_day) | set(faces_by_day) | set(messages_by_day))
    photos_total = await _count(db, Photo, Photo.display_key.is_not(None))
    storage_gb = round(photos_total * COST_WEB_COPY_MB / 1024, 2)
    month_ago = _now() - timedelta(days=30)
    whatsapp_30 = await _count(
        db, MessageLog, MessageLog.channel == "whatsapp", MessageLog.created_at >= month_ago
    )
    faces_30 = await _count(db, Face, Face.created_at >= month_ago)
    breakdown = {
        "r2_storage": int(storage_gb * COST_R2_PAISE_PER_GB_MONTH),
        "whatsapp": whatsapp_30 * COST_WHATSAPP_PAISE,
        "face_cpu": faces_30 * COST_FACE_CPU_PAISE_PER_1000 // 1000,
    }
    return schemas.Usage(
        days=[
            schemas.UsageDay(
                day=d,
                photos=photos_by_day.get(d, 0),
                faces=faces_by_day.get(d, 0),
                messages=messages_by_day.get(d, 0),
            )
            for d in all_days
        ],
        photos_total=photos_total,
        storage_gb_estimate=storage_gb,
        monthly_cost_estimate_paise=sum(breakdown.values()),
        cost_breakdown_paise=breakdown,
    )


async def audit_log(
    db: AsyncSession, studio_id: uuid.UUID | None, action: str | None
) -> list[schemas.AuditRow]:
    query = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(300)
    if studio_id:
        query = query.where(AuditLog.studio_id == studio_id)
    if action:
        query = query.where(AuditLog.action.startswith(action))
    return [
        schemas.AuditRow(
            when=a.created_at,
            action=a.action,
            studio_id=a.studio_id,
            actor_user_id=a.actor_user_id,
            entity_type=a.entity_type,
            data=a.data,
        )
        for a in await db.scalars(query)
    ]
