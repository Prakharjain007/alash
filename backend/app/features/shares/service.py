"""Shares: photos the studio ticked on its own disk, uploaded as web-size copies behind a link.

A share is its own workflow, apart from the booking album and selection (ADR 0017). Who may do
what: a share made from a booking follows that booking's photo access (assigned photographers
too); a standalone share needs MEDIA_MANAGE (owners and managers).
"""

import secrets
import uuid
from datetime import UTC, date, datetime, time, timedelta
from pathlib import PurePath
from zoneinfo import ZoneInfo

import structlog
from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import rate_limit, security
from app.core.config import get_settings
from app.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    RateLimitedError,
    UnauthorizedError,
    UnprocessableError,
)
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.bookings.models import Order
from app.features.gallery.images import SCREEN_EDGE, image_url
from app.features.media.models import Folder, Photo, PhotoStatus
from app.features.shares import schemas
from app.features.shares.models import Share
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.integrations.storage import get_storage

log = structlog.get_logger(__name__)

MAX_DAYS = 366
WRONG_LIMIT = 30  # wrong PINs per share per hour, from every address together
WRONG_WINDOW = 3600


def _now() -> datetime:
    return datetime.now(UTC)


def web_prefix(studio_id: uuid.UUID, share_id: uuid.UUID) -> str:
    """Where a share's web copies live; deleting the prefix deletes them all."""
    return f"studios/{studio_id}/web/s{share_id.hex}/"


def _zone(studio: Studio) -> ZoneInfo:
    try:
        return ZoneInfo(studio.timezone)
    except Exception:
        return ZoneInfo("UTC")


def _expiry(ctx: StudioContext, day: date) -> datetime:
    """The link works to the end of `day` in the studio's time zone."""
    zone = _zone(ctx.studio)
    today = datetime.now(zone).date()
    if day < today:
        raise UnprocessableError("Choose today or a later date.", code="past_date")
    if day > today + timedelta(days=MAX_DAYS):
        raise UnprocessableError("A share link can last up to a year.", code="expiry_too_far")
    return datetime.combine(day + timedelta(days=1), time.min, tzinfo=zone).astimezone(UTC)


async def _check_access(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID | None) -> None:
    from app.features.media.service import order_for_media

    if order_id is None:
        ctx.require(Capability.MEDIA_MANAGE)
    else:
        await order_for_media(db, ctx, order_id, write=False)


async def share_for_media(db: AsyncSession, ctx: StudioContext, share_id: uuid.UUID) -> Share:
    """The studio's share, if this member may work with it (used by uploads too)."""
    share = await db.scalar(select(Share).where(Share.id == share_id, Share.studio_id == ctx.studio_id))
    if share is None:
        raise NotFoundError("Share not found.")
    await _check_access(db, ctx, share.order_id)
    return share


def _link(share: Share) -> str:
    return f"{get_settings().frontend_url.rstrip('/')}/share/{share.code}"


async def _outs(db: AsyncSession, shares: list[Share]) -> list[schemas.ShareOut]:
    if not shares:
        return []
    ids = [s.id for s in shares]
    folders = {f.share_id: f.id for f in await db.scalars(select(Folder).where(Folder.share_id.in_(ids)))}
    counts = {
        share_id: (total, ready)
        for share_id, total, ready in await db.execute(
            select(
                Photo.share_id,
                func.count().filter(Photo.status != PhotoStatus.UPLOADING),
                func.count().filter(Photo.status == PhotoStatus.READY),
            )
            .where(Photo.share_id.in_(ids))
            .group_by(Photo.share_id)
        )
    }
    has_thumb = (Photo.share_id.in_(ids)) & Photo.thumb_key.is_not(None)
    first = (
        select(Photo.share_id, func.min(Photo.position).label("position"))
        .where(has_thumb)
        .group_by(Photo.share_id)
        .subquery()
    )
    covers: dict[uuid.UUID, str] = {}
    for share_id, key in await db.execute(
        select(Photo.share_id, Photo.thumb_key)
        .join(first, (first.c.share_id == Photo.share_id) & (first.c.position == Photo.position))
        .where(has_thumb)
    ):
        if share_id is not None and key is not None:
            covers.setdefault(share_id, key)
    order_ids = {s.order_id for s in shares if s.order_id}
    titles = (
        {o.id: o.title for o in await db.scalars(select(Order).where(Order.id.in_(order_ids)))}
        if order_ids
        else {}
    )
    now = _now()
    out = []
    for s in shares:
        total, ready = counts.get(s.id, (0, 0))
        out.append(
            schemas.ShareOut(
                id=s.id,
                title=s.title,
                message=s.message,
                order_id=s.order_id,
                order_title=titles.get(s.order_id) if s.order_id else None,
                folder_id=folders[s.id],
                link=_link(s),
                has_pin=s.pin_hash is not None,
                expires_at=s.expires_at,
                expired=s.expires_at <= now or s.purged_at is not None,
                photo_count=total,
                ready_count=ready,
                cover_url=image_url(covers.get(s.id)),
                created_at=s.created_at,
            )
        )
    return out


