"""Shares: photos the studio ticked on its own disk, uploaded as web-size copies behind a link.

A share is its own workflow, apart from the booking album and selection (ADR 0017). Who may do
what: a share made from a booking follows that booking's photo access (assigned photographers
too); a standalone share needs MEDIA_MANAGE (owners and managers).
"""

import re
import secrets
import uuid
from datetime import UTC, date, datetime, time, timedelta
from pathlib import PurePath
from urllib.parse import urlsplit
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
    ServiceUnavailableError,
    UnauthorizedError,
    UnprocessableError,
)
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.bookings.models import Order
from app.features.gallery.images import SCREEN_EDGE, image_url
from app.features.media import drive as drive_sync
from app.features.media.models import (
    DriveConnection,
    DriveFolder,
    DriveStatus,
    DriveSync,
    Folder,
    Photo,
    PhotoStatus,
)
from app.features.notifications.service import notify
from app.features.shares import schemas
from app.features.shares.models import Share
from app.features.studios.branding import hides_slate
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio
from app.integrations import google_drive
from app.integrations.storage import Storage, get_storage, sniff_image
from app.jobs.queue import enqueue

log = structlog.get_logger(__name__)

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._\- ]+")

MAX_DAYS = 366
DRIVE_FOLDER_URL = "https://drive.google.com/drive/folders/"
# Web copies the browser makes: WebP, at most this big (checked when the upload is confirmed).
THUMB_MAX_BYTES = 1024 * 1024
DISPLAY_MAX_BYTES = 8 * 1024 * 1024
ORIGINAL_MAX_BYTES = 200 * 1024 * 1024
# Files other than photos (RAW, edits, video) go only to the studio's Drive, so they may be larger.
FILE_MAX_BYTES = 5 * 1024 * 1024 * 1024


def _is_file(photo: Photo) -> bool:
    """A share item kept in Drive only (no web copies): anything that isn't a web-viewable photo."""
    return photo.content_type not in schemas.WEB_IMAGE_TYPES


def _item_out(p: Photo) -> schemas.SharePhotoOut:
    return schemas.SharePhotoOut(
        id=p.id,
        filename=p.original_filename,
        status=p.status,
        size_bytes=p.size_bytes,
        thumb_url=image_url(p.thumb_key),
        kind="file" if _is_file(p) else "photo",
        content_type=p.content_type,
    )


async def _close_links(db: AsyncSession, photos: list[Photo]) -> None:
    """Turns off the Drive download links of a share's files (best effort: a disconnected Drive or a
    file already gone is fine). Photos never had one."""
    by_connection: dict[uuid.UUID, list[str]] = {}
    for p in photos:
        if _is_file(p) and p.drive_file_id and p.drive_connection_id:
            by_connection.setdefault(p.drive_connection_id, []).append(p.drive_file_id)
    for connection_id, file_ids in by_connection.items():
        found = await drive_sync.connection_by_id(db, connection_id)
        if found is None:
            continue
        try:
            async with google_drive.DriveClient(get_settings(), found[1]) as client:
                for file_id in file_ids:
                    await client.unshare(file_id)
        except (
            google_drive.DriveAuthError,
            google_drive.DriveQuotaError,
            google_drive.DriveTransientError,
        ) as exc:
            log.warning("share_unlink_failed", error=type(exc).__name__)


# How many times one request may move on to the next Drive when Google says one is full.
MAX_DRIVE_SWITCHES = 5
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


async def _outs(db: AsyncSession, shares: list[Share]) -> list[schemas.PhotoShareOut]:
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
    drive_urls = {
        uuid.UUID(key.removeprefix("share:")): DRIVE_FOLDER_URL + folder_id
        for key, folder_id in await db.execute(
            select(DriveFolder.key, DriveFolder.drive_folder_id)
            .where(
                DriveFolder.studio_id == shares[0].studio_id,
                DriveFolder.key.in_([f"share:{i}" for i in ids]),
            )
            # A share that moved to another Drive links to the newest folder.
            .order_by(DriveFolder.created_at)
        )
    }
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
            schemas.PhotoShareOut(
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
                drive_folder_url=drive_urls.get(s.id),
                cover_url=image_url(covers.get(s.id)),
                created_at=s.created_at,
            )
        )
    return out


