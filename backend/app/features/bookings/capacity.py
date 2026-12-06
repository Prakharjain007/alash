"""Availability: how many functions a studio takes in a day, and dates it closes or limits.

A studio sets a default number of functions per day (none = no limit). On top of that it can
close a date (0 functions) or take fewer on one date. Only booked functions on a fixed date
count toward the limit; queries and pencilled dates are holds. Like clashes, a closed or full
day only warns: a booking can still be saved on it.
"""

import uuid
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import Date, ForeignKey, SmallInteger, String, UniqueConstraint, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.core.errors import ForbiddenError, UnprocessableError
from app.core.permissions import Capability
from app.database.base import Base, Timestamps, UUIDPrimaryKey
from app.features.audit import service as audit
from app.features.auth.dependencies import DbSession
from app.features.bookings import schemas as booking_schemas
from app.features.bookings.models import CLOSED_STATUSES, EventFunction, Order, OrderStatus
from app.features.clients.service import studio_today
from app.features.studios.dependencies import CurrentStudio, StudioContext
from app.features.studios.models import Studio

MAX_RANGE_DAYS = 92
MAX_PER_DAY = 20


class DayLimit(UUIDPrimaryKey, Timestamps, Base):
    """A date the studio closed (max_functions 0) or takes fewer functions on."""

    __tablename__ = "day_limits"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"))
    day: Mapped[date] = mapped_column(Date)
    max_functions: Mapped[int] = mapped_column(SmallInteger)
    note: Mapped[str | None] = mapped_column(String(200))

    __table_args__ = (UniqueConstraint("studio_id", "day", name="uq_day_limits_studio_day"),)


# --- schemas -----------------------------------------------------------------------------------