async def list_shares(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID | None
) -> list[schemas.ShareOut]:
    query = select(Share).where(Share.studio_id == ctx.studio_id)
    if order_id is not None:
        await _check_access(db, ctx, order_id)
        query = query.where(Share.order_id == order_id)
    else:
        ctx.require(Capability.MEDIA_MANAGE)
    shares = list(await db.scalars(query.order_by(Share.created_at.desc()).limit(500)))
    return await _outs(db, shares)


async def get_share(db: AsyncSession, ctx: StudioContext, share_id: uuid.UUID) -> schemas.ShareDetail:
    share = await share_for_media(db, ctx, share_id)
    (base,) = await _outs(db, [share])
    photos = await db.scalars(
        select(Photo)
        .where(Photo.share_id == share.id, Photo.status != PhotoStatus.UPLOADING)
        .order_by(Photo.position)
    )
    return schemas.ShareDetail(
        **base.model_dump(),
        photos=[
            schemas.SharePhotoOut(
                id=p.id,
                filename=p.original_filename,
                status=p.status,
                size_bytes=p.size_bytes,
                thumb_url=image_url(p.thumb_key),
            )
            for p in photos
        ],
    )


async def create_share(db: AsyncSession, ctx: StudioContext, data: schemas.ShareIn) -> schemas.ShareOut:
    await _check_access(db, ctx, data.order_id)
    share = Share(
        studio_id=ctx.studio_id,
        order_id=data.order_id,
        title=data.title,
        message=data.message or None,
        code=secrets.token_urlsafe(12),
        pin_hash=security.hash_password(data.pin) if data.pin else None,
        expires_at=_expiry(ctx, data.expires_on),
        created_by=ctx.user.id,
    )
    db.add(share)
    await db.flush()
    db.add(Folder(studio_id=ctx.studio_id, share_id=share.id, name=data.title, hidden=True))
    audit.record(
        db,
        "share.created",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="share",
        entity_id=share.id,
        data={"order_id": str(data.order_id) if data.order_id else None, "pin": bool(data.pin)},
    )
    await db.commit()
    await db.refresh(share)
    (out,) = await _outs(db, [share])
    return out


async def update_share(
    db: AsyncSession, ctx: StudioContext, share_id: uuid.UUID, data: schemas.ShareUpdate
) -> schemas.ShareOut:
    share = await share_for_media(db, ctx, share_id)
    if share.purged_at is not None:
        raise ConflictError(
            "This share has ended and its photos are gone. Make a new one.", code="share_ended"
        )
    if data.title is not None:
        share.title = data.title
    if data.message is not None:
        share.message = data.message or None
    if data.expires_on is not None:
        share.expires_at = _expiry(ctx, data.expires_on)
    if data.remove_pin:
        share.pin_hash = None
    elif data.pin:
        share.pin_hash = security.hash_password(data.pin)
    audit.record(
        db,
        "share.updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="share",
        entity_id=share.id,
        data=data.model_dump(mode="json", exclude={"pin"}, exclude_unset=True),
    )
    await db.commit()
    await db.refresh(share)
    (out,) = await _outs(db, [share])
    return out


async def _delete_bytes(share: Share, photos: list[Photo]) -> None:
    storage = get_storage()
    await storage.delete_prefix(web_prefix(share.studio_id, share.id))
    for p in photos:
        if p.staging_key:
            await storage.delete(p.staging_key)


async def delete_share(db: AsyncSession, ctx: StudioContext, share_id: uuid.UUID) -> None:
    share = await share_for_media(db, ctx, share_id)
    photos = list(await db.scalars(select(Photo).where(Photo.share_id == share.id)))
    await _delete_bytes(share, photos)
    audit.record(
        db,
        "share.deleted",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="share",
        entity_id=share.id,
        data={"title": share.title, "photos": len(photos)},
    )
    await db.delete(share)  # its folder and photo rows go with it (ON DELETE CASCADE)
    await db.commit()