async def list_shares(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID | None
) -> list[schemas.PhotoShareOut]:
    query = select(Share).where(Share.studio_id == ctx.studio_id)
    if order_id is not None:
        await _check_access(db, ctx, order_id)
        query = query.where(Share.order_id == order_id)
    else:
        ctx.require(Capability.MEDIA_MANAGE)
    shares = list(await db.scalars(query.order_by(Share.created_at.desc()).limit(500)))
    return await _outs(db, shares)


async def get_share(db: AsyncSession, ctx: StudioContext, share_id: uuid.UUID) -> schemas.PhotoShareDetail:
    share = await share_for_media(db, ctx, share_id)
    (base,) = await _outs(db, [share])
    photos = await db.scalars(
        select(Photo)
        .where(Photo.share_id == share.id, Photo.status != PhotoStatus.UPLOADING)
        .order_by(Photo.position)
    )
    return schemas.PhotoShareDetail(**base.model_dump(), photos=[_item_out(p) for p in photos])


async def create_share(
    db: AsyncSession, ctx: StudioContext, data: schemas.PhotoShareIn
) -> schemas.PhotoShareOut:
    await _check_access(db, ctx, data.order_id)
    order = await db.get(Order, data.order_id) if data.order_id else None
    if await drive_sync.resolve_connection(db, ctx.studio_id, order, None) is None:
        raise ConflictError(
            "Connect Google Drive first: a share saves its original photos there.",
            code="drive_not_connected",
        )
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
        data={
            "order_id": str(data.order_id) if data.order_id else None,
            "pin": bool(data.pin),
        },
    )
    await db.commit()
    await db.refresh(share)
    (out,) = await _outs(db, [share])
    return out


async def update_share(
    db: AsyncSession, ctx: StudioContext, share_id: uuid.UUID, data: schemas.PhotoShareUpdate
) -> schemas.PhotoShareOut:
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
    await get_storage().delete_prefix(web_prefix(share.studio_id, share.id))


async def delete_share(db: AsyncSession, ctx: StudioContext, share_id: uuid.UUID) -> None:
    share = await share_for_media(db, ctx, share_id)
    photos = list(await db.scalars(select(Photo).where(Photo.share_id == share.id)))
    await _delete_bytes(share, photos)
    await _close_links(db, photos)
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
    await _close_links(db, [photo])
    storage = get_storage()
    for key in (photo.thumb_key, photo.display_key):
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
            await _close_links(db, photos)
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
    files: list[schemas.PublicShareFile] | None = None
    if unlocked:
        files = [
            schemas.PublicShareFile(
                id=f.id,
                filename=f.original_filename,
                size_bytes=f.size_bytes,
                content_type=f.content_type,
                download_url=google_drive.download_link(f.drive_file_id),
            )
            for f in await db.scalars(
                select(Photo)
                .where(
                    Photo.share_id == share.id,
                    Photo.status == PhotoStatus.READY,
                    Photo.content_type.not_in(schemas.WEB_IMAGE_TYPES),
                    Photo.drive_file_id.is_not(None),
                )
                .order_by(Photo.position)
            )
            if f.drive_file_id
        ]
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
        white_label=await hides_slate(db, studio),
        expires_at=share.expires_at,
        needs_pin=share.pin_hash is not None and not unlocked,
        photos=photos,
        files=files,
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


# --- uploads: originals straight from the browser to Drive, web copies to R2 ----------------


def _origin() -> str:
    url = urlsplit(get_settings().frontend_url)
    return f"{url.scheme}://{url.netloc}"