PerDay = Annotated[int, Field(ge=1, le=MAX_PER_DAY)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class CapacitySettings(BaseModel):
    functions_per_day: PerDay | None = Field(
        default=None, description="Booked functions that make a day full; null for no limit"
    )


class DayLimitIn(BaseModel):
    max_functions: Annotated[int, Field(ge=0, le=MAX_PER_DAY, description="0 closes the date")]
    note: Note | None = None


class DayLimitOut(BaseModel):
    day: date
    max_functions: int
    note: str | None
    booked: int = Field(description="Booked functions already on this date")


class DayCount(BaseModel):
    day: date
    booked: int = Field(description="Functions of booked bookings on a fixed date")
    held: int = Field(description="Functions of queries, or on a pencilled-in date")
    limit: int | None = Field(description="Functions this day takes: its own limit or the studio's")
    closed: bool
    note: str | None = None


class AvailabilityDays(BaseModel):
    functions_per_day: int | None
    days: list[DayCount] = Field(description="Only days with bookings or their own limit")


class AvailabilitySettingsOut(BaseModel):
    functions_per_day: int | None
    limits: list[DayLimitOut] = Field(description="Closed and limited dates from today on")


# --- service -----------------------------------------------------------------------------------


def _require_view(ctx: StudioContext) -> None:
    if not (ctx.can(Capability.BOOKINGS_READ_ALL) or ctx.can(Capability.BOOKINGS_WRITE)):
        raise ForbiddenError()


def _counts_query(studio_id: uuid.UUID):  # type: ignore[no-untyped-def]
    booked = (Order.status.in_((OrderStatus.CONFIRMED, OrderStatus.COMPLETED))) & (
        EventFunction.date_tentative.is_(False)
    )
    return (
        select(
            EventFunction.event_date,
            func.count().filter(booked).label("booked"),
            func.count().filter(~booked).label("held"),
        )
        .join(Order, Order.id == EventFunction.order_id)
        .where(EventFunction.studio_id == studio_id, Order.status.not_in(CLOSED_STATUSES))
        .group_by(EventFunction.event_date)
    )


async def _limits(db: AsyncSession, studio_id: uuid.UUID, start: date, end: date | None) -> list[DayLimit]:
    query = select(DayLimit).where(DayLimit.studio_id == studio_id, DayLimit.day >= start)
    if end is not None:
        query = query.where(DayLimit.day <= end)
    return list(await db.scalars(query.order_by(DayLimit.day)))


async def days(db: AsyncSession, ctx: StudioContext, start: date, end: date) -> AvailabilityDays:
    """Per-day counts and limits for a date picker. Counts only, so no booking details leak."""
    _require_view(ctx)
    if end < start or end - start > timedelta(days=MAX_RANGE_DAYS):
        raise UnprocessableError(f"Choose a range of up to {MAX_RANGE_DAYS} days.", code="invalid_range")
    default = ctx.studio.functions_per_day
    counts = {
        d: (booked, held)
        for d, booked, held in await db.execute(
            _counts_query(ctx.studio_id).where(EventFunction.event_date.between(start, end))
        )
    }
    limits = {row.day: row for row in await _limits(db, ctx.studio_id, start, end)}
    out: list[DayCount] = []
    for day in sorted(set(counts) | set(limits)):
        booked, held = counts.get(day, (0, 0))
        own = limits.get(day)
        limit = own.max_functions if own else default
        out.append(
            DayCount(
                day=day,
                booked=booked,
                held=held,
                limit=limit,
                closed=limit == 0,
                note=own.note if own else None,
            )
        )
    return AvailabilityDays(functions_per_day=default, days=out)


async def get_settings(db: AsyncSession, ctx: StudioContext) -> AvailabilitySettingsOut:
    _require_view(ctx)
    limits = await _limits(db, ctx.studio_id, studio_today(ctx), None)
    booked: dict[date, int] = {}
    if limits:
        rows = await db.execute(
            _counts_query(ctx.studio_id).where(EventFunction.event_date.in_([row.day for row in limits]))
        )
        booked = {d: b for d, b, _ in rows}
    return AvailabilitySettingsOut(
        functions_per_day=ctx.studio.functions_per_day,
        limits=[
            DayLimitOut(
                day=row.day, max_functions=row.max_functions, note=row.note, booked=booked.get(row.day, 0)
            )
            for row in limits
        ],
    )


async def update_settings(
    db: AsyncSession, ctx: StudioContext, data: CapacitySettings
) -> AvailabilitySettingsOut:
    ctx.require(Capability.STUDIO_MANAGE)
    studio = await db.get_one(Studio, ctx.studio_id, with_for_update=True, populate_existing=True)
    studio.functions_per_day = data.functions_per_day
    audit.record(
        db,
        "studio.functions_per_day_updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
        data={"functions_per_day": data.functions_per_day},
    )
    await db.commit()
    return await get_settings(db, ctx)


async def set_limit(
    db: AsyncSession, ctx: StudioContext, day: date, data: DayLimitIn
) -> AvailabilitySettingsOut:
    ctx.require(Capability.BOOKINGS_WRITE)
    if day < studio_today(ctx):
        raise UnprocessableError("Choose today or a later date.", code="past_date")
    row = await db.scalar(
        select(DayLimit).where(DayLimit.studio_id == ctx.studio_id, DayLimit.day == day).with_for_update()
    )
    if row is None:
        row = DayLimit(studio_id=ctx.studio_id, day=day)
        db.add(row)
    row.max_functions = data.max_functions
    row.note = data.note or None
    audit.record(
        db,
        "studio.day_limit_set",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
        data={"day": day.isoformat(), "max_functions": data.max_functions},
    )
    await db.commit()
    return await get_settings(db, ctx)


async def remove_limit(db: AsyncSession, ctx: StudioContext, day: date) -> None:
    ctx.require(Capability.BOOKINGS_WRITE)
    deleted = await db.execute(
        delete(DayLimit)
        .where(DayLimit.studio_id == ctx.studio_id, DayLimit.day == day)
        .returning(DayLimit.id)
    )
    if deleted.first() is not None:
        audit.record(
            db,
            "studio.day_limit_removed",
            actor_user_id=ctx.user.id,
            studio_id=ctx.studio_id,
            entity_type="studio",
            entity_id=ctx.studio_id,
            data={"day": day.isoformat()},
        )
    await db.commit()


async def day_warnings(
    db: AsyncSession,
    ctx: StudioContext,
    dates: list[date],
    *,
    exclude_order_id: uuid.UUID | None = None,
    exclude_function_ids: list[uuid.UUID] | None = None,
) -> list[booking_schemas.DayWarning]:
    """Closed or full days among a booking's dates (each requested function counts once)."""
    wanted: dict[date, int] = {}
    for day in dates:
        wanted[day] = wanted.get(day, 0) + 1
    if not wanted:
        return []
    limits = {
        row.day: row
        for row in await db.scalars(
            select(DayLimit).where(DayLimit.studio_id == ctx.studio_id, DayLimit.day.in_(list(wanted)))
        )
    }
    default = ctx.studio.functions_per_day
    if default is None and not limits:
        return []
    query = _counts_query(ctx.studio_id).where(EventFunction.event_date.in_(list(wanted)))
    if exclude_order_id is not None:
        query = query.where(Order.id != exclude_order_id)
    if exclude_function_ids:
        query = query.where(EventFunction.id.not_in(exclude_function_ids))
    booked = {d: b for d, b, _ in await db.execute(query)}
    warnings: list[booking_schemas.DayWarning] = []
    for day in sorted(wanted):
        own = limits.get(day)
        limit = own.max_functions if own else default
        if limit is None:
            continue
        taken = booked.get(day, 0)
        if limit == 0:
            kind = "closed"
        elif taken + wanted[day] > limit:
            kind = "full"
        else:
            continue
        warnings.append(
            booking_schemas.DayWarning(
                event_date=day, kind=kind, limit=limit, booked=taken, note=own.note if own else None
            )
        )
    return warnings


# --- routes ------------------------------------------------------------------------------------

router = APIRouter(tags=["bookings"])


@router.get("/availability/days", response_model=AvailabilityDays)
async def availability_days(studio: CurrentStudio, db: DbSession, start: date, end: date) -> AvailabilityDays:
    """How busy each day is, for date pickers: booked and held functions against the day's limit."""
    return await days(db, studio, start, end)


@router.get("/availability/settings", response_model=AvailabilitySettingsOut)
async def availability_settings(studio: CurrentStudio, db: DbSession) -> AvailabilitySettingsOut:
    return await get_settings(db, studio)


@router.put("/availability/settings", response_model=AvailabilitySettingsOut)
async def update_availability_settings(
    body: CapacitySettings, studio: CurrentStudio, db: DbSession
) -> AvailabilitySettingsOut:
    """Functions per day that mark a day full (null for no limit)."""
    return await update_settings(db, studio, body)


@router.put("/availability/limits/{day}", response_model=AvailabilitySettingsOut)
async def set_day_limit(
    day: date, body: DayLimitIn, studio: CurrentStudio, db: DbSession
) -> AvailabilitySettingsOut:
    """Close a date (0) or take fewer functions on it. Existing bookings stay."""
    return await set_limit(db, studio, day, body)


@router.delete("/availability/limits/{day}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_day_limit(day: date, studio: CurrentStudio, db: DbSession) -> Response:
    await remove_limit(db, studio, day)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
