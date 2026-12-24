"""Booking photo uploads, straight from the studio's browser to the studio's Google Drive.

The original never passes through our servers or storage:

1. `start_uploads` opens a resumable Drive upload session for each file, in the booking's
   function folder, on the right Drive: the folder's or booking's choice, else the studio's
   order. A Drive that is full, revoked, at Google's daily limit or not answering is skipped
   for the next one (fixes 1-3 of docs/research/direct-to-drive-uploads-plan.md); a file
   already in the folder (same name and size) is not sent again (fix 4).
2. The browser sends the bytes to Google in 64 MB chunks, resuming after any break, and puts
   the two web copies it made (2048 px and 400 px WebP) to signed storage URLs.
3. `complete_upload` checks with Google that the file is in the folder, whole (size, and MD5
   when the browser sent one), then the processing job finishes the photo and the face scan
   reads the original back from Drive.

When Google refuses mid-file (the Drive filled up, the session ended, the MD5 didn't match),
the browser calls `restart_upload` for a fresh session, on the next Drive if this one is full,
and sends the file again from the start.
"""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError, ConflictError, ServiceUnavailableError, UnprocessableError
from app.features.bookings.models import Order
from app.features.media import drive as drive_sync
from app.features.media import schemas
from app.features.media.models import (
    DRIVE_ORDER,
    DriveConnection,
    DriveFolder,
    DriveStatus,
    DriveSync,
    Folder,
    Photo,
    PhotoStatus,
)
from app.features.media.service import _SAFE_NAME, _classify, _folder, _uploading_photo, photo_out
from app.features.notifications.service import alert_once
from app.features.studios.dependencies import StudioContext
from app.integrations import google_drive
from app.integrations.storage import get_storage, sniff_image
from app.jobs.queue import enqueue

log = structlog.get_logger(__name__)

# Google needs chunks in multiples of 256 KiB. 64 MB sends almost any photo in one request.
# A dropped connection doesn't cost the chunk: Google keeps what arrived (scripts/drive_upload_bench.py).
CHUNK_BYTES = 64 * 1024 * 1024
THUMB_MAX_BYTES = 1024 * 1024
DISPLAY_MAX_BYTES = 8 * 1024 * 1024
SESSIONS_AT_ONCE = 4  # sessions of one batch opened side by side at Google


def _now() -> datetime:
    return datetime.now(UTC)


def _origin() -> str:
    url = urlsplit(get_settings().frontend_url)
    return f"{url.scheme}://{url.netloc}"


def web_base(photo: Photo) -> str:
    """Where a booking photo's web copies live (the same place `process_photo` writes them)."""
    assert photo.order_id is not None
    return f"studios/{photo.studio_id}/web/{photo.order_id.hex}/{photo.id.hex}"


# --- choosing a Drive ---------------------------------------------------------------------------

_STOPPED = {
    "full": (
        "drive_full",
        "Every connected Google Drive is full. Free up space or connect another Google account.",
    ),
    "revoked": ("drive_reconnect", "Google Drive access was revoked. Reconnect Drive in Settings."),
    "busy": (
        "drive_busy",
        "Google's daily upload limit is reached on every connected Drive. Uploads carry on tomorrow, "
        "or connect another Google account.",
    ),
}


def _stopped(problem: str | None) -> AppError:
    if problem in _STOPPED:
        code, message = _STOPPED[problem]
        return ConflictError(message, code=code)
    if problem == "unavailable":
        return ServiceUnavailableError(
            "Google Drive didn't answer. The upload will try again.", code="drive_unavailable"
        )
    return ConflictError(
        "Connect Google Drive first: original photos are saved there.", code="drive_not_connected"
    )


async def _candidates(
    db: AsyncSession, ctx: StudioContext, order: Order, folder: Folder, avoid: set[uuid.UUID]
) -> list[DriveConnection]:
    """The folder's own Drive first, then (when the studio lets uploads move on) the rest in order."""
    found = await drive_sync.resolve_connection(db, ctx.studio_id, order, folder)
    first = found[0] if found else None
    rest = list(
        await db.scalars(
            select(DriveConnection)
            .where(DriveConnection.studio_id == ctx.studio_id, DriveConnection.status == DriveStatus.ACTIVE)
            .order_by(*DRIVE_ORDER)
        )
    )
    ordered = ([first] if first else []) + [c for c in rest if first is None or c.id != first.id]
    if not ctx.studio.drive_spillover:
        ordered = ordered[:1]
    return [c for c in ordered if c.id not in avoid]