def _drive_problem(exc: Exception) -> ConflictError:
    if isinstance(exc, google_drive.DriveAuthError):
        return ConflictError(
            "Google Drive access was revoked. Reconnect Drive in Settings.", code="drive_reconnect"
        )
    if isinstance(exc, google_drive.DriveStorageFullError):
        return ConflictError(
            "Your Google Drive is full. Free up space or connect another account.", code="drive_full"
        )
    if isinstance(exc, google_drive.DriveQuotaError):
        return ConflictError(
            "Google Drive is limiting uploads right now. Try again in a while.", code="drive_busy"
        )
    return ConflictError("Google Drive didn't answer. Try again.", code="drive_unavailable")


async def _open_share(db: AsyncSession, ctx: StudioContext, share_id: uuid.UUID) -> tuple[Share, Folder]:
    share = await share_for_media(db, ctx, share_id)
    if share.purged_at is not None or share.expires_at <= _now():
        raise ConflictError("This share has ended. Make a new one.", code="share_ended")
    folder = await db.scalar(select(Folder).where(Folder.share_id == share.id))
    assert folder is not None
    return share, folder


async def _open_upload_sessions(
    db: AsyncSession,
    ctx: StudioContext,
    share: Share,
    folder: Folder,
    conn: DriveConnection,
    token: str,
    data: schemas.ShareUploadsIn,
    have: set[tuple[str, int]],
    position: int,
    storage: Storage,
) -> tuple[list[schemas.ShareUploadTicket], list[str], list[str]]:
    """Photo rows plus a Drive upload session and two signed web-copy PUTs for each new file."""
    tickets: list[schemas.ShareUploadTicket] = []
    already: list[str] = []
    rejected: list[str] = []
    async with google_drive.DriveClient(get_settings(), token) as client:
        parent = await drive_sync.ensure_share_folder(client, conn, share.id, share.title)
        for file in data.files:
            name = _SAFE_NAME.sub("_", PurePath(file.filename).name)[:255] or "file"
            limit = ORIGINAL_MAX_BYTES if file.is_photo else FILE_MAX_BYTES
            if file.size_bytes > limit:
                size = f"{limit // (1024 * 1024)} MB" if limit < 1024**3 else f"{limit // 1024**3} GB"
                rejected.append(f"{file.filename}: larger than {size}")
                continue
            if (name, file.size_bytes) in have:
                already.append(file.filename)
                continue
            photo = Photo(
                studio_id=ctx.studio_id,
                share_id=share.id,
                folder_id=folder.id,
                original_filename=name,
                content_type=file.content_type,
                size_bytes=file.size_bytes,
                status=PhotoStatus.UPLOADING,
                faces_status="off",
                drive_status=DriveSync.PENDING,
                drive_connection_id=conn.id,
                position=position,
                uploaded_by=ctx.user.id,
            )
            position += 1
            db.add(photo)
            await db.flush()
            session = await client.start_upload(
                name=name,
                parent=parent,
                content_type=file.content_type,
                size=file.size_bytes,
                origin=_origin(),
            )
            thumb = display = None
            if file.is_photo:
                base = web_prefix(share.studio_id, share.id) + photo.id.hex
                t = storage.presign_upload(f"{base}/t.webp", "image/webp", THUMB_MAX_BYTES)
                d = storage.presign_upload(f"{base}/d.webp", "image/webp", DISPLAY_MAX_BYTES)
                thumb = schemas.SignedPut(url=t.url, headers=t.headers)
                display = schemas.SignedPut(url=d.url, headers=d.headers)
            tickets.append(
                schemas.ShareUploadTicket(
                    photo_id=photo.id, filename=name, drive_upload_url=session, thumb=thumb, display=display
                )
            )
    return tickets, already, rejected


