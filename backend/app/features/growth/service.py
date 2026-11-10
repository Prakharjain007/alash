"""Growth (PRD L, M): public portfolio with Enquire, portfolio QR, referral programme, and
per-event analytics (views, downloads, guests, WhatsApp deliveries)."""

import re
import secrets
import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit
from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError
from app.core.permissions import Capability
from app.features.bookings.models import Order
from app.features.faces.models import Guest, GuestMatch
from app.features.gallery.images import image_url
from app.features.gallery.models import Gallery, GalleryView, Pick, Selector
from app.features.media.models import Photo
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.integrations.storage import get_storage

_SLUG = re.compile(r"[^a-z0-9]+")


class PortfolioSettings(BaseModel):
    slug: Annotated[str, StringConstraints(pattern=r"^[a-z0-9](?:[a-z0-9-]{1,58}[a-z0-9])?$")] | None = None
    enabled: bool | None = None
    bio: Annotated[str, StringConstraints(max_length=1000)] | None = None


class PortfolioGallery(BaseModel):
    title: str
    cover_url: str | None


class PortfolioOut(BaseModel):
    slug: str | None
    enabled: bool
    bio: str | None
    url: str | None
    studio_name: str
    logo_url: str | None
    brand_color: str | None
    city: str | None
    phone: str | None
    email: str | None
    website: str | None
    instagram: str | None
    facebook: str | None
    youtube: str | None
    galleries: list[PortfolioGallery]


class ReferralOut(BaseModel):
    code: str
    link: str
    referred: int
    paying: int


class ViewerRow(BaseModel):
    when: datetime
    kind: str
    who: str
    count: int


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


def _suggest_slug(name: str) -> str:
    return _SLUG.sub("-", name.lower()).strip("-")[:50] or "studio"


async def portfolio_out(db: AsyncSession, studio: Studio) -> PortfolioOut:
    galleries = list(
        await db.scalars(
            select(Gallery)
            .where(
                Gallery.studio_id == studio.id,
                Gallery.featured.is_(True),
                Gallery.published.is_(True),
            )
            .limit(12)
        )
    )
    items = []
    for g in galleries:
        key = (
            await db.scalar(select(Photo.display_key).where(Photo.id == g.cover_photo_id))
            if g.cover_photo_id
            else None
        )
        items.append(PortfolioGallery(title=g.title, cover_url=image_url(key, watermark=studio.name)))
    base = get_settings().frontend_url
    return PortfolioOut(
        slug=studio.slug,
        enabled=studio.portfolio_enabled,
        bio=studio.portfolio_bio,
        url=f"{base}/p/{studio.slug}" if studio.slug else None,
        studio_name=studio.name,
        logo_url=get_storage().presign_download(studio.logo_key, 3600) if studio.logo_key else None,
        brand_color=studio.brand_color,
        city=studio.city,
        phone=studio.phone,
        email=studio.email,
        website=studio.website,
        instagram=studio.instagram,
        facebook=studio.facebook,
        youtube=studio.youtube,
        galleries=items,
    )


async def _ensure_slug(db: AsyncSession, ctx: StudioContext) -> None:
    if ctx.studio.slug is None:
        candidate = _suggest_slug(ctx.studio.name)
        while await db.scalar(select(Studio.id).where(Studio.slug == candidate)):
            candidate = f"{_suggest_slug(ctx.studio.name)[:44]}-{secrets.randbelow(9000) + 1000}"
        ctx.studio.slug = candidate
        await db.commit()


async def get_portfolio(db: AsyncSession, ctx: StudioContext) -> PortfolioOut:
    await _ensure_slug(db, ctx)
    return await portfolio_out(db, ctx.studio)


async def update_portfolio(db: AsyncSession, ctx: StudioContext, data: PortfolioSettings) -> PortfolioOut:
    ctx.require(Capability.STUDIO_MANAGE)
    await _ensure_slug(db, ctx)
    if data.slug and data.slug != ctx.studio.slug:
        if await db.scalar(select(Studio.id).where(Studio.slug == data.slug)):
            raise ConflictError("That address is taken. Try another.", code="slug_taken")
        ctx.studio.slug = data.slug
    if data.enabled is not None:
        ctx.studio.portfolio_enabled = data.enabled
    if data.bio is not None:
        ctx.studio.portfolio_bio = data.bio or None
    await db.commit()
    return await portfolio_out(db, ctx.studio)


async def published_studio(db: AsyncSession, slug: str) -> Studio:
    """The studio behind a public portfolio page, or 404 if it isn't published."""
    studio = await db.scalar(
        select(Studio).where(
            Studio.slug == slug.lower(),
            Studio.portfolio_enabled.is_(True),
            Studio.suspended_at.is_(None),
        )
    )
    if studio is None:
        raise NotFoundError("This portfolio isn't available.", code="portfolio_not_found")
    return studio


async def public_portfolio(db: AsyncSession, slug: str) -> PortfolioOut:
    return await portfolio_out(db, await published_studio(db, slug))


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


async def referral(db: AsyncSession, ctx: StudioContext) -> ReferralOut:
    if ctx.studio.referral_code is None:
        ctx.studio.referral_code = "".join(
            secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8)
        )
        await db.commit()
    from app.features.subscriptions.models import Subscription

    referred = await db.scalar(
        select(func.count()).select_from(Studio).where(Studio.referred_by_studio_id == ctx.studio_id)
    )
    paying = await db.scalar(
        select(func.count())
        .select_from(Studio)
        .join(Subscription, Subscription.studio_id == Studio.id)
        .where(Studio.referred_by_studio_id == ctx.studio_id, Subscription.status == "active")
    )
    return ReferralOut(
        code=ctx.studio.referral_code,
        link=f"{get_settings().frontend_url}/register?ref={ctx.studio.referral_code}",
        referred=int(referred or 0),
        paying=int(paying or 0),
    )


async def apply_referral(db: AsyncSession, studio: Studio, code: str | None) -> None:
    if not code:
        return
    referrer = await db.scalar(select(Studio).where(Studio.referral_code == code.upper()))
    if referrer and referrer.id != studio.id:
        studio.referred_by_studio_id = referrer.id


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