def _fits(conn: DriveConnection, size: int, reserved: int = 0) -> bool:
    """Room for this file on top of the files already on their way to the same Drive."""
    free = drive_sync.free_bytes(conn)
    return conn.full_since is None and (free is None or free >= size + reserved + drive_sync.ROOM_MARGIN)


async def _on_the_way(
    db: AsyncSession, conn_ids: list[uuid.UUID], skip: uuid.UUID | None
) -> dict[uuid.UUID, int]:
    """Bytes still being uploaded to each Drive. Google's free-space figure doesn't count them yet,
    so six files starting together would all see the same room and the last ones would fill the
    Drive halfway through and be sent again somewhere else."""
    if not conn_ids:
        return {}
    query = (
        select(Photo.drive_connection_id, func.coalesce(func.sum(Photo.size_bytes), 0))
        .where(
            Photo.status == PhotoStatus.UPLOADING,
            Photo.drive_connection_id.in_(conn_ids),
            Photo.created_at > _now() - timedelta(hours=24),  # a day-old stalled row holds no room
        )
        .group_by(Photo.drive_connection_id)
    )
    if skip is not None:
        query = query.where(Photo.id != skip)
    return {cid: int(total) for cid, total in (await db.execute(query)).all() if cid is not None}


async def mark_revoked(db: AsyncSession, conn: DriveConnection) -> None:
    newly = conn.status != DriveStatus.ERROR
    conn.status, conn.last_error = DriveStatus.ERROR, "Google Drive access was revoked. Reconnect Drive."
    if newly:
        await drive_sync._drive_revoked(db, conn, conn.studio_id)


async def _start_in_folder(
    db: AsyncSession,
    client: google_drive.DriveClient,
    conn: DriveConnection,
    order: Order,
    folder: Folder,
    *,
    name: str,
    content_type: str,
    size: int,
) -> str:
    """A session in the booking's folder, making the folder again if the studio deleted it."""
    for attempt in (1, 2):
        parent = await drive_sync.ensure_folder(db, client, conn, order, folder)
        try:
            return await client.start_upload(
                name=name, parent=parent, content_type=content_type, size=size, origin=_origin()
            )
        except google_drive.DriveNotFoundError:
            if attempt == 2:
                raise
            await drive_sync.forget_folders(conn, order, folder)
    raise AssertionError  # unreachable: the second pass returns or raises


async def _open_batch(
    db: AsyncSession, ctx: StudioContext, order: Order, folder: Folder, files: list[tuple[str, str, int]]
) -> dict[int, tuple[DriveConnection, str]]:
    """Sessions for several files (name, type, size) at once, on the Drive the booking uses now: one
    choice of Drive and one folder lookup for all. Returns them by position. Anything unusual (that
    Drive full, revoked, busy, not answering) just leaves files out, for `_open_session` to handle
    one by one with its switching and alerts."""
    settings = get_settings()
    if len(files) < 2 or not (settings.google_client_id and settings.google_client_secret):
        return {}
    candidates = await _candidates(db, ctx, order, folder, set())
    token = drive_sync._token(candidates[0]) if candidates else None
    if not token:
        return {}
    conn = candidates[0]
    reserved = (await _on_the_way(db, [conn.id], None)).get(conn.id, 0)
    room: list[int] = []
    for i, (_, _, size) in enumerate(files):
        if not _fits(conn, size, reserved):
            break
        reserved += size
        room.append(i)
    opened: dict[int, tuple[DriveConnection, str]] = {}
    gate = asyncio.Semaphore(SESSIONS_AT_ONCE)
    stop = False
    try:
        async with google_drive.DriveClient(settings, token) as client:
            parent = await drive_sync.ensure_folder(db, client, conn, order, folder)

            async def one(i: int) -> None:
                nonlocal stop
                name, content_type, size = files[i]
                async with gate:
                    if stop:
                        return
                    try:
                        url = await client.start_upload(
                            name=name, parent=parent, content_type=content_type, size=size, origin=_origin()
                        )
                    except google_drive.ANY_ERROR:
                        stop = True  # don't repeat the same refusal for every file
                        return
                opened[i] = (conn, url)

            await asyncio.gather(*(one(i) for i in room))
    except google_drive.ANY_ERROR:
        return opened
    return opened


