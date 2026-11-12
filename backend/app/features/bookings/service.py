"""Bookings: orders with functions, POCs, crew and staff assignment, clash checks, calendar.

Visibility (ADR 0008): owners and managers see every booking. Photographers and editors see
only bookings with a function they're assigned to, and only those functions. Amounts need
FINANCE_READ; client contact details need CLIENTS_READ.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Protocol

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.pagination import Page, PageParams
from app.core.permissions import Capability, Role
from app.features.audit import service as audit
from app.features.auth.models import User
from app.features.billing import auto as billing_auto
from app.features.billing import service as billing
from app.features.billing.schemas import PaymentIn
from app.features.bookings import schemas
from app.features.bookings.models import (
    CLOSED_STATUSES,
    EventFunction,
    FunctionCrew,
    FunctionStaff,
    Order,
    OrderContact,
    OrderStatus,
)
from app.features.clients.models import Client
from app.features.crew.models import CrewMember
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Membership, MembershipStatus

MAX_CALENDAR_DAYS = 92

_DETAIL_OPTIONS = (
    selectinload(Order.client),
    selectinload(Order.contacts),
    selectinload(Order.functions)
    .selectinload(EventFunction.crew_links)
    .selectinload(FunctionCrew.crew_member),
    selectinload(Order.functions)
    .selectinload(EventFunction.staff_links)
    .selectinload(FunctionStaff.membership)
    .selectinload(Membership.user),
)


class _Slot(Protocol):
    @property
    def event_date(self) -> date | None: ...
    @property
    def crew_ids(self) -> list[uuid.UUID]: ...
    @property
    def staff_ids(self) -> list[uuid.UUID]: ...


# --- permissions --------------------------------------------------------------------------


def _sees_all(ctx: StudioContext) -> bool:
    return ctx.can(Capability.BOOKINGS_READ_ALL)


def _require_read(ctx: StudioContext) -> None:
    if not (_sees_all(ctx) or ctx.can(Capability.BOOKINGS_READ_ASSIGNED)):
        raise ForbiddenError()


def _assigned_function_ids(ctx: StudioContext):  # type: ignore[no-untyped-def]
    return select(FunctionStaff.function_id).where(FunctionStaff.membership_id == ctx.membership.id)


# --- clash detection ----------------------------------------------------------------------


async def find_clashes(
    db: AsyncSession,
    studio_id: uuid.UUID,
    slots: Sequence[tuple[_Slot, str | None]],
    *,
    exclude_order_id: uuid.UUID | None = None,
    exclude_function_ids: Iterable[uuid.UUID] = (),
) -> list[schemas.Clash]:
    """Other active bookings on the same dates, and crew or staff double-booked on those dates."""
    # Functions whose date is still to be decided can't clash with anything.
    dates = {slot.event_date for slot, _ in slots if slot.event_date}
    if not dates:
        return []
    query = (
        select(
            EventFunction.id,
            EventFunction.name,
            EventFunction.event_date,
            EventFunction.date_tentative,
            Order.id.label("order_id"),
            Order.title,
            Order.status,
        )
        .join(Order, Order.id == EventFunction.order_id)
        .where(
            EventFunction.studio_id == studio_id,
            EventFunction.event_date.in_(dates),
            Order.status.not_in(CLOSED_STATUSES),
        )
    )
    if exclude_order_id is not None:
        query = query.where(Order.id != exclude_order_id)
    excluded = list(exclude_function_ids)
    if excluded:
        query = query.where(EventFunction.id.not_in(excluded))
    others = (await db.execute(query)).all()
    if not others:
        return []
    other_ids = [o.id for o in others]
    crew_by_fn: dict[uuid.UUID, dict[uuid.UUID, str]] = defaultdict(dict)
    for fn_id, crew_id, crew_name in await db.execute(
        select(FunctionCrew.function_id, CrewMember.id, CrewMember.name)
        .join(CrewMember, CrewMember.id == FunctionCrew.crew_member_id)
        .where(FunctionCrew.function_id.in_(other_ids))
    ):
        crew_by_fn[fn_id][crew_id] = crew_name
    staff_by_fn: dict[uuid.UUID, dict[uuid.UUID, str | None]] = defaultdict(dict)
    for fn_id, membership_id, full_name in await db.execute(
        select(FunctionStaff.function_id, Membership.id, User.full_name)
        .join(Membership, Membership.id == FunctionStaff.membership_id)
        .join(User, User.id == Membership.user_id)
        .where(FunctionStaff.function_id.in_(other_ids))
    ):
        staff_by_fn[fn_id][membership_id] = full_name

    clashes: list[schemas.Clash] = []
    for slot, name in slots:
        pencilled = bool(getattr(slot, "date_tentative", False))
        for other in (o for o in others if slot.event_date and o.event_date == slot.event_date):
            base = {
                "event_date": slot.event_date,
                "function_name": name,
                "other_order_id": other.order_id,
                "other_order_title": other.title,
                "other_function_name": other.name,
                "tentative": pencilled or other.date_tentative or other.status == OrderStatus.QUOTED,
            }
            clashes.append(schemas.Clash(type="date", **base))
            for crew_id in slot.crew_ids:
                if crew_id in crew_by_fn[other.id]:
                    clashes.append(
                        schemas.Clash(
                            type="crew",
                            crew_member_id=crew_id,
                            crew_member_name=crew_by_fn[other.id][crew_id],
                            **base,
                        )
                    )
            for membership_id in slot.staff_ids:
                if membership_id in staff_by_fn[other.id]:
                    clashes.append(
                        schemas.Clash(
                            type="staff",
                            staff_membership_id=membership_id,
                            staff_name=staff_by_fn[other.id][membership_id],
                            **base,
                        )
                    )
    return clashes


def _raise_if_unacknowledged(clashes: list[schemas.Clash], acknowledged: bool) -> None:
    """Clashes with booked work need a confirmation; clashes with queries only inform."""
    if any(not c.tentative for c in clashes) and not acknowledged:
        raise ConflictError(
            "This booking clashes with other bookings. Review the clashes and confirm to continue.",
            code="booking_clash",
            details={"clashes": [c.model_dump(mode="json") for c in clashes]},
        )


async def check_availability(
    db: AsyncSession, ctx: StudioContext, data: schemas.AvailabilityCheck
) -> list[schemas.Clash]:
    ctx.require(Capability.BOOKINGS_WRITE)
    own = [f.function_id for f in data.functions if f.function_id]
    return await find_clashes(
        db,
        ctx.studio_id,
        [(f, f.name) for f in data.functions],
        exclude_order_id=data.exclude_order_id,
        exclude_function_ids=own,
    )


# --- reference validation -------------------------------------------------------------------


async def _validate_client(db: AsyncSession, ctx: StudioContext, client_id: uuid.UUID) -> None:
    if not await db.scalar(
        select(Client.id).where(Client.id == client_id, Client.studio_id == ctx.studio_id)
    ):
        raise UnprocessableError("Client not found.", code="invalid_client")


async def _validate_people(
    db: AsyncSession, ctx: StudioContext, crew_ids: set[uuid.UUID], staff_ids: set[uuid.UUID]
) -> None:
    if crew_ids:
        found = set(
            await db.scalars(
                select(CrewMember.id).where(
                    CrewMember.id.in_(crew_ids),
                    CrewMember.studio_id == ctx.studio_id,
                    CrewMember.is_active.is_(True),
                )
            )
        )
        if found != crew_ids:
            raise UnprocessableError("Some crew members weren't found or are inactive.", code="invalid_crew")
    if staff_ids:
        found = set(
            await db.scalars(
                select(Membership.id).where(
                    Membership.id.in_(staff_ids),
                    Membership.studio_id == ctx.studio_id,
                    Membership.status == MembershipStatus.ACTIVE,
                )
            )
        )
        if found != staff_ids:
            raise UnprocessableError("Some team members weren't found.", code="invalid_staff")


async def _own_package(
    db: AsyncSession, ctx: StudioContext, package_id: uuid.UUID | None
) -> uuid.UUID | None:
    """A package id from the client must be one of this studio's packages."""
    if package_id is None:
        return None
    from app.features.packages.service import get_package

    return (await get_package(db, ctx, package_id)).id


