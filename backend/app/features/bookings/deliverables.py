"""Deliverables tracker: the agreed album, film, teaser, reels and prints as work items with an owner,
a due date, a status and notes. The studio chooses which ones the family can follow in the gallery
(status, due date and a note written for them; the internal note never leaves the studio).
"""

import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Literal

from fastapi import Request
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import Date, ForeignKey, SmallInteger, String, Text, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.permissions import Capability
from app.database.base import Base, Timestamps, UUIDPrimaryKey
from app.features.audit import service as audit
from app.features.auth.models import User
from app.features.bookings.models import Order
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Membership, MembershipStatus

MAX_PER_BOOKING = 20
Status = Literal["not_started", "editing", "client_review", "changes", "ready", "delivered"]
STATUS_LABEL: dict[str, str] = {
    "not_started": "Not started",
    "editing": "Being edited",
    "client_review": "Waiting for your review",
    "changes": "Making your changes",
    "ready": "Ready",
    "delivered": "Delivered",
}


class Deliverable(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "deliverables"

    studio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studios.id", ondelete="CASCADE"), index=True)
    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(16), default="not_started")
    assignee_membership_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("memberships.id", ondelete="SET NULL")
    )
    due_on: Mapped[date | None] = mapped_column(Date)
    link: Mapped[str | None] = mapped_column(String(500))  # where it can be seen (film link, album proof)
    internal_note: Mapped[str | None] = mapped_column(Text)
    client_note: Mapped[str | None] = mapped_column(Text)
    client_visible: Mapped[bool] = mapped_column(default=True)
    position: Mapped[int] = mapped_column(SmallInteger, default=0)
    delivered_at: Mapped[datetime | None]


Text500 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class DeliverableIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    status: Status = "not_started"
    assignee_membership_id: uuid.UUID | None = None
    due_on: date | None = None
    link: (
        Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^https?://", max_length=500)] | None
    ) = None
    internal_note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    client_note: Text500 | None = None
    client_visible: bool = True


