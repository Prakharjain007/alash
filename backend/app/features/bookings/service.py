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

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.pagination import Page, PageParams
from app.core.permissions import Capability, Role
from app.features.audit import service as audit
from app.features.auth.models import User
from app.features.billing import auto as billing_auto
from app.features.billing import service as billing
from app.features.billing.models import Payment
from app.features.billing.schemas import PaymentIn
from app.features.bookings import schemas
from app.features.bookings.models import (
    CLOSED_STATUSES,
    EventFunction,
    FunctionCrew,
    FunctionStaff,
    Order,
    OrderContact,
    OrderEditor,
    OrderStatus,
)
from app.features.clients.models import Client
from app.features.clients.service import studio_today
from app.features.crew.models import CrewMember
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Membership, MembershipStatus, Studio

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


def editor_order_ids(ctx: StudioContext):  # type: ignore[no-untyped-def]
    """Bookings this member edits (given access without being on a function)."""
    return select(OrderEditor.order_id).where(OrderEditor.membership_id == ctx.membership.id)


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
) -> dict[uuid.UUID, int | None]:
    """Checks the crew and team belong to this studio; returns each crew member's daily rate."""
    rates: dict[uuid.UUID, int | None] = {}
    if crew_ids:
        rows = await db.execute(
            select(CrewMember.id, CrewMember.daily_rate_paise).where(
                CrewMember.id.in_(crew_ids),
                CrewMember.studio_id == ctx.studio_id,
                CrewMember.is_active.is_(True),
            )
        )
        rates = {crew_id: rate for crew_id, rate in rows}
        if set(rates) != crew_ids:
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
    return rates


async def _own_package(
    db: AsyncSession, ctx: StudioContext, package_id: uuid.UUID | None
) -> uuid.UUID | None:
    """A package id from the client must be one of this studio's packages."""
    if package_id is None:
        return None
    from app.features.packages.service import get_package

    return (await get_package(db, ctx, package_id)).id


def _new_crew_link(
    ctx: StudioContext,
    crew_id: uuid.UUID,
    detail: schemas.CrewAssignmentIn | None,
    rates: dict[uuid.UUID, int | None],
) -> FunctionCrew:
    """A new assignment: its fee is the crew member's daily rate unless one was given."""
    fee = rates.get(crew_id)
    if detail is not None and "fee_paise" in detail.model_fields_set and ctx.can(Capability.FINANCE_READ):
        fee = detail.fee_paise
    return FunctionCrew(
        crew_member_id=crew_id,
        studio_id=ctx.studio_id,
        fee_paise=fee,
        brief=detail.brief if detail is not None else None,
    )


def _apply_crew_detail(ctx: StudioContext, link: FunctionCrew, detail: schemas.CrewAssignmentIn) -> None:
    """Fields given for an existing assignment replace what it had; others stay."""
    if "fee_paise" in detail.model_fields_set and ctx.can(Capability.FINANCE_READ):
        link.fee_paise = detail.fee_paise
    if "brief" in detail.model_fields_set:
        link.brief = detail.brief or None


def _new_function(
    ctx: StudioContext,
    data: schemas.FunctionIn,
    position: int,
    rates: dict[uuid.UUID, int | None],
) -> EventFunction:
    fn = EventFunction(
        studio_id=ctx.studio_id,
        name=data.name,
        event_date=data.event_date,
        date_tentative=data.date_tentative and data.event_date is not None,
        start_time=data.start_time,
        end_time=data.end_time,
        venue=data.venue,
        map_url=data.map_url,
        notes=data.notes,
        position=position,
    )
    details = {d.crew_member_id: d for d in data.crew_details}
    fn.crew_links = [_new_crew_link(ctx, c, details.get(c), rates) for c in data.crew_ids]
    fn.staff_links = [FunctionStaff(membership_id=s, studio_id=ctx.studio_id) for s in data.staff_ids]
    return fn


# --- read ------------------------------------------------------------------------------------