def _new_function(ctx: StudioContext, data: schemas.FunctionIn, position: int) -> EventFunction:
    fn = EventFunction(
        studio_id=ctx.studio_id,
        name=data.name,
        event_date=data.event_date,
        date_tentative=data.date_tentative and data.event_date is not None,
        start_time=data.start_time,
        end_time=data.end_time,
        venue=data.venue,
        notes=data.notes,
        position=position,
    )
    fn.crew_links = [FunctionCrew(crew_member_id=c, studio_id=ctx.studio_id) for c in data.crew_ids]
    fn.staff_links = [FunctionStaff(membership_id=s, studio_id=ctx.studio_id) for s in data.staff_ids]
    return fn


# --- read ------------------------------------------------------------------------------------


def _to_out(
    ctx: StudioContext,
    order: Order,
    warnings: list[schemas.Clash] | None = None,
    visible_function_ids: set[uuid.UUID] | None = None,
    paid_paise: int = 0,
) -> schemas.OrderOut:
    finance = ctx.can(Capability.FINANCE_READ)
    contact_details = ctx.can(Capability.CLIENTS_READ)
    functions = [
        schemas.FunctionOut(
            id=f.id,
            name=f.name,
            event_date=f.event_date,
            date_tentative=f.date_tentative,
            start_time=f.start_time,
            end_time=f.end_time,
            venue=f.venue,
            notes=f.notes,
            crew=[
                schemas.CrewRef(
                    id=link.crew_member.id,
                    name=link.crew_member.name,
                    role=link.crew_member.role,
                    phone=link.crew_member.phone,
                )
                for link in sorted(f.crew_links, key=lambda x: x.crew_member.name)
            ],
            staff=[
                schemas.StaffRef(
                    membership_id=link.membership.id,
                    full_name=link.membership.user.full_name,
                    role=Role(link.membership.role),
                )
                for link in f.staff_links
            ],
        )
        for f in order.functions
        if visible_function_ids is None or f.id in visible_function_ids
    ]
    return schemas.OrderOut(
        id=order.id,
        title=order.title,
        client=schemas.ClientRef(
            id=order.client.id,
            full_name=order.client.full_name,
            phone=order.client.phone if contact_details else None,
            email=order.client.email if contact_details else None,
        ),
        package_name=order.package_name,
        couple_phone=order.couple_phone if contact_details else None,
        couple_phone_2=order.couple_phone_2 if contact_details else None,
        package_id=order.package_id,
        total_amount_paise=order.total_amount_paise if finance else None,
        paid_paise=paid_paise if finance else None,
        balance_paise=order.total_amount_paise - paid_paise if finance else None,
        status=OrderStatus(order.status),
        notes=order.notes,
        contacts=[
            schemas.ContactOut(id=c.id, name=c.name, phone=c.phone, relation=c.relation)
            for c in order.contacts
        ],
        functions=functions,
        created_at=order.created_at,
        warnings=warnings or [],
    )