class DeliverableOut(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    order_title: str
    order_number: str
    name: str
    status: Status
    assignee_membership_id: uuid.UUID | None
    assignee_name: str | None
    due_on: date | None
    late: bool = Field(description="Past its due date and not ready or delivered")
    link: str | None
    internal_note: str | None
    client_note: str | None
    client_visible: bool
    delivered_at: datetime | None
    updated_at: datetime


class PublicDeliverable(BaseModel):
    name: str
    status: Status
    status_label: str
    due_on: date | None
    note: str | None
    link: str | None


def _today(ctx: StudioContext) -> date:
    """The studio's own date: a deliverable due yesterday in India is late even while UTC is still on it."""
    from app.features.clients.service import studio_today

    return studio_today(ctx)


def _late(d: Deliverable, today: date) -> bool:
    return bool(d.due_on and d.due_on < today and d.status not in ("ready", "delivered"))


async def _outs(db: AsyncSession, rows: list[Deliverable], today: date) -> list[DeliverableOut]:
    orders = (
        {
            oid: (title, number)
            for oid, title, number in await db.execute(
                select(Order.id, Order.title, Order.number).where(Order.id.in_({d.order_id for d in rows}))
            )
        }
        if rows
        else {}
    )
    member_ids = {d.assignee_membership_id for d in rows if d.assignee_membership_id}
    names = (
        {
            mid: name
            for mid, name in await db.execute(
                select(Membership.id, User.full_name)
                .join(User, User.id == Membership.user_id)
                .where(Membership.id.in_(member_ids))
            )
        }
        if member_ids
        else {}
    )
    return [
        DeliverableOut(
            id=d.id,
            order_id=d.order_id,
            order_title=orders.get(d.order_id, ("", ""))[0],
            order_number=orders.get(d.order_id, ("", ""))[1],
            name=d.name,
            status=d.status,
            assignee_membership_id=d.assignee_membership_id,
            assignee_name=names.get(d.assignee_membership_id) if d.assignee_membership_id else None,
            due_on=d.due_on,
            late=_late(d, today),
            link=d.link,
            internal_note=d.internal_note,
            client_note=d.client_note,
            client_visible=d.client_visible,
            delivered_at=d.delivered_at,
            updated_at=d.updated_at,
        )
        for d in rows
    ]


def _can_see_all(ctx: StudioContext) -> bool:
    return ctx.can(Capability.BOOKINGS_READ_ALL)


async def _order(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> Order:
    order = await db.scalar(select(Order).where(Order.id == order_id, Order.studio_id == ctx.studio_id))
    if order is None:
        raise NotFoundError("Booking not found.")
    return order


async def _check_assignee(db: AsyncSession, ctx: StudioContext, mid: uuid.UUID | None) -> None:
    if mid and not await db.scalar(
        select(Membership.id).where(
            Membership.id == mid,
            Membership.studio_id == ctx.studio_id,
            Membership.status == MembershipStatus.ACTIVE,
        )
    ):
        raise UnprocessableError("Team member not found.", code="invalid_staff")


async def list_for_order(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> list[DeliverableOut]:
    await _order(db, ctx, order_id)
    query = select(Deliverable).where(
        Deliverable.order_id == order_id, Deliverable.studio_id == ctx.studio_id
    )
    if not _can_see_all(ctx):
        query = query.where(Deliverable.assignee_membership_id == ctx.membership.id)
    return await _outs(
        db,
        list(await db.scalars(query.order_by(Deliverable.position, Deliverable.created_at))),
        _today(ctx),
    )


async def board(
    db: AsyncSession,
    ctx: StudioContext,
    *,
    mine: bool = False,
    include_delivered: bool = False,
    limit: int = 1000,
) -> list[DeliverableOut]:
    """Every booking's deliverables in one list: late first, then by due date."""
    query = select(Deliverable).where(Deliverable.studio_id == ctx.studio_id)
    if mine or not _can_see_all(ctx):
        query = query.where(Deliverable.assignee_membership_id == ctx.membership.id)
    if not include_delivered:
        query = query.where(Deliverable.status != "delivered")
    rows = list(await db.scalars(query.order_by(Deliverable.due_on.asc().nulls_last()).limit(limit)))
    outs = await _outs(db, rows, _today(ctx))
    return sorted(outs, key=lambda d: (not d.late, d.due_on or date.max))


def _apply(d: Deliverable, data: DeliverableIn) -> None:
    for field in (
        "name",
        "assignee_membership_id",
        "due_on",
        "link",
        "internal_note",
        "client_note",
        "client_visible",
    ):
        setattr(d, field, getattr(data, field) or (False if field == "client_visible" else None))
    d.name = data.name
    if data.status != d.status:
        d.delivered_at = datetime.now(UTC) if data.status == "delivered" else None
    d.status = data.status


async def add(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, data: DeliverableIn
) -> list[DeliverableOut]:
    ctx.require(Capability.BOOKINGS_WRITE)
    if not _can_see_all(ctx):
        raise ForbiddenError()
    order = await _order(db, ctx, order_id)
    await _check_assignee(db, ctx, data.assignee_membership_id)
    count = await db.scalar(select(func.count()).where(Deliverable.order_id == order.id)) or 0
    if count >= MAX_PER_BOOKING:
        raise ConflictError(
            f"A booking holds up to {MAX_PER_BOOKING} deliverables.", code="too_many_deliverables"
        )
    d = Deliverable(studio_id=ctx.studio_id, order_id=order.id, position=count)
    d.status = "not_started"
    _apply(d, data)
    db.add(d)
    audit.record(
        db,
        "deliverable.added",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=order.id,
    )
    await db.commit()
    return await list_for_order(db, ctx, order.id)


async def update(
    db: AsyncSession, ctx: StudioContext, deliverable_id: uuid.UUID, data: DeliverableIn
) -> DeliverableOut:
    """Owners and managers change anything; the person it's assigned to updates its status, link and notes."""
    d = await db.scalar(
        select(Deliverable).where(Deliverable.id == deliverable_id, Deliverable.studio_id == ctx.studio_id)
    )
    if d is None:
        raise NotFoundError("Deliverable not found.")
    full = ctx.can(Capability.BOOKINGS_WRITE) and _can_see_all(ctx)
    if not full:
        if d.assignee_membership_id != ctx.membership.id:
            raise NotFoundError("Deliverable not found.")
        # The assignee keeps the name, owner, due date and visibility as the studio set them.
        data = data.model_copy(
            update={
                "name": d.name,
                "assignee_membership_id": d.assignee_membership_id,
                "due_on": d.due_on,
                "client_visible": d.client_visible,
            }
        )
    await _check_assignee(db, ctx, data.assignee_membership_id)
    _apply(d, data)
    audit.record(
        db,
        "deliverable.updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="order",
        entity_id=d.order_id,
        data={"status": d.status},
    )
    await db.commit()
    await db.refresh(d)
    return (await _outs(db, [d], _today(ctx)))[0]


async def remove(db: AsyncSession, ctx: StudioContext, deliverable_id: uuid.UUID) -> None:
    ctx.require(Capability.BOOKINGS_WRITE)
    if not _can_see_all(ctx):
        raise ForbiddenError()
    d = await db.scalar(
        select(Deliverable).where(Deliverable.id == deliverable_id, Deliverable.studio_id == ctx.studio_id)
    )
    if d is None:
        raise NotFoundError("Deliverable not found.")
    await db.delete(d)
    await db.commit()


async def from_quotation(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> list[DeliverableOut]:
    """Adds the booking's agreed (or latest) quotation's deliverables that aren't tracked yet."""
    from app.features.billing.models import Quotation, QuotationVersion

    ctx.require(Capability.BOOKINGS_WRITE)
    if not _can_see_all(ctx):
        raise ForbiddenError()
    order = await _order(db, ctx, order_id)
    quote = await db.scalar(select(Quotation).where(Quotation.order_id == order.id).limit(1))
    if quote is None:
        raise UnprocessableError("This booking has no quotation yet.", code="no_quotation")
    version = quote.accepted_version or quote.client_accepted_version
    vq = select(QuotationVersion).where(QuotationVersion.quotation_id == quote.id)
    vq = (
        vq.where(QuotationVersion.version == version)
        if version
        else vq.order_by(QuotationVersion.version.desc())
    )
    v = await db.scalar(vq.limit(1))
    content = (v.content if v is not None else None) or {}
    names = [str(x.get("name", "")).strip() for x in content.get("deliverables", []) if isinstance(x, dict)]
    have = {
        n.lower() for n in await db.scalars(select(Deliverable.name).where(Deliverable.order_id == order.id))
    }
    count = len(have)
    for name in names:
        if name and name.lower() not in have and count < MAX_PER_BOOKING:
            db.add(Deliverable(studio_id=ctx.studio_id, order_id=order.id, name=name[:120], position=count))
            have.add(name.lower())
            count += 1
    await db.commit()
    return await list_for_order(db, ctx, order.id)


async def public_list(db: AsyncSession, code: str, request: Request) -> list[PublicDeliverable]:
    """For the family in the gallery: the deliverables the studio chose to show, without internal notes."""
    from app.features.gallery import public

    access = await public.load(db, code, request)
    public._require_access(access)
    if access.selector is None:
        return []
    rows = await db.scalars(
        select(Deliverable)
        .where(Deliverable.order_id == access.gallery.order_id, Deliverable.client_visible.is_(True))
        .order_by(Deliverable.position, Deliverable.created_at)
    )
    return [
        PublicDeliverable(
            name=d.name,
            status=d.status,
            status_label=STATUS_LABEL[d.status],
            due_on=d.due_on,
            note=d.client_note,
            link=d.link if d.status in ("client_review", "ready", "delivered") else None,
        )
        for d in rows
    ]