def _to_out(
    ctx: StudioContext,
    order: Order,
    warnings: list[schemas.Clash] | None = None,
    visible_function_ids: set[uuid.UUID] | None = None,
    paid_paise: int = 0,
    overdue: tuple[int, date | None] = (0, None),
) -> schemas.OrderOut:
    finance = ctx.can(Capability.FINANCE_READ)
    contact_details = ctx.can(Capability.CLIENTS_READ)
    overdue_paise = _overdue_amount(order, paid_paise, overdue[0])
    functions = [
        schemas.FunctionOut(
            id=f.id,
            name=f.name,
            event_date=f.event_date,
            date_tentative=f.date_tentative,
            start_time=f.start_time,
            end_time=f.end_time,
            venue=f.venue,
            map_url=f.map_url,
            notes=f.notes,
            crew=[
                schemas.CrewRef(
                    id=link.crew_member.id,
                    name=link.crew_member.name,
                    role=link.crew_member.role,
                    phone=link.crew_member.phone,
                    fee_paise=link.fee_paise if finance else None,
                    brief=link.brief,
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
        number=order.number,
        title=order.title,
        bride_name=order.bride_name,
        groom_name=order.groom_name,
        client=schemas.ClientRef(
            id=order.client.id,
            full_name=order.client.full_name,
            phone=order.client.phone if contact_details else None,
            email=order.client.email if contact_details else None,
            city=order.client.city if contact_details else None,
            address=order.client.address if contact_details else None,
        ),
        package_name=order.package_name,
        couple_phone=order.couple_phone if contact_details else None,
        couple_phone_2=order.couple_phone_2 if contact_details else None,
        package_id=order.package_id,
        total_amount_paise=order.total_amount_paise if finance else None,
        paid_paise=paid_paise if finance else None,
        balance_paise=order.total_amount_paise - paid_paise if finance else None,
        overdue_paise=overdue_paise if finance else None,
        overdue_since=overdue[1] if finance and overdue_paise else None,
        status=OrderStatus(order.status),
        notes=order.notes,
        dispatch_on=order.dispatch_on,
        deliver_by=order.deliver_by,
        dispatch_note=order.dispatch_note,
        contacts=[
            schemas.ContactOut(id=c.id, name=c.name, phone=c.phone, relation=c.relation)
            for c in order.contacts
        ],
        functions=functions,
        created_at=order.created_at,
        warnings=warnings or [],
        # Staff who see only their own functions get no hints about the rest of the booking.
        missing=(
            missing_details(order, solo_mode=ctx.studio.solo_mode) if visible_function_ids is None else []
        ),
    )


def _overdue_amount(order: Order, paid_paise: int, overdue_paise: int) -> int:
    # A payment recorded on the booking but not on an invoice still lowers what is owed.
    if order.status in (OrderStatus.CANCELLED, OrderStatus.DECLINED):
        return 0
    return max(0, min(overdue_paise, order.total_amount_paise - paid_paise))


def _names(functions: list[EventFunction]) -> str:
    names = [f.name for f in functions]
    return ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")


def missing_details(
    order: Order, *, solo_mode: bool, functions: list[EventFunction] | None = None
) -> list[schemas.MissingDetail]:
    """Gaps in an open booking worth a gentle reminder after a save. They never block a save:
    a query is often saved before its dates, venue or crew are known."""
    if order.status not in (OrderStatus.QUOTED, OrderStatus.CONFIRMED):
        return []
    hints: list[schemas.MissingDetail] = []
    functions = order.functions if functions is None else functions
    undated = [f for f in functions if f.event_date is None]
    if undated:
        n = len(undated)
        hints.append(
            schemas.MissingDetail(
                key="no_date",
                message=f"{n} function{' has' if n == 1 else 's have'} no date",
                function_ids=[f.id for f in undated],
            )
        )
    no_venue = [f for f in functions if not f.venue]
    if no_venue:
        hints.append(
            schemas.MissingDetail(
                key="no_venue",
                message=f"No venue for {_names(no_venue)}",
                function_ids=[f.id for f in no_venue],
            )
        )
    # A one-person studio shoots everything itself, so an empty crew is expected there.
    if not solo_mode:
        no_crew = [f for f in functions if not f.crew_links and not f.staff_links]
        if no_crew:
            hints.append(
                schemas.MissingDetail(
                    key="no_crew",
                    message=f"No crew on {_names(no_crew)}",
                    function_ids=[f.id for f in no_crew],
                )
            )
    if not order.contacts:
        hints.append(schemas.MissingDetail(key="no_contact", message="No point of contact for the day"))
    return hints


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
    if await db.scalar(
        select(OrderEditor.order_id).where(
            OrderEditor.order_id == order.id, OrderEditor.membership_id == ctx.membership.id
        )
    ):
        return order, {f.id for f in order.functions}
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
    overdue: tuple[int, date | None] = (0, None)
    if ctx.can(Capability.FINANCE_READ):
        overdue = await billing.overdue_for_order(db, ctx.studio_id, order.id, studio_today(ctx))
    return _to_out(ctx, order, warnings, visible, paid, overdue)


def _escape_like(term: str) -> str:
    return term.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _filtered(  # type: ignore[no-untyped-def]
    ctx: StudioContext,
    query,
    *,
    status: OrderStatus | None,
    q: str | None,
    date_from: date | None,
    date_to: date | None,
    client_id: uuid.UUID | None,
    crew_id: uuid.UUID | None,
):
    """The bookings list's filters, applied to a query over Order joined to Client."""
    query = query.where(Order.studio_id == ctx.studio_id)
    if not _sees_all(ctx):
        query = query.where(
            Order.id.in_(
                select(EventFunction.order_id).where(EventFunction.id.in_(_assigned_function_ids(ctx)))
            )
            | Order.id.in_(editor_order_ids(ctx))
        )
    if status is not None:
        query = query.where(Order.status == status)
    if client_id is not None:
        query = query.where(Order.client_id == client_id)
    if q:
        pattern = f"%{_escape_like(q)}%"
        query = query.where(
            or_(
                Order.title.ilike(pattern, escape="\\"),
                Order.number.ilike(pattern, escape="\\"),
                Order.bride_name.ilike(pattern, escape="\\"),
                Order.groom_name.ilike(pattern, escape="\\"),
                Client.full_name.ilike(pattern, escape="\\"),
            )
        )
    in_range = select(EventFunction.order_id).where(EventFunction.studio_id == ctx.studio_id)
    if date_from:
        in_range = in_range.where(EventFunction.event_date >= date_from)
    if date_to:
        in_range = in_range.where(EventFunction.event_date <= date_to)
    if crew_id is not None:
        # "What is Rahul shooting this month?": his functions, within the dates when given.
        in_range = in_range.join(FunctionCrew, FunctionCrew.function_id == EventFunction.id).where(
            FunctionCrew.crew_member_id == crew_id
        )
    if date_from or date_to or crew_id is not None:
        query = query.where(Order.id.in_(in_range))
    return query


async def booking_totals(
    db: AsyncSession,
    ctx: StudioContext,
    *,
    status: OrderStatus | None,
    q: str | None,
    date_from: date | None,
    date_to: date | None,
    client_id: uuid.UUID | None = None,
    crew_id: uuid.UUID | None = None,
) -> schemas.BookingTotals:
    """Count and money for the bookings the list shows. Unless the list is filtered to one stage,
    cancelled and declined bookings are counted but left out of the money."""
    _require_read(ctx)
    ids = _filtered(
        ctx,
        select(Order.id, Order.status, Order.total_amount_paise).join(Client, Client.id == Order.client_id),
        status=status,
        q=q,
        date_from=date_from,
        date_to=date_to,
        client_id=client_id,
        crew_id=crew_id,
    ).subquery()
    count = await db.scalar(select(func.count()).select_from(ids)) or 0
    if not ctx.can(Capability.FINANCE_READ):
        return schemas.BookingTotals(
            count=count, total_amount_paise=None, received_paise=None, balance_paise=None
        )
    money = select(ids.c.id, ids.c.total_amount_paise)
    if status is None:
        money = money.where(ids.c.status.not_in(CLOSED_STATUSES))
    counted = money.subquery()
    total = await db.scalar(select(func.coalesce(func.sum(counted.c.total_amount_paise), 0))) or 0
    received = (
        await db.scalar(
            select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                Payment.order_id.in_(select(counted.c.id)), Payment.voided_at.is_(None)
            )
        )
        or 0
    )
    return schemas.BookingTotals(
        count=count,
        total_amount_paise=int(total),
        received_paise=int(received),
        balance_paise=int(total) - int(received),
    )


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
    crew_id: uuid.UUID | None = None,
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
            Order.number,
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
    )
    query = _filtered(
        ctx,
        query,
        status=status,
        q=q,
        date_from=date_from,
        date_to=date_to,
        client_id=client_id,
        crew_id=crew_id,
    )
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
            number=r.number,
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


def format_number(prefix: str, n: int) -> str:
    return f"{prefix}{n:04d}"


async def _next_number(db: AsyncSession, studio_id: uuid.UUID) -> str:
    """Takes the studio's next booking number. The counter row is locked by the update, so two
    bookings saved at once never share a number; numbers already used (after the studio changed
    its prefix or counter) are skipped."""
    while True:
        prefix, n = (
            await db.execute(
                update(Studio)
                .where(Studio.id == studio_id)
                .values(booking_next_number=Studio.booking_next_number + 1)
                .returning(Studio.booking_prefix, Studio.booking_next_number - 1)
                .execution_options(synchronize_session=False)
            )
        ).one()
        number = format_number(prefix, n)
        taken = await db.scalar(select(Order.id).where(Order.studio_id == studio_id, Order.number == number))
        if taken is None:
            return number


async def get_numbering(db: AsyncSession, ctx: StudioContext) -> schemas.NumberingOut:
    _require_read(ctx)
    studio = await db.get_one(Studio, ctx.studio_id, populate_existing=True)
    return schemas.NumberingOut(
        prefix=studio.booking_prefix,
        next_number=studio.booking_next_number,
        preview=format_number(studio.booking_prefix, studio.booking_next_number),
    )


async def update_numbering(
    db: AsyncSession, ctx: StudioContext, data: schemas.NumberingIn
) -> schemas.NumberingOut:
    """The studio's booking prefix and next number. Bookings already numbered keep their numbers."""
    ctx.require(Capability.STUDIO_MANAGE)
    studio = await db.get_one(Studio, ctx.studio_id, with_for_update=True, populate_existing=True)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("prefix") is not None:
        studio.booking_prefix = changes["prefix"]
    if changes.get("next_number") is not None:
        studio.booking_next_number = changes["next_number"]
    audit.record(
        db,
        "studio.booking_numbering_updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="studio",
        entity_id=ctx.studio_id,
        data={"prefix": studio.booking_prefix, "next_number": studio.booking_next_number},
    )
    await db.commit()
    return await get_numbering(db, ctx)


async def create_order(
    db: AsyncSession,
    ctx: StudioContext,
    data: schemas.OrderCreate,
    *,
    commit: bool = True,
    skip_invoice: bool = False,
) -> schemas.OrderOut:
    """`skip_invoice` is for a spreadsheet import of past bookings: no automatic invoice is made."""
    ctx.require(Capability.BOOKINGS_WRITE)
    await _validate_client(db, ctx, data.client_id)
    rates = await _validate_people(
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
        number=await _next_number(db, ctx.studio_id),
        title=data.title or "",  # the schema fills an empty title from the couple's names
        bride_name=data.bride_name,
        groom_name=data.groom_name,
        package_name=data.package_name,
        couple_phone=data.couple_phone,
        couple_phone_2=data.couple_phone_2,
        package_id=await _own_package(db, ctx, data.package_id),
        total_amount_paise=data.total_amount_paise,
        notes=data.notes,
        status=data.status,
        created_by=ctx.user.id,
    )
    order.functions = [_new_function(ctx, f, i, rates) for i, f in enumerate(data.functions)]
    order.contacts = [
        OrderContact(studio_id=ctx.studio_id, name=c.name, phone=c.phone, relation=c.relation, position=i)
        for i, c in enumerate(data.contacts)
    ]
    db.add(order)
    # A client marked lost who books after all is no longer lost.
    client = await db.get_one(Client, data.client_id)
    if client.lost_at is not None:
        client.lost_at = None
        client.lost_reason = None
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
    if order.status == OrderStatus.CONFIRMED and not skip_invoice:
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
    if commit:
        await db.commit()
    else:
        await db.flush()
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
    rates = await _validate_people(db, ctx, set(data.crew_ids), set(data.staff_ids))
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
    fn = _new_function(ctx, data, int(position or 0), rates)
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
    changes = data.model_dump(
        exclude_unset=True, exclude={"crew_ids", "crew_details", "staff_ids", "acknowledge_clashes"}
    )
    details = {d.crew_member_id: d for d in data.crew_details or []}
    current_crew = [link.crew_member_id for link in fn.crew_links]
    crew_ids = list(
        dict.fromkeys([*(data.crew_ids if data.crew_ids is not None else current_crew), *details])
    )
    crew_changed = data.crew_ids is not None or bool(details)
    staff_ids = (
        list(dict.fromkeys(data.staff_ids))
        if data.staff_ids is not None
        else [link.membership_id for link in fn.staff_links]
    )
    added_crew = set(crew_ids) - set(current_crew)
    rates = await _validate_people(db, ctx, added_crew | set(data.crew_ids or []), set(data.staff_ids or []))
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
    if crew_changed:
        keep = set(crew_ids)
        kept = [link for link in fn.crew_links if link.crew_member_id in keep]
        for link in kept:
            if link.crew_member_id in details:
                _apply_crew_detail(ctx, link, details[link.crew_member_id])
        fn.crew_links = kept + [
            _new_crew_link(ctx, c, details.get(c), rates) for c in crew_ids if c not in set(current_crew)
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


async def update_crew_assignment(
    db: AsyncSession,
    ctx: StudioContext,
    order_id: uuid.UUID,
    function_id: uuid.UUID,
    crew_id: uuid.UUID,
    data: schemas.CrewAssignmentUpdate,
) -> schemas.OrderOut:
    """One crew member's fee or brief on one function. Changing the fee needs finance access."""
    order = await _order_for_write(db, ctx, order_id)
    link = await db.scalar(
        select(FunctionCrew)
        .join(EventFunction, EventFunction.id == FunctionCrew.function_id)
        .where(
            FunctionCrew.function_id == function_id,
            FunctionCrew.crew_member_id == crew_id,
            EventFunction.order_id == order.id,
            FunctionCrew.studio_id == ctx.studio_id,
        )
    )
    if link is None:
        raise NotFoundError("This crew member isn't on that function.")
    if "fee_paise" in data.model_fields_set:
        ctx.require(Capability.FINANCE_READ)
        link.fee_paise = data.fee_paise
    if "brief" in data.model_fields_set:
        link.brief = data.brief or None
    audit.record(
        db,
        "booking.crew_assignment_updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="event_function",
        entity_id=function_id,
        data={"crew_member_id": str(crew_id), "fields": sorted(data.model_fields_set)},
    )
    await db.commit()
    return await get_order(db, ctx, order.id)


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
    crew_ids: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    staff: dict[uuid.UUID, list[str]] = defaultdict(list)
    if ids:
        for fn_id, crew_id, name in await db.execute(
            select(FunctionCrew.function_id, CrewMember.id, CrewMember.name)
            .join(CrewMember, CrewMember.id == FunctionCrew.crew_member_id)
            .where(FunctionCrew.function_id.in_(ids))
            .order_by(CrewMember.name)
        ):
            crew[fn_id].append(name)
            crew_ids[fn_id].append(crew_id)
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
            crew_ids=crew_ids[fn.id],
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


# --- editors: post-production access to one booking ------------------------------------------------


async def get_editors(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> list[uuid.UUID]:
    if not _sees_all(ctx):
        raise ForbiddenError()
    await _order_for_write_check(db, ctx, order_id)
    return list(await db.scalars(select(OrderEditor.membership_id).where(OrderEditor.order_id == order_id)))


async def _order_for_write_check(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> Order:
    order = await db.scalar(select(Order).where(Order.id == order_id, Order.studio_id == ctx.studio_id))
    if order is None:
        raise NotFoundError("Booking not found.")
    return order


async def set_editors(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, membership_ids: list[uuid.UUID]
) -> list[uuid.UUID]:
    """Who may open this booking's photos and gallery to edit, without seeing other bookings."""
    ctx.require(Capability.BOOKINGS_WRITE)
    if not _sees_all(ctx):
        raise ForbiddenError()
    order = await _order_for_write_check(db, ctx, order_id)
    wanted = list(dict.fromkeys(membership_ids))
    found = set(
        await db.scalars(
            select(Membership.id).where(
                Membership.id.in_(wanted),
                Membership.studio_id == ctx.studio_id,
                Membership.status == MembershipStatus.ACTIVE,
            )
        )
    )
    if len(found) != len(wanted):
        raise UnprocessableError("Team member not found.", code="invalid_staff")
    await db.execute(delete(OrderEditor).where(OrderEditor.order_id == order.id))
    for mid in wanted:
        db.add(OrderEditor(order_id=order.id, membership_id=mid, studio_id=ctx.studio_id))
    audit.record(
        db,
        "booking.editors_set",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=order.id,
        data={"editors": len(wanted)},
    )
    await db.commit()
    return wanted