async def _load(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID
) -> tuple[Order, set[uuid.UUID] | None]:
    _require_read(ctx)
    order = await db.scalar(
        select(Order)
        .where(Order.id == order_id, Order.studio_id == ctx.studio_id)
        .options(*_DETAIL_OPTIONS)
        # Serialise committed state, never a stale identity-map copy from earlier in the request.
        .execution_options(populate_existing=True)
    )
    if order is None:
        raise NotFoundError("Booking not found.")
    if _sees_all(ctx):
        return order, None
    visible = set(
        await db.scalars(
            _assigned_function_ids(ctx).where(FunctionStaff.function_id.in_([f.id for f in order.functions]))
        )
    )
    if not visible:
        raise NotFoundError("Booking not found.")
    return order, visible


async def get_order(
    db: AsyncSession,
    ctx: StudioContext,
    order_id: uuid.UUID,
    warnings: list[schemas.Clash] | None = None,
) -> schemas.OrderOut:
    order, visible = await _load(db, ctx, order_id)
    paid = (await billing.paid_for_orders(db, [order.id])).get(order.id, 0)
    return _to_out(ctx, order, warnings, visible, paid)


async def list_orders(
    db: AsyncSession,
    ctx: StudioContext,
    page: PageParams,
    *,
    status: OrderStatus | None,
    q: str | None,
    date_from: date | None,
    date_to: date | None,
    client_id: uuid.UUID | None = None,
) -> Page[schemas.OrderSummary]:
    _require_read(ctx)
    agg = (
        select(
            EventFunction.order_id,
            func.min(EventFunction.event_date).label("first_date"),
            func.max(EventFunction.event_date).label("last_date"),
            func.count().label("function_count"),
        )
        .where(EventFunction.studio_id == ctx.studio_id)
        .group_by(EventFunction.order_id)
        .subquery()
    )
    query = (
        select(
            Order.id,
            Order.title,
            Order.client_id,
            Order.status,
            Order.total_amount_paise,
            Client.full_name.label("client_name"),
            agg.c.first_date,
            agg.c.last_date,
            agg.c.function_count,
        )
        .join(Client, Client.id == Order.client_id)
        .outerjoin(agg, agg.c.order_id == Order.id)
        .where(Order.studio_id == ctx.studio_id)
    )
    if not _sees_all(ctx):
        query = query.where(
            Order.id.in_(
                select(EventFunction.order_id).where(EventFunction.id.in_(_assigned_function_ids(ctx)))
            )
        )
    if status is not None:
        query = query.where(Order.status == status)
    if client_id is not None:
        query = query.where(Order.client_id == client_id)
    if q:
        pattern = "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        query = query.where(
            or_(
                Order.title.ilike(pattern, escape="\\"),
                Client.full_name.ilike(pattern, escape="\\"),
            )
        )
    if date_from or date_to:
        in_range = select(EventFunction.order_id).where(EventFunction.studio_id == ctx.studio_id)
        if date_from:
            in_range = in_range.where(EventFunction.event_date >= date_from)
        if date_to:
            in_range = in_range.where(EventFunction.event_date <= date_to)
        query = query.where(Order.id.in_(in_range))
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = await db.execute(
        query.order_by(agg.c.first_date.desc().nulls_last(), Order.created_at.desc())
        .limit(page.limit)
        .offset(page.offset)
    )
    finance = ctx.can(Capability.FINANCE_READ)
    items = [
        schemas.OrderSummary(
            id=r.id,
            title=r.title,
            client_id=r.client_id,
            client_name=r.client_name,
            status=OrderStatus(r.status),
            first_date=r.first_date,
            last_date=r.last_date,
            function_count=r.function_count or 0,
            total_amount_paise=r.total_amount_paise if finance else None,
        )
        for r in rows
    ]
    return Page(items=items, total=total or 0, limit=page.limit, offset=page.offset)