async def remove_photo(
    db: AsyncSession, ctx: StudioContext, share_id: uuid.UUID, photo_id: uuid.UUID
) -> None:
    share = await share_for_media(db, ctx, share_id)
    photo = await db.scalar(select(Photo).where(Photo.id == photo_id, Photo.share_id == share.id))
    if photo is None:
        raise NotFoundError("Photo not found.")
    storage = get_storage()
    for key in (photo.thumb_key, photo.display_key, photo.staging_key):
        if key:
            await storage.delete(key)
    await db.delete(photo)
    await db.commit()


async def expire_shares(now: datetime | None = None) -> int:
    """Hourly: shares past their date lose their web copies and photo rows; the share stays listed."""
    from app.database.session import session_factory

    now = now or _now()
    count = 0
    async with session_factory()() as db:
        due = list(
            await db.scalars(
                select(Share).where(Share.expires_at < now, Share.purged_at.is_(None)).limit(200)
            )
        )
        for share in due:
            photos = list(await db.scalars(select(Photo).where(Photo.share_id == share.id)))
            await _delete_bytes(share, photos)
            for p in photos:
                await db.delete(p)
            share.purged_at = now
            count += 1
        await db.commit()
    return count


# --- public link ---------------------------------------------------------------------------


async def _public(db: AsyncSession, code: str) -> Share:
    await rate_limit.guard_lookups("share")
    share = await db.scalar(select(Share).where(Share.code == code)) if len(code) <= 24 else None
    if share is None:
        await rate_limit.count_miss("share")
        raise NotFoundError("This link isn't right. Ask the studio for a new one.", code="share_not_found")
    if share.expires_at <= _now() or share.purged_at is not None:
        raise ForbiddenError("This share has ended. Ask the studio to send it again.", code="share_expired")
    return share


async def _public_out(db: AsyncSession, share: Share, *, unlocked: bool) -> schemas.PublicShare:
    studio = await db.get_one(Studio, share.studio_id)
    photos: list[schemas.PublicSharePhoto] | None = None
    if unlocked:
        rows = await db.scalars(
            select(Photo)
            .where(
                Photo.share_id == share.id,
                Photo.status == PhotoStatus.READY,
                Photo.display_key.is_not(None),
                Photo.thumb_key.is_not(None),
            )
            .order_by(Photo.position)
        )
        photos = []
        for p in rows:
            assert p.thumb_key and p.display_key
            name = f"{PurePath(p.original_filename).stem or 'photo'}.webp"
            photos.append(
                schemas.PublicSharePhoto(
                    id=p.id,
                    width=p.width,
                    height=p.height,
                    thumb_url=image_url(p.thumb_key) or "",
                    view_url=image_url(p.display_key, width=SCREEN_EDGE) or "",
                    download_url=image_url(p.display_key, download=name) or "",
                )
            )
    return schemas.PublicShare(
        title=share.title,
        message=share.message,
        studio_name=studio.name,
        studio_logo_url=get_storage().presign_download(studio.logo_key, 3600) if studio.logo_key else None,
        expires_at=share.expires_at,
        needs_pin=share.pin_hash is not None and not unlocked,
        photos=photos,
    )


async def public_share(db: AsyncSession, code: str) -> schemas.PublicShare:
    share = await _public(db, code)
    return await _public_out(db, share, unlocked=share.pin_hash is None)


async def open_share(
    db: AsyncSession, code: str, request: Request, data: schemas.OpenShareIn
) -> schemas.PublicShare:
    share = await _public(db, code)
    await rate_limit.hit(f"share:{share.id}:{rate_limit.client_ip(request)}", limit=20, window_seconds=900)
    if share.pin_hash is not None:
        wrong_key = f"share-wrong:{share.id}"
        if await rate_limit.count(wrong_key, window_seconds=WRONG_WINDOW) >= WRONG_LIMIT:
            raise RateLimitedError(retry_after_seconds=WRONG_WINDOW)
        if not security.verify_password(share.pin_hash, data.pin):
            await rate_limit.hit(wrong_key, limit=1_000_000, window_seconds=WRONG_WINDOW)
            raise UnauthorizedError("That PIN isn't right.", code="wrong_pin")
    return await _public_out(db, share, unlocked=True)
