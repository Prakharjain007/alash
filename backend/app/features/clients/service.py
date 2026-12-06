import re
import uuid
from datetime import UTC, date, datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.pagination import Page, PageParams
from app.core.permissions import Capability
from app.core.region import region_of
from app.features.audit import service as audit
from app.features.bookings.models import EventFunction, Order
from app.features.clients import schemas
from app.features.clients.models import Client
from app.features.studios.dependencies import StudioContext

# 2 digits (state code), PAN (5 letters, 4 digits, 1 letter), entity number, "Z", check character.
GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


Stage = Literal["booked", "query", "cancelled", "none"]
_STAGES: dict[str, tuple[str, ...]] = {
    "booked": ("confirmed", "completed"),
    "query": ("quoted",),
    "cancelled": ("cancelled", "declined"),
}


def studio_today(ctx: StudioContext) -> date:
    try:
        return datetime.now(ZoneInfo(ctx.studio.timezone)).date()
    except Exception:  # an unknown zone name: fall back to the region's default
        return datetime.now(ZoneInfo(region_of(ctx.studio.country).default_timezone)).date()


def status_expr(today: date) -> ColumnElement[str]:
    """The client's status, computed in SQL so the list can filter on it."""
    ahead = (
        select(Order.id)
        .where(
            Order.client_id == Client.id,
            Order.status.in_(("quoted", "confirmed")),
            select(EventFunction.id)
            .where(
                EventFunction.order_id == Order.id,
                or_(EventFunction.event_date >= today, EventFunction.event_date.is_(None)),
            )
            .exists(),
        )
        .exists()
    )
    worked = (
        select(Order.id)
        .where(Order.client_id == Client.id, Order.status.in_(("confirmed", "completed")))
        .exists()
    )
    return case(
        (Client.lost_at.is_not(None), "lost"),
        (ahead, "booked"),
        (worked, "past"),
        else_="lead",
    )


def _check_tax_id(ctx: StudioContext, values: dict[str, Any]) -> None:
    gstin = values.get("gstin")
    if not gstin:
        if "gstin" in values:
            values["gstin"] = None
        return
    if region_of(ctx.studio.country).gst and not GSTIN_PATTERN.fullmatch(gstin):
        raise UnprocessableError(
            "Enter a valid 15-character GSTIN, like 27ABCDE1234F1Z5.",
            code="invalid_gstin",
            details={"field": "gstin"},
        )


async def list_clients(
    db: AsyncSession,
    ctx: StudioContext,
    page: PageParams,
    q: str | None,
    stage: Stage | None = None,
    status: schemas.ClientStatus | None = None,
) -> Page[schemas.ClientOut]:
    ctx.require(Capability.CLIENTS_READ)
    status_col = status_expr(studio_today(ctx)).label("status")
    query = select(Client, status_col).where(Client.studio_id == ctx.studio_id)
    if stage == "none":
        query = query.where(~select(Order.id).where(Order.client_id == Client.id).exists())
    elif stage:
        query = query.where(
            select(Order.id).where(Order.client_id == Client.id, Order.status.in_(_STAGES[stage])).exists()
        )
    if status:
        query = query.where(status_expr(studio_today(ctx)) == status)
    if q:
        pattern = f"%{_escape_like(q.strip())}%"
        query = query.where(
            or_(
                Client.full_name.ilike(pattern, escape="\\"),
                Client.phone.ilike(pattern, escape="\\"),
                Client.email.ilike(pattern, escape="\\"),
                Client.company.ilike(pattern, escape="\\"),
            )
        )
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = (
        await db.execute(query.order_by(Client.full_name, Client.id).limit(page.limit).offset(page.offset))
    ).all()
    clients = [(c, s) for c, s in rows]
    counts: dict[uuid.UUID, dict[str, int]] = {}
    if clients:
        found = await db.execute(
            select(Order.client_id, Order.status, func.count())
            .where(Order.client_id.in_([c.id for c, _ in clients]))
            .group_by(Order.client_id, Order.status)
        )
        for client_id, order_status, n in found:
            bucket = next((k for k, v in _STAGES.items() if order_status in v), None)
            if bucket:
                key = {"booked": "booked", "query": "queries", "cancelled": "closed"}[bucket]
                counts.setdefault(client_id, {}).setdefault(key, 0)
                counts[client_id][key] += n
    return Page(
        items=[
            schemas.ClientOut.model_validate(c).model_copy(update={**counts.get(c.id, {}), "status": s})
            for c, s in clients
        ],
        total=total or 0,
        limit=page.limit,
        offset=page.offset,
    )