# --- write -----------------------------------------------------------------------------------


_Slot4 = tuple[date | None, time | None, time | None, str, Iterable[uuid.UUID]]


def _overlaps(a_start: time | None, a_end: time | None, b_start: time | None, b_end: time | None) -> bool:
    """Two functions on one day overlap only when their times say so; without times they don't."""
    if a_start is None or b_start is None:
        return False
    if a_start == b_start:
        return True
    if a_end is None or b_end is None:
        return False
    return a_start < b_end and b_start < a_end


async def _no_crew_in_two_places(db: AsyncSession, slots: Iterable[_Slot4]) -> None:
    """Within one booking, a crew member can cover several functions on one day (Haldi in the
    morning, Mehendi in the evening), but not two whose times overlap."""
    listed = list(slots)
    for i, (day, start, end, name, crew) in enumerate(listed):
        if day is None:
            continue
        for other_day, o_start, o_end, other_name, other_crew in listed[:i]:
            if other_day != day or not _overlaps(start, end, o_start, o_end):
                continue
            shared = set(crew) & set(other_crew)
            if shared:
                member = await db.get(CrewMember, next(iter(shared)))
                who = member.name if member else "A crew member"
                raise UnprocessableError(
                    f"{who} is on {other_name} at the same time as {name} on {day:%d %b %Y}. "
                    "Change a time or the crew.",
                    code="crew_double_booked",
                )