async def start_uploads(
    db: AsyncSession, ctx: StudioContext, share_id: uuid.UUID, data: schemas.ShareUploadsIn
) -> schemas.ShareUploadsOut:
    """For each file: a Drive upload session for the original (in `Shares/<title>`) and signed
    PUTs for the two web copies the browser made. The original never touches our storage."""
    share, folder = await _open_share(db, ctx, share_id)
    from app.features.subscriptions.service import require_active

    await require_active(db, ctx.studio)
    order = await db.get(Order, share.order_id) if share.order_id else None
    found = await drive_sync.resolve_connection(db, ctx.studio_id, order, folder)
    if found is None:
        raise ConflictError(
            "Connect Google Drive first: a share saves its original photos there.",
            code="drive_not_connected",
        )
    conn, token = found
    if not drive_sync.has_room(conn) and ctx.studio.drive_spillover:
        # The share's Drive is known to be full: start on the next one with room instead.
        nxt = await drive_sync.next_with_room(db, ctx.studio_id, conn.id)
        switched = await drive_sync.connection_by_id(db, nxt.id if nxt else None)
        if switched is not None:
            conn, token = switched
            folder.drive_connection_id = conn.id
    have = {
        (name, size)
        for name, size in await db.execute(
            select(Photo.original_filename, Photo.size_bytes).where(
                Photo.share_id == share.id,
                Photo.status.in_((PhotoStatus.READY, PhotoStatus.PROCESSING)),
            )
        )
    }
    position = int(
        await db.scalar(
            select(func.coalesce(func.max(Photo.position), -1) + 1).where(Photo.folder_id == folder.id)
        )
        or 0
    )
    storage = get_storage()
    for _attempt in range(MAX_DRIVE_SWITCHES + 1):
        try:
            tickets, already, rejected = await _open_upload_sessions(
                db, ctx, share, folder, conn, token, data, have, position, storage
            )
            break
        except google_drive.DriveStorageFullError as exc:
            # Google says this Drive is full: mark it and carry on in the next Drive with room.
            await db.rollback()
            for row in (conn, folder, share, ctx.studio, ctx.user):
                await db.refresh(row)
            conn.full_since = conn.full_since or _now()
            nxt = (
                await drive_sync.next_with_room(db, ctx.studio_id, conn.id)
                if ctx.studio.drive_spillover
                else None
            )
            switched = await drive_sync.connection_by_id(db, nxt.id if nxt else None)
            if switched is None:
                await db.commit()
                raise _drive_problem(exc) from exc
            full_email = conn.google_email
            conn, token = switched
            folder.drive_connection_id = conn.id
            notify(
                db,
                ctx.studio_id,
                "drive_switched",
                f"{share.title} continues on {conn.google_email or 'your next Drive'}",
                f"{full_email or 'A Google Drive'} is full, so this share's originals now go to "
                f"{conn.google_email or 'your next Drive'}.",
                link=f"/shares/{share.id}",
            )
            await db.commit()
        except (
            google_drive.DriveAuthError,
            google_drive.DriveQuotaError,
            google_drive.DriveTransientError,
        ) as exc:
            await db.rollback()
            if isinstance(exc, google_drive.DriveAuthError):
                conn.status, conn.last_error = (
                    DriveStatus.ERROR,
                    "Google Drive access was revoked. Reconnect Drive.",
                )
                await db.commit()
            raise _drive_problem(exc) from exc
    else:
        raise ConflictError(
            "Every connected Google Drive is full. Free up space or connect another account.",
            code="drive_full",
        )
    await db.commit()
    return schemas.ShareUploadsOut(tickets=tickets, already_there=already, rejected=rejected)


async def _is_webp(key: str, max_bytes: int) -> bool:
    storage = get_storage()
    info = await storage.head(key)
    if info is None or info.size > max_bytes:
        return False
    return sniff_image(await storage.read_prefix(key, 32)) == "image/webp"


