import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.bookings.models import FunctionCrew
from app.features.crew import schemas
from app.features.crew.models import CrewMember
from app.features.studios.dependencies import StudioContext


def to_out(ctx: StudioContext, member: CrewMember) -> schemas.CrewOut:
    return schemas.CrewOut(
        id=member.id,
        name=member.name,
        role=member.role,
        phone=member.phone,
        daily_rate_paise=member.daily_rate_paise if ctx.can(Capability.FINANCE_READ) else None,
        notes=member.notes,
        is_active=member.is_active,
        created_at=member.created_at,
    )


async def list_crew(db: AsyncSession, ctx: StudioContext, include_inactive: bool) -> list[schemas.CrewOut]:
    ctx.require(Capability.CREW_READ)
    query = select(CrewMember).where(CrewMember.studio_id == ctx.studio_id)
    if not include_inactive:
        query = query.where(CrewMember.is_active.is_(True))
    rows = await db.scalars(query.order_by(CrewMember.name, CrewMember.id))
    return [to_out(ctx, m) for m in rows]


async def _get(db: AsyncSession, ctx: StudioContext, crew_id: uuid.UUID) -> CrewMember:
    member = await db.scalar(
        select(CrewMember).where(CrewMember.id == crew_id, CrewMember.studio_id == ctx.studio_id)
    )
    if member is None:
        raise NotFoundError("Crew member not found.")
    return member


async def create_crew(db: AsyncSession, ctx: StudioContext, data: schemas.CrewCreate) -> schemas.CrewOut:
    ctx.require(Capability.CREW_WRITE)
    member = CrewMember(studio_id=ctx.studio_id, **data.model_dump())
    db.add(member)
    await db.commit()
    await db.refresh(member)
    return to_out(ctx, member)


async def update_crew(
    db: AsyncSession, ctx: StudioContext, crew_id: uuid.UUID, data: schemas.CrewUpdate
) -> schemas.CrewOut:
    ctx.require(Capability.CREW_WRITE)
    member = await _get(db, ctx, crew_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        if field in ("name", "role", "is_active") and value is None:
            continue
        setattr(member, field, value)
    await db.commit()
    await db.refresh(member)
    return to_out(ctx, member)


async def delete_crew(db: AsyncSession, ctx: StudioContext, crew_id: uuid.UUID) -> None:
    ctx.require(Capability.CREW_WRITE)
    member = await _get(db, ctx, crew_id)
    if await db.scalar(
        select(FunctionCrew.function_id).where(FunctionCrew.crew_member_id == crew_id).limit(1)
    ):
        raise ConflictError(
            "This crew member is assigned to bookings. Mark them inactive instead.",
            code="crew_in_use",
        )
    await db.delete(member)
    audit.record(
        db,
        "crew.deleted",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="crew_member",
        entity_id=crew_id,
    )
    await db.commit()