async def _other_function_slots(
    db: AsyncSession, order_id: uuid.UUID, except_id: uuid.UUID | None = None
) -> list[_Slot4]:
    query = (
        select(EventFunction)
        .where(EventFunction.order_id == order_id)
        .options(selectinload(EventFunction.crew_links))
    )
    if except_id:
        query = query.where(EventFunction.id != except_id)
    return [
        (f.event_date, f.start_time, f.end_time, f.name, [link.crew_member_id for link in f.crew_links])
        for f in (await db.scalars(query)).all()
    ]


async def create_order(db: AsyncSession, ctx: StudioContext, data: schemas.OrderCreate) -> schemas.OrderOut:
    ctx.require(Capability.BOOKINGS_WRITE)
    await _validate_client(db, ctx, data.client_id)
    await _validate_people(
        db,
        ctx,
        {c for f in data.functions for c in f.crew_ids},
        {s for f in data.functions for s in f.staff_ids},
    )
    await _no_crew_in_two_places(
        db, [(f.event_date, f.start_time, f.end_time, f.name, f.crew_ids) for f in data.functions]
    )
    clashes = await find_clashes(db, ctx.studio_id, [(f, f.name) for f in data.functions])
    _raise_if_unacknowledged(clashes, data.acknowledge_clashes)
    order = Order(
        studio_id=ctx.studio_id,
        client_id=data.client_id,
        title=data.title,
        package_name=data.package_name,
        couple_phone=data.couple_phone,
        couple_phone_2=data.couple_phone_2,
        package_id=await _own_package(db, ctx, data.package_id),
        total_amount_paise=data.total_amount_paise,
        notes=data.notes,
        status=data.status,
        created_by=ctx.user.id,
    )
    order.functions = [_new_function(ctx, f, i) for i, f in enumerate(data.functions)]
    order.contacts = [
        OrderContact(studio_id=ctx.studio_id, name=c.name, phone=c.phone, relation=c.relation, position=i)
        for i, c in enumerate(data.contacts)
    ]
    db.add(order)
    await db.flush()
    if data.advance_paise > 0:
        # The advance is the booking's first payment, so it gets a receipt and shows in the ledger.
        await billing.record_payment(
            db,
            ctx,
            PaymentIn(
                order_id=order.id,
                amount_paise=data.advance_paise,
                method=data.advance_method,
                paid_on=datetime.now(UTC).date(),
                notes="Advance at booking",
            ),
            commit=False,
        )
    if order.status == OrderStatus.CONFIRMED:
        await billing_auto.on_order_booked(db, ctx, order)
    audit.record(
        db,
        "booking.created",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=order.id,
        data={"functions": len(data.functions), "acknowledged_clashes": len(clashes)},
    )
    await db.commit()
    return await get_order(db, ctx, order.id, clashes)