async def complete_upload(
    db: AsyncSession,
    ctx: StudioContext,
    share_id: uuid.UUID,
    photo_id: uuid.UUID,
    data: schemas.ShareUploadDone,
) -> schemas.SharePhotoOut:
    """Checks with Google that the original arrived in the share's folder at the right size, then
    shows it on the link. Web copies the browser couldn't make are made here from the original."""
    share = await share_for_media(db, ctx, share_id)
    photo = await db.scalar(
        select(Photo).where(Photo.id == photo_id, Photo.share_id == share.id).with_for_update()
    )
    if photo is None:
        raise NotFoundError("Photo not found.")
    if photo.status == PhotoStatus.UPLOADING:
        found = await drive_sync.connection_by_id(db, photo.drive_connection_id)
        folder_id = await db.scalar(
            select(DriveFolder.drive_folder_id).where(
                DriveFolder.connection_id == photo.drive_connection_id,
                DriveFolder.key == f"share:{share.id}",
            )
        )
        if found is None or folder_id is None:
            raise ConflictError(
                "Google Drive was disconnected. Reconnect it and upload again.", code="drive_reconnect"
            )
        try:
            async with google_drive.DriveClient(get_settings(), found[1]) as client:
                meta = await client.file_meta(data.drive_file_id)
        except google_drive.DriveAuthError as exc:
            raise _drive_problem(exc) from exc
        except google_drive.DriveNotFoundError as exc:
            raise UnprocessableError(
                "Google Drive doesn't have this file. Upload it again.", code="upload_incomplete"
            ) from exc
        except (google_drive.DriveQuotaError, google_drive.DriveTransientError) as exc:
            raise _no_answer() from exc  # the file may well be there: ask again, don't send it again
        if not _arrived(meta, folder_id, photo.size_bytes):
            raise UnprocessableError(
                "Google Drive doesn't have this file. Upload it again.", code="upload_incomplete"
            )
        try:
            await finish_upload(db, photo, data.drive_file_id, width=data.width, height=data.height)
        except google_drive.DriveAuthError as exc:
            raise _drive_problem(exc) from exc
        except (google_drive.DriveQuotaError, google_drive.DriveTransientError) as exc:
            raise _no_answer() from exc
        await db.refresh(photo)
    return _item_out(photo)


def _no_answer() -> ServiceUnavailableError:
    return ServiceUnavailableError("Google Drive didn't answer. Trying again.", code="drive_unavailable")


async def finish_upload(
    db: AsyncSession,
    photo: Photo,
    drive_file_id: str,
    *,
    width: int | None = None,
    height: int | None = None,
) -> None:
    """The original is in Drive, checked. A file is ready to download; a photo is ready once its web
    copies are there: the browser's (with their size), or ones made from the original."""
    assert photo.share_id is not None
    ready = True
    if _is_file(photo):
        found = await drive_sync.connection_by_id(db, photo.drive_connection_id)
        if found is None:
            raise google_drive.DriveAuthError("disconnected")
        async with google_drive.DriveClient(get_settings(), found[1]) as client:
            # Only the share page (after its PIN) gives this link out; it closes at expiry.
            await client.share_by_link(drive_file_id)
    else:
        base = web_prefix(photo.studio_id, photo.share_id) + photo.id.hex
        thumb_key, display_key = f"{base}/t.webp", f"{base}/d.webp"
        ready = bool(
            width
            and height
            and await _is_webp(thumb_key, THUMB_MAX_BYTES)
            and await _is_webp(display_key, DISPLAY_MAX_BYTES)
        )
        if ready:
            photo.thumb_key, photo.display_key = thumb_key, display_key
            photo.width, photo.height = width, height
    photo.drive_file_id = drive_file_id
    photo.drive_status = DriveSync.DONE
    photo.status = PhotoStatus.READY if ready else PhotoStatus.PROCESSING
    await db.commit()
    if not ready:
        await enqueue("media.process_photo", lock=f"process:{photo.id}", photo_id=str(photo.id))


def _arrived(meta: dict[str, object], folder_id: str, size: int) -> bool:
    """Drive has the file, in the share's folder, at the size the browser said."""
    parents = meta.get("parents")
    return (
        not meta.get("trashed")
        and isinstance(parents, list)
        and folder_id in parents
        and str(meta.get("size")) == str(size)
    )
