"""Per-event analytics (views, downloads, guests, WhatsApp deliveries) and the studio behind a
guest page's Enquire button."""

import uuid
from datetime import datetime

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit
from app.core.errors import NotFoundError
from app.core.permissions import Capability
from app.features.bookings.models import Order
from app.features.faces.models import Guest, GuestMatch
from app.features.gallery.models import Gallery, GalleryView, Pick, Selector
from app.features.gallery.scoring import most_loved
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio


class ViewerRow(BaseModel):
    when: datetime
    kind: str
    who: str
    count: int


class LovedPhoto(BaseModel):
    """A photo the family and guests reacted to most (see gallery/scoring.py for the weights)."""

    photo_id: uuid.UUID
    filename: str
    score: int
    important: int
    selected: int
    comments: int
    downloads: int


class EventInsights(BaseModel):
    views: int
    unique_viewers: int
    downloads: int
    guests_joined: int
    guests_matched: int
    guests_delivered: int
    photos_delivered: int
    selectors_submitted: int
    selectors_total: int
    picks: int
    recent: list[ViewerRow]
    most_loved: list[LovedPhoto] = []


async def guest_page_studio(db: AsyncSession, guest_code: str) -> tuple[str, Studio]:
    """Gallery code and studio for an Enquire from the guest selfie page."""
    await rate_limit.guard_lookups("guest-code")
    row = (
        await db.execute(
            select(Gallery.code, Studio)
            .join(Studio, Studio.id == Gallery.studio_id)
            .where(Gallery.guest_code == guest_code)
        )
    ).one_or_none()
    if row is None:
        await rate_limit.count_miss("guest-code")
        raise NotFoundError("This event link isn't valid.")
    return row[0], row[1]


async def insights(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> EventInsights:
    ctx.require(Capability.MEDIA_MANAGE)
    if not await db.scalar(select(Order.id).where(Order.id == order_id, Order.studio_id == ctx.studio_id)):
        raise NotFoundError("Booking not found.")
    gallery = await db.scalar(select(Gallery).where(Gallery.order_id == order_id))
    if gallery is None:
        return EventInsights(
            views=0,
            unique_viewers=0,
            downloads=0,
            guests_joined=0,
            guests_matched=0,
            guests_delivered=0,
            photos_delivered=0,
            selectors_submitted=0,
            selectors_total=0,
            picks=0,
            recent=[],
        )
    totals = dict(
        (
            await db.execute(
                select(GalleryView.kind, func.coalesce(func.sum(GalleryView.count), 0))
                .where(GalleryView.gallery_id == gallery.id)
                .group_by(GalleryView.kind)
            )
        ).all()
    )
    unique = await db.scalar(
        select(func.count(func.distinct(GalleryView.actor_id))).where(
            GalleryView.gallery_id == gallery.id, GalleryView.kind == "view"
        )
    )
    guests = await db.scalar(select(func.count()).select_from(Guest).where(Guest.gallery_id == gallery.id))
    matched = await db.scalar(
        select(func.count())
        .select_from(Guest)
        .where(Guest.gallery_id == gallery.id, Guest.last_match_at.is_not(None))
    )
    delivered = await db.scalar(
        select(func.count())
        .select_from(Guest)
        .where(Guest.gallery_id == gallery.id, Guest.delivered_at.is_not(None))
    )
    photos_delivered = await db.scalar(
        select(func.count())
        .select_from(GuestMatch)
        .join(Guest, Guest.id == GuestMatch.guest_id)
        .where(
            Guest.gallery_id == gallery.id,
            Guest.delivered_at.is_not(None),
            GuestMatch.rejected.is_(False),
        )
    )
    selectors = list(await db.scalars(select(Selector).where(Selector.gallery_id == gallery.id)))
    picks = await db.scalar(
        select(func.count())
        .select_from(Pick)
        .where(
            Pick.selector_id.in_([s.id for s in selectors] or [uuid.uuid4()]),
            Pick.mark.is_not(None),
        )
    )
    recent = await db.scalars(
        select(GalleryView)
        .where(GalleryView.gallery_id == gallery.id)
        .order_by(GalleryView.created_at.desc())
        .limit(50)
    )
    return EventInsights(
        views=int(totals.get("view", 0)),
        unique_viewers=int(unique or 0),
        downloads=int(totals.get("download", 0)),
        guests_joined=int(guests or 0),
        guests_matched=int(matched or 0),
        guests_delivered=int(delivered or 0),
        photos_delivered=int(photos_delivered or 0),
        selectors_submitted=sum(1 for s in selectors if s.submitted_at),
        selectors_total=len(selectors),
        picks=int(picks or 0),
        most_loved=[LovedPhoto.model_validate(r) for r in await most_loved(db, gallery.id)],
        recent=[
            ViewerRow(
                when=v.created_at,
                kind=v.kind,
                who=v.actor_name or v.actor.capitalize(),
                count=v.count,
            )
            for v in recent
        ],
    )
