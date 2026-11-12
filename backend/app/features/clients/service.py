import uuid
from typing import Literal

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.core.pagination import Page, PageParams
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.bookings.models import Order
from app.features.clients import schemas
from app.features.clients.models import Client
from app.features.studios.dependencies import StudioContext


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


Stage = Literal["booked", "query", "cancelled", "none"]
_STAGES: dict[str, tuple[str, ...]] = {
    "booked": ("confirmed", "completed"),
    "query": ("quoted",),
    "cancelled": ("cancelled", "declined"),
}


async def list_clients(
    db: AsyncSession, ctx: StudioContext, page: PageParams, q: str | None, stage: Stage | None = None
) -> Page[schemas.ClientOut]:
    ctx.require(Capability.CLIENTS_READ)
    from app.features.bookings.models import Order

    query = select(Client).where(Client.studio_id == ctx.studio_id)
    if stage == "none":
        query = query.where(~select(Order.id).where(Order.client_id == Client.id).exists())
    elif stage:
        query = query.where(
            select(Order.id).where(Order.client_id == Client.id, Order.status.in_(_STAGES[stage])).exists()
        )
    if q:
        pattern = f"%{_escape_like(q.strip())}%"
        query = query.where(
            or_(
                Client.full_name.ilike(pattern, escape="\\"),
                Client.phone.ilike(pattern, escape="\\"),
                Client.email.ilike(pattern, escape="\\"),
            )
        )
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = await db.scalars(query.order_by(Client.full_name, Client.id).limit(page.limit).offset(page.offset))
    clients = list(rows)
    counts: dict[uuid.UUID, dict[str, int]] = {}
    if clients:
        found = await db.execute(
            select(Order.client_id, Order.status, func.count())
            .where(Order.client_id.in_([c.id for c in clients]))
            .group_by(Order.client_id, Order.status)
        )
        for client_id, status, n in found:
            bucket = next((k for k, v in _STAGES.items() if status in v), None)
            if bucket:
                key = {"booked": "booked", "query": "queries", "cancelled": "closed"}[bucket]
                counts.setdefault(client_id, {}).setdefault(key, 0)
                counts[client_id][key] += n
    return Page(
        items=[schemas.ClientOut.model_validate(c).model_copy(update=counts.get(c.id, {})) for c in clients],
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


async def create_client(db: AsyncSession, ctx: StudioContext, data: schemas.ClientCreate) -> Client:
    ctx.require(Capability.CLIENTS_WRITE)
    client = Client(studio_id=ctx.studio_id, **data.model_dump(mode="json"))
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
    await db.commit()
    await db.refresh(client)
    return client


async def update_client(
    db: AsyncSession, ctx: StudioContext, client_id: uuid.UUID, data: schemas.ClientUpdate
) -> Client:
    ctx.require(Capability.CLIENTS_WRITE)
    client = await get_client(db, ctx, client_id)
    for field, value in data.model_dump(exclude_unset=True, mode="json").items():
        if field == "full_name" and value is None:
            continue
        setattr(client, field, value)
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