async def _open_session(
    db: AsyncSession,
    ctx: StudioContext,
    order: Order,
    folder: Folder,
    *,
    name: str,
    content_type: str,
    size: int,
    avoid: set[uuid.UUID] | None = None,
    photo_id: uuid.UUID | None = None,
) -> tuple[DriveConnection, str]:
    """Opens a resumable upload session the browser can send to, on the first Drive that takes it."""
    settings = get_settings()
    if not (settings.google_client_id and settings.google_client_secret):
        raise _stopped(None)
    candidates = await _candidates(db, ctx, order, folder, avoid or set())
    first = candidates[0] if candidates else None
    reserved = await _on_the_way(db, [c.id for c in candidates], photo_id)
    problem: str | None = None
    for conn in candidates:
        token = drive_sync._token(conn)
        if not token:
            problem = problem or "revoked"
            continue
        if not _fits(conn, size, reserved.get(conn.id, 0)):
            problem = problem or "full"
            continue
        try:
            async with google_drive.DriveClient(settings, token) as client:
                url = await _start_in_folder(
                    db, client, conn, order, folder, name=name, content_type=content_type, size=size
                )
        except google_drive.DriveStorageFullError:
            # Google refuses a file bigger than the free space when the session opens.
            conn.full_since = conn.full_since or _now()
            problem = problem or "full"
            continue
        except google_drive.DriveAuthError:
            await mark_revoked(db, conn)
            problem = problem or "revoked"
            continue
        except google_drive.DriveQuotaError:
            problem = problem or "busy"  # the daily 750 GB limit or a rate limit: try another account
            continue
        except google_drive.DriveTransientError:
            problem = problem or "unavailable"
            continue
        if first is not None and conn.id != first.id:
            await _remember_switch(db, order, folder, first, conn, problem)
        return conn, url
    await db.commit()  # keep what was learnt (full, revoked) even though nothing could start
    raise _stopped(problem)


async def _remember_switch(
    db: AsyncSession,
    order: Order,
    folder: Folder,
    old: DriveConnection,
    new: DriveConnection,
    why: str | None,
) -> None:
    """Later files of this booking go straight to the Drive that took this one, and the studio hears
    about it once."""
    if folder.drive_connection_id == old.id:
        folder.drive_connection_id = new.id
    elif order.drive_connection_id in (None, old.id):
        order.drive_connection_id = new.id
    else:
        folder.drive_connection_id = new.id
    reason = {
        "full": "is full",
        "revoked": "lost its access",
        "busy": "reached Google's daily upload limit",
    }.get(why or "", "didn't answer")
    await alert_once(
        db,
        order.studio_id,
        "drive_switched",
        f"{order.title} continues on {new.google_email or 'your next Drive'}",
        f"{old.google_email or 'A Google Drive'} {reason}, so new originals for this booking now go to "
        f"{new.google_email or 'your next Drive'}.",
        link=f"/bookings/{order.id}?tab=photos",
    )


# --- the upload --------------------------------------------------------------------------------


def _ticket(photo: Photo, url: str) -> schemas.DriveUploadTicket:
    thumb = display = None
    if not photo.is_raw:
        storage = get_storage()
        base = web_base(photo)
        t = storage.presign_upload(f"{base}/t.webp", "image/webp", THUMB_MAX_BYTES)
        d = storage.presign_upload(f"{base}/d.webp", "image/webp", DISPLAY_MAX_BYTES)
        thumb = schemas.SignedUpload(url=t.url, headers=t.headers)
        display = schemas.SignedUpload(url=d.url, headers=d.headers)
    assert photo.drive_connection_id is not None
    return schemas.DriveUploadTicket(
        photo_id=photo.id,
        filename=photo.original_filename,
        drive_upload_url=url,
        drive_connection_id=photo.drive_connection_id,
        chunk_size=CHUNK_BYTES,
        content_type=photo.content_type,
        thumb=thumb,
        display=display,
    )