async def _order_for_write(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> Order:
    ctx.require(Capability.BOOKINGS_WRITE)
    order = await db.scalar(
        select(Order).where(Order.id == order_id, Order.studio_id == ctx.studio_id).with_for_update()
    )
    if order is None:
        raise NotFoundError("Booking not found.")
    return order


async def update_order(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, data: schemas.OrderUpdate
) -> schemas.OrderOut:
    order = await _order_for_write(db, ctx, order_id)
    old_total, old_status = order.total_amount_paise, order.status
    changes = data.model_dump(exclude_unset=True)
    if changes.get("client_id"):
        await _validate_client(db, ctx, changes["client_id"])
    for field, value in changes.items():
        if value is None and field in (
            "client_id",
            "title",
            "total_amount_paise",
            "status",
        ):
            continue
        setattr(order, field, value)
    if changes.get("package_id"):
        order.package_id = await _own_package(db, ctx, uuid.UUID(str(changes["package_id"])))
    if "couple_phone" in changes:
        # Keep the couple's album link pointing at the right WhatsApp number.
        from app.features.gallery.models import Gallery, Selector

        primary = await db.scalar(
            select(Selector)
            .join(Gallery, Gallery.id == Selector.gallery_id)
            .where(Gallery.order_id == order.id, Selector.is_primary.is_(True))
        )
        if primary is not None:
            client = await db.get_one(Client, order.client_id)
            primary.phone = order.couple_phone or client.phone
    if order.status != old_status and order.status in CLOSED_STATUSES:
        await billing_auto.on_order_cancelled(db, ctx, order)
    elif (
        order.status != old_status
        and old_status == OrderStatus.QUOTED
        and order.status == OrderStatus.CONFIRMED
    ):
        await billing_auto.on_order_booked(db, ctx, order)
    elif order.total_amount_paise != old_total and order.status not in CLOSED_STATUSES:
        await billing_auto.on_order_total_changed(db, ctx, order)
    action = {
        OrderStatus.CANCELLED: "booking.cancelled",
        OrderStatus.DECLINED: "booking.declined",
    }.get(changes.get("status"), "booking.updated")  # type: ignore[arg-type]
    audit.record(
        db,
        action,
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=order.id,
        data={"fields": sorted(changes)},
    )
    await db.commit()
    return await get_order(db, ctx, order.id)


async def add_function(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, data: schemas.FunctionCreate
) -> schemas.OrderOut:
    order = await _order_for_write(db, ctx, order_id)
    await _validate_people(db, ctx, set(data.crew_ids), set(data.staff_ids))
    await _no_crew_in_two_places(
        db,
        [
            *await _other_function_slots(db, order.id),
            (data.event_date, data.start_time, data.end_time, data.name, data.crew_ids),
        ],
    )
    clashes = await find_clashes(db, ctx.studio_id, [(data, data.name)], exclude_order_id=order.id)
    _raise_if_unacknowledged(clashes, data.acknowledge_clashes)
    position = await db.scalar(
        select(func.coalesce(func.max(EventFunction.position), -1) + 1).where(
            EventFunction.order_id == order.id
        )
    )
    fn = _new_function(ctx, data, int(position or 0))
    fn.order_id = order.id
    db.add(fn)
    audit.record(
        db,
        "booking.function_added",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=order.id,
    )
    await db.commit()
    return await get_order(db, ctx, order.id, clashes)


async def update_function(
    db: AsyncSession,
    ctx: StudioContext,
    order_id: uuid.UUID,
    function_id: uuid.UUID,
    data: schemas.FunctionUpdate,
) -> schemas.OrderOut:
    order = await _order_for_write(db, ctx, order_id)
    fn = await db.scalar(
        select(EventFunction)
        .where(EventFunction.id == function_id, EventFunction.order_id == order.id)
        .options(selectinload(EventFunction.crew_links), selectinload(EventFunction.staff_links))
    )
    if fn is None:
        raise NotFoundError("Function not found.")
    changes = data.model_dump(exclude_unset=True, exclude={"crew_ids", "staff_ids", "acknowledge_clashes"})
    crew_ids = (
        list(dict.fromkeys(data.crew_ids))
        if data.crew_ids is not None
        else [link.crew_member_id for link in fn.crew_links]
    )
    staff_ids = (
        list(dict.fromkeys(data.staff_ids))
        if data.staff_ids is not None
        else [link.membership_id for link in fn.staff_links]
    )
    await _validate_people(db, ctx, set(data.crew_ids or []), set(data.staff_ids or []))
    new_date = changes.get("event_date", fn.event_date)
    pencilled = changes.get("date_tentative")
    if pencilled is None:
        pencilled = fn.date_tentative
    start = changes.get("start_time", fn.start_time)
    end = changes.get("end_time", fn.end_time)
    if start and end and end <= start:
        raise UnprocessableError("End time must be after start time.", code="invalid_time_range")
    await _no_crew_in_two_places(
        db,
        [
            *await _other_function_slots(db, order.id, except_id=fn.id),
            (new_date, start, end, changes.get("name") or fn.name, crew_ids),
        ],
    )
    slot = schemas.AvailabilityItem(
        event_date=new_date, date_tentative=pencilled, crew_ids=crew_ids, staff_ids=staff_ids
    )
    clashes = await find_clashes(
        db, ctx.studio_id, [(slot, changes.get("name") or fn.name)], exclude_order_id=order.id
    )
    _raise_if_unacknowledged(clashes, data.acknowledge_clashes)
    for field, value in changes.items():
        if value is None and field in ("name", "date_tentative"):
            continue
        setattr(fn, field, value)
    if fn.event_date is None:
        fn.date_tentative = False  # nothing to pencil in
    if data.crew_ids is not None:
        keep = set(crew_ids)
        fn.crew_links = [link for link in fn.crew_links if link.crew_member_id in keep] + [
            FunctionCrew(crew_member_id=c, studio_id=ctx.studio_id)
            for c in crew_ids
            if c not in {link.crew_member_id for link in fn.crew_links}
        ]
    if data.staff_ids is not None:
        keep = set(staff_ids)
        fn.staff_links = [link for link in fn.staff_links if link.membership_id in keep] + [
            FunctionStaff(membership_id=s, studio_id=ctx.studio_id)
            for s in staff_ids
            if s not in {link.membership_id for link in fn.staff_links}
        ]
    audit.record(
        db,
        "booking.function_updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="event_function",
        entity_id=fn.id,
    )
    await db.commit()
    return await get_order(db, ctx, order.id, clashes)


async def delete_function(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, function_id: uuid.UUID
) -> schemas.OrderOut:
    order = await _order_for_write(db, ctx, order_id)
    fn = await db.scalar(
        select(EventFunction).where(EventFunction.id == function_id, EventFunction.order_id == order.id)
    )
    if fn is None:
        raise NotFoundError("Function not found.")
    count = await db.scalar(
        select(func.count()).select_from(EventFunction).where(EventFunction.order_id == order.id)
    )
    if (count or 0) <= 1:
        raise ConflictError("A booking needs at least one function.", code="last_function")
    await db.delete(fn)
    audit.record(
        db,
        "booking.function_deleted",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="event_function",
        entity_id=function_id,
    )
    await db.commit()
    return await get_order(db, ctx, order.id)


async def replace_contacts(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, data: schemas.ContactsReplace
) -> schemas.OrderOut:
    order = await _order_for_write(db, ctx, order_id)
    existing = await db.scalars(select(OrderContact).where(OrderContact.order_id == order.id))
    for contact in existing:
        await db.delete(contact)
    await db.flush()
    for i, c in enumerate(data.contacts):
        db.add(
            OrderContact(
                studio_id=ctx.studio_id,
                order_id=order.id,
                name=c.name,
                phone=c.phone,
                relation=c.relation,
                position=i,
            )
        )
    await db.commit()
    return await get_order(db, ctx, order.id)


# --- calendar --------------------------------------------------------------------------------


async def calendar(
    db: AsyncSession, ctx: StudioContext, start: date, end: date
) -> list[schemas.CalendarEntry]:
    _require_read(ctx)
    if end < start or end - start > timedelta(days=MAX_CALENDAR_DAYS):
        raise UnprocessableError(f"Choose a range of up to {MAX_CALENDAR_DAYS} days.", code="invalid_range")
    query = (
        select(EventFunction, Order.title, Client.full_name, Order.status)
        .join(Order, Order.id == EventFunction.order_id)
        .join(Client, Client.id == Order.client_id)
        .where(
            EventFunction.studio_id == ctx.studio_id,
            EventFunction.event_date.between(start, end),
            Order.status.not_in(CLOSED_STATUSES),
        )
        .order_by(EventFunction.event_date, EventFunction.start_time.nulls_last(), EventFunction.position)
    )
    if not _sees_all(ctx):
        query = query.where(EventFunction.id.in_(_assigned_function_ids(ctx)))
    rows = (await db.execute(query)).all()
    ids = [fn.id for fn, *_ in rows]
    crew: dict[uuid.UUID, list[str]] = defaultdict(list)
    staff: dict[uuid.UUID, list[str]] = defaultdict(list)
    if ids:
        for fn_id, name in await db.execute(
            select(FunctionCrew.function_id, CrewMember.name)
            .join(CrewMember, CrewMember.id == FunctionCrew.crew_member_id)
            .where(FunctionCrew.function_id.in_(ids))
            .order_by(CrewMember.name)
        ):
            crew[fn_id].append(name)
        for fn_id, full_name in await db.execute(
            select(FunctionStaff.function_id, User.full_name)
            .join(Membership, Membership.id == FunctionStaff.membership_id)
            .join(User, User.id == Membership.user_id)
            .where(FunctionStaff.function_id.in_(ids))
        ):
            staff[fn_id].append(full_name or "Team member")
    return [
        schemas.CalendarEntry(
            function_id=fn.id,
            order_id=fn.order_id,
            order_title=title,
            client_name=client_name,
            function_name=fn.name,
            event_date=fn.event_date,
            start_time=fn.start_time,
            end_time=fn.end_time,
            venue=fn.venue,
            crew=crew[fn.id],
            staff=staff[fn.id],
            tentative=status == OrderStatus.QUOTED or fn.date_tentative,
        )
        for fn, title, client_name, status in rows
    ]


# --- query to booked ------------------------------------------------------------------------


class _FunctionSlot:
    def __init__(self, fn: EventFunction) -> None:
        self.event_date = fn.event_date
        self.date_tentative = fn.date_tentative
        self.crew_ids = [link.crew_member_id for link in fn.crew_links]
        self.staff_ids = [link.membership_id for link in fn.staff_links]


async def confirm_order(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, data: schemas.ConfirmIn
) -> schemas.OrderOut:
    """The family said yes. Dates and crew may have been taken while they decided, so clashes
    are checked again; the advance can be recorded; the agreed quotation version is fixed."""
    order = await _order_for_write(db, ctx, order_id)
    if order.status != OrderStatus.QUOTED:
        raise ConflictError("Only a query can be marked booked.", code="not_a_query")
    functions = list(
        await db.scalars(
            select(EventFunction)
            .where(EventFunction.order_id == order.id)
            .options(selectinload(EventFunction.crew_links), selectinload(EventFunction.staff_links))
        )
    )
    clashes = await find_clashes(
        db,
        ctx.studio_id,
        [(_FunctionSlot(fn), fn.name) for fn in functions],
        exclude_order_id=order.id,
    )
    _raise_if_unacknowledged(clashes, data.acknowledge_clashes)
    if data.advance_paise > 0:
        await billing.record_payment(
            db,
            ctx,
            PaymentIn(
                order_id=order.id,
                amount_paise=data.advance_paise,
                method=data.advance_method,
                paid_on=datetime.now(UTC).date(),
                notes="Advance at booking",
            ),
            commit=False,
        )
    order.status = OrderStatus.CONFIRMED
    from app.features.billing import documents

    accepted = (
        await documents.accept_for_order(db, ctx, order.id) if ctx.can(Capability.BILLING_MANAGE) else None
    )
    await billing_auto.on_order_booked(db, ctx, order)
    audit.record(
        db,
        "booking.confirmed",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=order.id,
        data={"accepted_quotation_version": accepted, "advance_paise": data.advance_paise},
    )
    await db.commit()
    return await get_order(db, ctx, order.id, clashes)
