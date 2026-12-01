"""All galleries in one list (Weddings, Galleries): status tabs, counts, search and paging.

Status is worked out in SQL so tabs filter and page on the server:
expired (past its expiry) > not shared (not published) > selection done (the couple submitted,
or every chooser did) > in selection (choosers added, selection on) > shared."""

import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import ColumnElement, and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import PageParams, page_params
from app.core.permissions import Capability
from app.features.auth.dependencies import DbSession
from app.features.bookings.models import EventFunction, Order
from app.features.clients.models import Client
from app.features.gallery.models import Gallery, Selector
from app.features.media.models import Photo, PhotoStatus
from app.features.studios.dependencies import CurrentStudio, StudioContext

GalleryStatus = Literal["not_shared", "shared", "in_selection", "selection_done", "expired"]
STATUSES: tuple[GalleryStatus, ...] = ("not_shared", "shared", "in_selection", "selection_done", "expired")


class GalleryListItem(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    title: str
    booking_title: str
    client_name: str
    status: GalleryStatus
    photo_count: int
    selector_count: int
    submitted_count: int
    first_event_date: date | None
    selection_deadline: datetime | None
    expires_at: datetime
    created_at: datetime


class GalleryListPage(BaseModel):
    items: list[GalleryListItem]
    total: int
    limit: int
    offset: int
    counts: dict[GalleryStatus, int]


def _now() -> datetime:
    return datetime.now(UTC)


async def list_galleries(
    db: AsyncSession,
    ctx: StudioContext,
    *,
    status: GalleryStatus | None,
    q: str | None,
    page: PageParams,
    now: datetime | None = None,
) -> GalleryListPage:
    ctx.require(Capability.MEDIA_MANAGE)
    now = now or _now()
    selectors = (
        select(
            Selector.gallery_id,
            func.count().label("total"),
            func.count().filter(Selector.submitted_at.is_not(None)).label("submitted"),
            func.bool_or(and_(Selector.is_primary, Selector.submitted_at.is_not(None))).label("primary_done"),
        )
        .group_by(Selector.gallery_id)
        .subquery()
    )
    photos = (
        select(Photo.order_id, func.count().label("n"))
        .where(Photo.studio_id == ctx.studio_id, Photo.status == PhotoStatus.READY)
        .group_by(Photo.order_id)
        .subquery()
    )
    first_date = (
        select(EventFunction.order_id, func.min(EventFunction.event_date).label("d"))
        .where(EventFunction.studio_id == ctx.studio_id)
        .group_by(EventFunction.order_id)
        .subquery()
    )
    total_sel = func.coalesce(selectors.c.total, 0)
    submitted = func.coalesce(selectors.c.submitted, 0)
    status_expr: ColumnElement[str] = case(
        (Gallery.expires_at <= now, "expired"),
        (Gallery.published.is_(False), "not_shared"),
        (
            and_(total_sel > 0, or_(selectors.c.primary_done.is_(True), submitted >= total_sel)),
            "selection_done",
        ),
        (and_(total_sel > 0, Gallery.selection_enabled.is_(True)), "in_selection"),
        else_="shared",
    )
    base = (
        select(
            Gallery,
            Order.title,
            Client.full_name,
            status_expr.label("status"),
            func.coalesce(photos.c.n, 0),
            total_sel,
            submitted,
            first_date.c.d,
        )
        .join(Order, Order.id == Gallery.order_id)
        .join(Client, Client.id == Order.client_id)
        .outerjoin(selectors, selectors.c.gallery_id == Gallery.id)
        .outerjoin(photos, photos.c.order_id == Gallery.order_id)
        .outerjoin(first_date, first_date.c.order_id == Gallery.order_id)
        .where(Gallery.studio_id == ctx.studio_id)
    )
    text = " ".join((q or "").split())
    if text:
        pattern = "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        base = base.where(
            or_(
                Gallery.title.ilike(pattern, escape="\\"),
                Gallery.album_id.ilike(pattern, escape="\\"),
                Order.title.ilike(pattern, escape="\\"),
                Client.full_name.ilike(pattern, escape="\\"),
            )
        )
    counted = base.subquery()
    counts: dict[GalleryStatus, int] = dict.fromkeys(STATUSES, 0)
    for name, n in await db.execute(select(counted.c.status, func.count()).group_by(counted.c.status)):
        counts[name] = int(n)
    filtered = base.where(status_expr == status) if status else base
    total = counts[status] if status else sum(counts.values())
    rows = await db.execute(
        filtered.order_by(first_date.c.d.desc().nulls_last(), Gallery.created_at.desc())
        .limit(page.limit)
        .offset(page.offset)
    )
    items = [
        GalleryListItem(
            id=g.id,
            order_id=g.order_id,
            title=g.title,
            booking_title=booking,
            client_name=client,
            status=st,
            photo_count=int(n_photos),
            selector_count=int(n_sel),
            submitted_count=int(n_sub),
            first_event_date=first,
            selection_deadline=g.selection_deadline,
            expires_at=g.expires_at,
            created_at=g.created_at,
        )
        for g, booking, client, st, n_photos, n_sel, n_sub, first in rows
    ]
    return GalleryListPage(items=items, total=total, limit=page.limit, offset=page.offset, counts=counts)


router = APIRouter(tags=["gallery"])


@router.get("/galleries", response_model=GalleryListPage)
async def galleries(
    studio: CurrentStudio,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    status: GalleryStatus | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> GalleryListPage:
    return await list_galleries(db, studio, status=status, q=q, page=page)