async def start_uploads(
    db: AsyncSession, ctx: StudioContext, folder_id: uuid.UUID, data: schemas.UploadBatchIn
) -> schemas.DriveUploadBatchOut:
    folder = await _folder(db, ctx, folder_id, write=True)
    if folder.share_id is not None or folder.order_id is None:
        raise ConflictError("Add photos to a share from its own page.", code="share_folder")
    from app.features.subscriptions.service import require_active

    await require_active(db, ctx.studio)
    order = await db.get_one(Order, folder.order_id)
    settings = get_settings()
    have = {
        (name, size)
        for name, size in (
            await db.execute(
                select(Photo.original_filename, Photo.size_bytes).where(
                    Photo.folder_id == folder.id, Photo.status != PhotoStatus.UPLOADING
                )
            )
        ).all()
    }
    position = int(
        await db.scalar(
            select(func.coalesce(func.max(Photo.position), -1) + 1).where(Photo.folder_id == folder.id)
        )
        or 0
    )
    tickets: list[schemas.DriveUploadTicket] = []
    already: list[str] = []
    rejected: list[str] = []
    wanted: list[tuple[str, int, bool, str, str]] = []  # name, size, RAW, type, the name as sent
    for file in data.files:
        kind = _classify(file)
        if isinstance(kind, str):
            rejected.append(kind)
            continue
        if file.size_bytes > settings.upload_max_bytes:
            rejected.append(f"{file.filename}: larger than {settings.upload_max_bytes // (1024 * 1024)} MB")
            continue
        name = _SAFE_NAME.sub("_", file.filename)[:255]
        if (name, file.size_bytes) in have:
            already.append(file.filename)  # already in this folder: never sent twice
            continue
        have.add((name, file.size_bytes))
        wanted.append((name, file.size_bytes, *kind, file.filename))
    opened = await _open_batch(
        db, ctx, order, folder, [(name, content_type, size) for name, size, _, content_type, _ in wanted]
    )
    for i, (name, size, is_raw, content_type, sent_as) in enumerate(wanted):
        try:
            conn, url = opened.get(i) or await _open_session(
                db, ctx, order, folder, name=name, content_type=content_type, size=size
            )
        except (ConflictError, ServiceUnavailableError) as exc:
            if not opened and not tickets and not already:
                raise
            rejected.append(f"{sent_as}: {exc.message}")
            continue
        photo = Photo(
            studio_id=ctx.studio_id,
            order_id=order.id,
            folder_id=folder.id,
            original_filename=name,
            content_type=content_type,
            size_bytes=size,
            is_raw=is_raw,
            status=PhotoStatus.UPLOADING,
            drive_status=DriveSync.PENDING,
            drive_connection_id=conn.id,
            position=position,
            uploaded_by=ctx.user.id,
        )
        position += 1
        db.add(photo)
        await db.flush()
        tickets.append(_ticket(photo, url))
    await db.commit()
    return schemas.DriveUploadBatchOut(tickets=tickets, already_there=already, rejected=rejected)


async def restart_upload(
    db: AsyncSession, ctx: StudioContext, photo_id: uuid.UUID, data: schemas.RestartUploadIn
) -> schemas.DriveUploadTicket:
    """A fresh upload session for a file Google stopped taking. `full`: that Drive filled up, so
    the file moves to the next one. `busy`: Google's daily limit on that account, likewise.
    `gone`: the session ended (it lasts about a week). `corrupt`: the file arrived damaged."""
    photo = await _uploading_photo(db, ctx, photo_id, lock=True)
    if photo.status != PhotoStatus.UPLOADING or photo.order_id is None:
        raise ConflictError("This photo has already arrived.", code="upload_done")
    drive_sync.recheck_root(photo.drive_connection_id)  # it may have landed in a binned folder
    avoid: set[uuid.UUID] = set()
    old = await db.get(DriveConnection, photo.drive_connection_id) if photo.drive_connection_id else None
    if old is not None and data.reason in ("full", "busy"):
        if data.reason == "full":
            old.full_since = old.full_since or _now()
        avoid.add(old.id)
    order = await db.get_one(Order, photo.order_id)
    folder = await db.get_one(Folder, photo.folder_id)
    conn, url = await _open_session(
        db,
        ctx,
        order,
        folder,
        name=photo.original_filename,
        content_type=photo.content_type,
        size=photo.size_bytes,
        avoid=avoid,
        photo_id=photo.id,
    )
    photo.drive_connection_id = conn.id
    await db.commit()
    return _ticket(photo, url)


async def _is_webp(key: str, max_bytes: int) -> bool:
    storage = get_storage()
    info = await storage.head(key)
    if info is None or info.size > max_bytes:
        return False
    return sniff_image(await storage.read_prefix(key, 32)) == "image/webp"


def _taken(meta: dict[str, Any]) -> datetime | None:
    raw = (meta.get("imageMediaMetadata") or {}).get("time")
    try:
        return datetime.strptime(str(raw), "%Y:%m:%d %H:%M:%S").replace(tzinfo=UTC) if raw else None
    except ValueError:
        return None