async def get_client(db: AsyncSession, ctx: StudioContext, client_id: uuid.UUID) -> Client:
    ctx.require(Capability.CLIENTS_READ)
    client = await db.scalar(select(Client).where(Client.id == client_id, Client.studio_id == ctx.studio_id))
    if client is None:
        raise NotFoundError("Client not found.")
    return client


async def client_out(db: AsyncSession, ctx: StudioContext, client: Client) -> schemas.ClientOut:
    status = await db.scalar(select(status_expr(studio_today(ctx))).where(Client.id == client.id))
    return schemas.ClientOut.model_validate(client).model_copy(update={"status": status or "lead"})


async def create_client(
    db: AsyncSession, ctx: StudioContext, data: schemas.ClientCreate, *, commit: bool = True
) -> Client:
    ctx.require(Capability.CLIENTS_WRITE)
    values = data.model_dump(mode="json")
    _check_tax_id(ctx, values)
    client = Client(studio_id=ctx.studio_id, **values)
    db.add(client)
    await db.flush()
    audit.record(
        db,
        "client.created",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="client",
        entity_id=client.id,
    )
    if commit:
        await db.commit()
        await db.refresh(client)
    return client


async def update_client(
    db: AsyncSession, ctx: StudioContext, client_id: uuid.UUID, data: schemas.ClientUpdate
) -> Client:
    ctx.require(Capability.CLIENTS_WRITE)
    client = await get_client(db, ctx, client_id)
    values = data.model_dump(exclude_unset=True, mode="json")
    _check_tax_id(ctx, values)
    for field, value in values.items():
        if field == "full_name" and value is None:
            continue
        if field == "contacts" and value is None:
            value = []
        setattr(client, field, value)
    await db.commit()
    await db.refresh(client)
    return client


async def mark_lost(
    db: AsyncSession, ctx: StudioContext, client_id: uuid.UUID, data: schemas.LostIn
) -> Client:
    """The client went elsewhere. Their bookings stay as they are; the status shows Lost until cleared."""
    ctx.require(Capability.CLIENTS_WRITE)
    client = await get_client(db, ctx, client_id)
    client.lost_at = client.lost_at or datetime.now(UTC)
    client.lost_reason = data.reason or None
    audit.record(
        db,
        "client.marked_lost",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="client",
        entity_id=client.id,
    )
    await db.commit()
    await db.refresh(client)
    return client


async def clear_lost(db: AsyncSession, ctx: StudioContext, client_id: uuid.UUID) -> Client:
    ctx.require(Capability.CLIENTS_WRITE)
    client = await get_client(db, ctx, client_id)
    client.lost_at = None
    client.lost_reason = None
    audit.record(
        db,
        "client.lost_cleared",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="client",
        entity_id=client.id,
    )
    await db.commit()
    await db.refresh(client)
    return client


async def delete_client(db: AsyncSession, ctx: StudioContext, client_id: uuid.UUID) -> None:
    ctx.require(Capability.CLIENTS_WRITE)
    client = await get_client(db, ctx, client_id)
    if await db.scalar(select(Order.id).where(Order.client_id == client.id).limit(1)):
        raise ConflictError("This client has bookings and can't be deleted.", code="client_has_bookings")
    await db.delete(client)
    audit.record(
        db,
        "client.deleted",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="client",
        entity_id=client_id,
    )
    await db.commit()