async def complete_upload(
    db: AsyncSession, ctx: StudioContext, photo_id: uuid.UUID, data: schemas.DriveUploadDone
) -> schemas.PhotoOut:
    """Checks with Google that the original is in the folder and whole, then finishes the photo.
    Idempotent: a repeat (after a lost answer) returns the photo as it is."""
    photo = await _uploading_photo(db, ctx, photo_id, lock=True)
    if photo.status != PhotoStatus.UPLOADING:
        return photo_out(photo)
    found = await drive_sync.connection_by_id(db, photo.drive_connection_id)
    drive_folder = await db.scalar(
        select(DriveFolder.drive_folder_id).where(
            DriveFolder.connection_id == photo.drive_connection_id,
            DriveFolder.key == f"folder:{photo.folder_id}",
        )
    )
    if found is None or drive_folder is None:
        raise _stopped("revoked")
    conn, token = found
    meta: dict[str, Any] = {}
    damaged = False
    try:
        async with google_drive.DriveClient(get_settings(), token) as client:
            meta = await client.uploaded_meta(data.drive_file_id)
            damaged = bool(data.md5 and meta.get("md5Checksum") and meta["md5Checksum"] != data.md5)
            if damaged:
                await client.delete(data.drive_file_id)  # a broken copy nobody should keep
    except google_drive.DriveNotFoundError:
        meta = {}
    except google_drive.DriveAuthError as exc:
        await mark_revoked(db, conn)
        await db.commit()
        raise _stopped("revoked") from exc
    except (google_drive.DriveQuotaError, google_drive.DriveTransientError) as exc:
        raise _stopped("unavailable") from exc
    if damaged:
        log.warning("drive_upload_md5_mismatch", photo_id=str(photo.id))
        raise UnprocessableError("This file arrived damaged. Sending it again.", code="upload_corrupt")
    parents = meta.get("parents")
    arrived = (
        not meta.get("trashed")
        and isinstance(parents, list)
        and drive_folder in parents
        and str(meta.get("size")) == str(photo.size_bytes)
    )
    if not arrived:
        raise UnprocessableError("Google Drive doesn't have this file yet.", code="upload_incomplete")
    await finish_upload(
        db,
        photo,
        data.drive_file_id,
        meta,
        has_copies=data.has_copies,
        width=data.width,
        height=data.height,
    )
    await db.refresh(photo)
    return photo_out(photo)


async def finish_upload(
    db: AsyncSession,
    photo: Photo,
    drive_file_id: str,
    meta: dict[str, Any],
    *,
    has_copies: bool = False,
    width: int | None = None,
    height: int | None = None,
) -> None:
    """The original is in Drive, checked: record it and make what's still missing (web copies, faces)."""
    if not photo.is_raw and has_copies:
        base = web_base(photo)
        if await _is_webp(f"{base}/t.webp", THUMB_MAX_BYTES) and await _is_webp(
            f"{base}/d.webp", DISPLAY_MAX_BYTES
        ):
            photo.thumb_key, photo.display_key = f"{base}/t.webp", f"{base}/d.webp"
    # The browser's numbers are the upright photo; Drive's are the sensor's, before EXIF rotation.
    image = meta.get("imageMediaMetadata") or {}
    photo.width = width or (int(image["width"]) if image.get("width") else None)
    photo.height = height or (int(image["height"]) if image.get("height") else None)
    photo.taken_at = _taken(meta)
    photo.drive_file_id = drive_file_id
    photo.drive_status = DriveSync.DONE
    photo.status = PhotoStatus.PROCESSING
    await db.commit()
    await enqueue("media.process_photo", lock=f"process:{photo.id}", photo_id=str(photo.id))


async def abort_upload(db: AsyncSession, ctx: StudioContext, photo_id: uuid.UUID) -> None:
    """The studio discards an unfinished upload. A photo that already arrived is never touched here
    (deleting photos is MEDIA_MANAGE's job). Google drops the unused session by itself."""
    photo = await _uploading_photo(db, ctx, photo_id, lock=True)
    if photo.status != PhotoStatus.UPLOADING:
        return
    if photo.order_id is not None and not photo.is_raw:
        storage = get_storage()
        for name in ("t.webp", "d.webp"):
            await storage.delete(f"{web_base(photo)}/{name}")
    await db.delete(photo)
    await db.commit()
