"""Forwarding originals to the studio's Google Drive (background jobs).

Folder layout: <root "Studio Photos"> / <booking title> / <folder name>. The staging copy in
R2 is deleted only after Drive confirms the upload AND face detection has read the original.
"""

import uuid
from datetime import UTC, datetime

import structlog
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import crypto
from app.core.config import get_settings
from app.database.session import session_factory
from app.features.auth.models import User
from app.features.bookings.models import Order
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
from app.features.notifications.service import alert_once, notify, send
from app.features.studios.models import Studio
from app.integrations import google_drive
from app.integrations.storage import get_storage
from app.jobs.queue import enqueue

log = structlog.get_logger(__name__)

# An account counts as having room while at least this much is free (a few RAW files' worth).
ROOM_MARGIN = 200 * 1024 * 1024


def _now() -> datetime:
    return datetime.now(UTC)


def free_bytes(conn: DriveConnection) -> int | None:
    """Free space from Google's last figures; None when unknown or unlimited."""
    if conn.quota_checked_at is None or conn.quota_limit is None:
        return None
    return max(0, conn.quota_limit - (conn.quota_used or 0))


def has_room(conn: DriveConnection) -> bool:
    free = free_bytes(conn)
    return conn.full_since is None and (free is None or free > ROOM_MARGIN)


async def refresh_quota(conn: DriveConnection, client: google_drive.DriveClient) -> None:
    """Reads the account's storage figures from Google; clears "full" once there is room again."""
    limit, used = await client.storage_quota()
    conn.quota_limit, conn.quota_used, conn.quota_checked_at = limit, used, _now()
    if conn.full_since and (limit is None or limit - used > ROOM_MARGIN):
        conn.full_since = None


async def next_with_room(
    db: AsyncSession, studio_id: uuid.UUID, exclude: uuid.UUID
) -> DriveConnection | None:
    """The studio's next connected Drive that isn't full, in the studio's order (active one first)."""
    rows = await db.scalars(
        select(DriveConnection)
        .where(
            DriveConnection.studio_id == studio_id,
            DriveConnection.status == DriveStatus.ACTIVE,
            DriveConnection.id != exclude,
        )
        .order_by(*DRIVE_ORDER)
    )
    return next((c for c in rows if has_room(c) and _token(c)), None)


async def _drive_revoked(db: AsyncSession, conn: DriveConnection, studio_id: uuid.UUID) -> None:
    """Drive access was just revoked: an in-app alert and an email to the owner, once per break."""
    studio = await db.get_one(Studio, studio_id)
    account = conn.google_email or "your Google Drive"
    notify(
        db,
        studio.id,
        "drive_error",
        f"Reconnect Google Drive {conn.google_email or ''}".replace("  ", " ").strip(),
        f"Studio Slate can no longer save originals to {account} because access was removed. New "
        "originals are kept safely and saved as soon as you reconnect.",
        link="/settings/drive",
    )
    owner_email = await db.scalar(select(User.email).where(User.id == studio.created_by))
    if owner_email:
        await send(
            "email",
            owner_email,
            "drive_reconnect",
            [studio.name, account, f"{get_settings().frontend_url.rstrip('/')}/settings/drive"],
            studio_id=studio.id,
            subject="Reconnect your Google Drive",
        )


async def _drive_full(
    db: AsyncSession, conn: DriveConnection, photo: Photo, order: Order, folder: Folder
) -> uuid.UUID | None:
    """Drive said "storage full". Moves the rest of the booking to the next Drive with room when the
    studio allows it (and says so), else alerts the studio once. Returns the new Drive's id, if any."""
    newly_full = conn.full_since is None
    conn.full_since = conn.full_since or _now()
    photo.drive_status = DriveSync.WAITING
    studio = await db.get_one(Studio, photo.studio_id)
    nxt = await next_with_room(db, studio.id, conn.id) if studio.drive_spillover else None
    link = f"/bookings/{order.id}?tab=photos"
    if nxt is not None:
        # Remember it where the full Drive was chosen, so later uploads go straight to the new one.
        if folder.drive_connection_id == conn.id:
            folder.drive_connection_id = nxt.id
        elif order.drive_connection_id in (None, conn.id):
            order.drive_connection_id = nxt.id
        else:
            folder.drive_connection_id = nxt.id
        notify(
            db,
            studio.id,
            "drive_switched",
            f"{order.title} continues on {nxt.google_email or 'your other Drive'}",
            f"{conn.google_email or 'A Google Drive'} is full, so new originals for this booking now go to "
            f"{nxt.google_email or 'your other Drive'}. Gallery, face search and selection are not affected.",
            link=link,
        )
        log.info("drive_spillover", from_conn=str(conn.id), to_conn=str(nxt.id), order_id=str(order.id))
        return nxt.id
    if newly_full:
        waiting = await db.scalar(
            select(func.count())
            .select_from(Photo)
            .where(Photo.studio_id == studio.id, Photo.drive_status == DriveSync.WAITING)
        )
        notify(
            db,
            studio.id,
            "drive_full",
            f"Google Drive {conn.google_email or ''} is full".replace("  ", " "),
            "New originals are kept safely and saved to Drive as soon as there is room. Free up space, buy "
            "more Google storage, or connect another Google account.",
            link="/settings/drive",
        )
        owner_email = await db.scalar(select(User.email).where(User.id == studio.created_by))
        if owner_email:
            await send(
                "email",
                owner_email,
                "drive_full",
                [
                    studio.name,
                    conn.google_email or "",
                    str(int(waiting or 0) + 1),
                    f"{get_settings().frontend_url.rstrip('/')}/settings/drive",
                ],
                studio_id=studio.id,
                subject="Your Google Drive is full",
            )
    return None


def _token(conn: DriveConnection) -> str | None:
    token = crypto.decrypt(conn.refresh_token_encrypted)
    if token is None:
        conn.status, conn.last_error = (
            DriveStatus.ERROR,
            "Stored credentials couldn't be read; reconnect Drive.",
        )
    return token


async def default_connection(db: AsyncSession, studio_id: uuid.UUID) -> DriveConnection | None:
    """The studio's active (default) Drive, else the first connected one in the studio's order."""
    return await db.scalar(
        select(DriveConnection)
        .where(DriveConnection.studio_id == studio_id, DriveConnection.status == DriveStatus.ACTIVE)
        .order_by(*DRIVE_ORDER)
        .limit(1)
    )


async def resolve_connection(
    db: AsyncSession, studio_id: uuid.UUID, order: Order | None, folder: Folder | None
) -> tuple[DriveConnection, str] | None:
    """Which Google account a booking folder's originals go to: the folder's own choice, else the
    booking's, else the studio default. A chosen account that is disconnected or failing is skipped."""
    for chosen in (
        folder.drive_connection_id if folder else None,
        order.drive_connection_id if order else None,
    ):
        if chosen:
            conn = await db.get(DriveConnection, chosen)
            if conn is not None and conn.studio_id == studio_id and conn.status == DriveStatus.ACTIVE:
                token = _token(conn)
                return (conn, token) if token else None
    conn = await default_connection(db, studio_id)
    if conn is None:
        return None
    token = _token(conn)
    return (conn, token) if token else None


async def connection_by_id(
    db: AsyncSession, connection_id: uuid.UUID | None
) -> tuple[DriveConnection, str] | None:
    if connection_id is None:
        return None
    conn = await db.get(DriveConnection, connection_id)
    if conn is None or conn.status != DriveStatus.ACTIVE:
        return None
    token = _token(conn)
    return (conn, token) if token else None


async def ensure_folder(
    db: AsyncSession,
    client: google_drive.DriveClient,
    conn: DriveConnection,
    order: Order,
    folder: Folder | None,
) -> str:
    """Creates (once per Google account) and returns the Drive folder for a booking or function folder.

    A booking can have originals in several accounts, so folder ids are kept per connection in
    `drive_folders`. Parallel upload jobs used to each create their own copy of the same folder;
    creation is serialised per connection with a Postgres advisory lock in its own short transaction,
    and ids are re-read after the lock is taken, so every other job reuses them.
    """
    async with session_factory()() as lock_db:
        await lock_db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"drive-folders:{conn.id}"},
        )
        fresh_conn = await lock_db.get_one(DriveConnection, conn.id, populate_existing=True)

        async def mapped(key: str) -> DriveFolder | None:
            return await lock_db.scalar(
                select(DriveFolder).where(DriveFolder.connection_id == conn.id, DriveFolder.key == key)
            )

        if not fresh_conn.root_folder_id or not await client.folder_exists(fresh_conn.root_folder_id):
            root_name = get_settings().drive_root_folder_name
            fresh_conn.root_folder_id = await client.create_folder(root_name, None)
        order_row = await mapped(f"order:{order.id}")
        if order_row is None:
            order_row = DriveFolder(
                studio_id=order.studio_id,
                connection_id=conn.id,
                key=f"order:{order.id}",
                drive_folder_id=await client.create_folder(order.title, fresh_conn.root_folder_id),
            )
            lock_db.add(order_row)
        folder_row = None
        if folder is not None:
            folder_row = await mapped(f"folder:{folder.id}")
            if folder_row is None:
                folder_row = DriveFolder(
                    studio_id=order.studio_id,
                    connection_id=conn.id,
                    key=f"folder:{folder.id}",
                    drive_folder_id=await client.create_folder(folder.name, order_row.drive_folder_id),
                )
                lock_db.add(folder_row)
        await lock_db.commit()
        root_id = fresh_conn.root_folder_id
        result = folder_row.drive_folder_id if folder_row is not None else order_row.drive_folder_id

    conn.root_folder_id = root_id  # keep the caller's object in step with what was committed
    return result


async def ensure_share_folder(
    client: google_drive.DriveClient, conn: DriveConnection, share_id: uuid.UUID, title: str
) -> str:
    """Creates (once per Google account) and returns `<root>/Shares/<share title>` for a share's
    originals. Same advisory lock and `drive_folders` mapping as `ensure_folder`."""
    async with session_factory()() as lock_db:
        await lock_db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"drive-folders:{conn.id}"},
        )
        fresh_conn = await lock_db.get_one(DriveConnection, conn.id, populate_existing=True)
        if not fresh_conn.root_folder_id or not await client.folder_exists(fresh_conn.root_folder_id):
            fresh_conn.root_folder_id = await client.create_folder(
                get_settings().drive_root_folder_name, None
            )
        parent = fresh_conn.root_folder_id
        for key, name in (("shares", "Shares"), (f"share:{share_id}", title)):
            row = await lock_db.scalar(
                select(DriveFolder).where(DriveFolder.connection_id == conn.id, DriveFolder.key == key)
            )
            if row is None:
                row = DriveFolder(
                    studio_id=conn.studio_id,
                    connection_id=conn.id,
                    key=key,
                    drive_folder_id=await client.create_folder(name, parent),
                )
                lock_db.add(row)
            parent = row.drive_folder_id
        await lock_db.commit()
        root_id = fresh_conn.root_folder_id
    conn.root_folder_id = root_id
    return parent


async def maybe_cleanup_staging(db: AsyncSession, photo: Photo) -> None:
    if photo.staging_key and photo.drive_status == DriveSync.DONE and photo.faces_status != "pending":
        await get_storage().delete(photo.staging_key)
        photo.staging_key = None


async def forward_to_drive(photo_id: str) -> None:
    async with session_factory()() as db:
        photo = await db.scalar(select(Photo).where(Photo.id == uuid.UUID(photo_id)).with_for_update())
        if photo is None or photo.drive_status == DriveSync.DONE or not photo.staging_key:
            return
        if photo.status != PhotoStatus.READY or photo.order_id is None:  # share photos stay local
            return
        order = await db.get_one(Order, photo.order_id)
        folder = await db.get_one(Folder, photo.folder_id)
        found = await resolve_connection(db, photo.studio_id, order, folder)
        if found is None:
            photo.drive_status = DriveSync.NOT_CONNECTED
            await db.commit()
            return
        settings = get_settings()
        if not (settings.google_client_id and settings.google_client_secret):
            # The app has no Google client yet: keep the original staged and try again later.
            photo.drive_status = DriveSync.WAITING
            await db.commit()
            return
        conn, token = found
        photo.drive_attempts += 1
        try:
            async with google_drive.DriveClient(settings, token) as client:
                parent = await ensure_folder(db, client, conn, order, folder)
                data = await get_storage().get(photo.staging_key)
                photo.drive_file_id = await client.upload(
                    name=photo.original_filename,
                    parent=parent,
                    content_type=photo.content_type,
                    data=data,
                )
        except google_drive.DriveAuthError:
            newly_broken = conn.status != DriveStatus.ERROR
            conn.status, conn.last_error = (
                DriveStatus.ERROR,
                "Google Drive access was revoked. Reconnect Drive.",
            )
            # Move on to the studio's next usable Drive; with none, keep it staged until a reconnect.
            fallback = await next_with_room(db, photo.studio_id, conn.id)
            photo.drive_status = DriveSync.WAITING if fallback else DriveSync.NOT_CONNECTED
            if newly_broken:
                await _drive_revoked(db, conn, photo.studio_id)
            await db.commit()
            if fallback is not None:
                await requeue_order(order.id)
            return
        except google_drive.DriveStorageFullError:
            moved_to = await _drive_full(db, conn, photo, order, folder)
            await db.commit()
            if moved_to is not None:
                await requeue_order(order.id)
            return
        except google_drive.DriveQuotaError as exc:
            # The daily 750 GB limit or a rate limit: not "full". Retried by the periodic requeue.
            photo.drive_status = DriveSync.WAITING
            log.info("drive_quota_wait", photo_id=photo_id, reason=str(exc))
            await alert_once(
                db,
                photo.studio_id,
                "drive_paused",
                f"Saving to Google Drive {conn.google_email or ''} is paused".replace("  ", " "),
                "Google limits how much can be uploaded to one Drive each day. New originals are kept "
                "safely and saving resumes on its own, usually within a day. Gallery, face search and "
                "selection are not affected.",
                link="/settings/drive",
            )
            await db.commit()
            return
        except google_drive.DriveTransientError:
            photo.drive_status = DriveSync.WAITING if photo.drive_attempts < 10 else DriveSync.FAILED
            if photo.drive_status == DriveSync.FAILED:
                await alert_once(
                    db,
                    photo.studio_id,
                    "drive_failed",
                    f"Some originals for {order.title} couldn't be saved to Google Drive",
                    "Google Drive kept refusing these photos after 10 tries. They are kept safely in "
                    "Studio Slate. Open the booking's photos to retry them.",
                    link=f"/bookings/{order.id}?tab=photos",
                )
            await db.commit()
            raise  # let the worker retry with backoff
        photo.drive_status = DriveSync.DONE
        photo.drive_connection_id = conn.id
        conn.full_since = None  # it took a file, so it has room again
        if conn.quota_used is not None:
            conn.quota_used += photo.size_bytes or 0
        await maybe_cleanup_staging(db, photo)
        await db.commit()


async def requeue_order(order_id: uuid.UUID) -> int:
    """Retries a booking's waiting originals now (after it moved to another Drive)."""
    async with session_factory()() as db:
        ids = list(
            await db.scalars(
                select(Photo.id).where(
                    Photo.order_id == order_id,
                    Photo.drive_status == DriveSync.WAITING,
                    Photo.status == PhotoStatus.READY,
                )
            )
        )
    for pid in ids:
        await enqueue("media.forward_to_drive", lock=f"drive:{pid}", photo_id=str(pid))
    return len(ids)


async def recheck_full(studio_id: uuid.UUID | None = None) -> None:
    """Asks Google whether full Drives have room again (the studio may have freed space)."""
    settings = get_settings()
    if not (settings.google_client_id and settings.google_client_secret):
        return
    async with session_factory()() as db:
        query = select(DriveConnection).where(
            DriveConnection.full_since.is_not(None), DriveConnection.status == DriveStatus.ACTIVE
        )
        if studio_id:
            query = query.where(DriveConnection.studio_id == studio_id)
        for conn in (await db.scalars(query)).all():
            token = _token(conn)
            if not token:
                continue
            try:
                async with google_drive.DriveClient(settings, token) as client:
                    await refresh_quota(conn, client)
            except (
                google_drive.DriveAuthError,
                google_drive.DriveQuotaError,
                google_drive.DriveTransientError,
            ):
                continue
        await db.commit()


async def requeue_waiting(studio_id: uuid.UUID | None = None) -> int:
    await recheck_full(studio_id)
    async with session_factory()() as db:
        active = (
            select(DriveConnection.id)
            .where(DriveConnection.studio_id == Photo.studio_id, DriveConnection.status == DriveStatus.ACTIVE)
            .exists()
        )
        query = select(Photo.id).where(
            Photo.drive_status.in_([DriveSync.WAITING, DriveSync.NOT_CONNECTED]),
            Photo.status == PhotoStatus.READY,
            active,
        )
        if studio_id:
            query = query.where(Photo.studio_id == studio_id)
        ids = list(await db.scalars(query.limit(2000)))
    for pid in ids:
        await enqueue("media.forward_to_drive", lock=f"drive:{pid}", photo_id=str(pid))
    return len(ids)


async def download_original(db: AsyncSession, photo: Photo) -> bytes | None:
    """The full-resolution original from the studio's Drive (face AI needs it once staging is gone)."""
    if not photo.drive_file_id:
        return None
    found = await connection_by_id(db, photo.drive_connection_id)
    if found is None:
        conn = await default_connection(db, photo.studio_id)
        found = (conn, _token(conn) or "") if conn else None
    if found is None or not found[1]:
        return None
    _, token = found
    try:
        async with google_drive.DriveClient(get_settings(), token) as client:
            return await client.download(photo.drive_file_id)
    except Exception:  # Drive unavailable or quota hit: the caller falls back
        log.warning("drive_original_unavailable", photo_id=str(photo.id))
        return None


async def import_from_drive(studio_id: str, folder_id: str, drive_file_id: str, user_id: str) -> None:
    """Copies a Drive file (picked by the user) into staging and processes it as an uploaded photo."""
    from app.features.media.service import IMAGE_TYPES, RAW_EXTENSIONS

    async with session_factory()() as db:
        folder = await db.get(Folder, uuid.UUID(folder_id))
        if folder is None or folder.order_id is None:
            return
        order = await db.get(Order, folder.order_id)
        found = await resolve_connection(db, uuid.UUID(studio_id), order, folder)
        if found is None:
            return
        if await db.scalar(
            select(Photo.id).where(Photo.folder_id == folder.id, Photo.drive_file_id == drive_file_id)
        ):
            return  # already imported
        _, token = found
        async with google_drive.DriveClient(get_settings(), token) as client:
            meta = await client.file_meta(drive_file_id)
            name = str(meta.get("name", "photo"))
            mime = str(meta.get("mimeType", ""))
            ext = name[name.rfind(".") :].lower() if "." in name else ""
            if mime not in IMAGE_TYPES and ext not in RAW_EXTENSIONS:
                return
            data = await client.download(drive_file_id)
        photo = Photo(
            studio_id=folder.studio_id,
            order_id=folder.order_id,
            folder_id=folder.id,
            original_filename=name[:255],
            content_type=mime or "application/octet-stream",
            size_bytes=len(data),
            is_raw=ext in RAW_EXTENSIONS,
            status=PhotoStatus.PROCESSING,
            drive_file_id=drive_file_id,
            drive_connection_id=found[0].id,
            drive_status=DriveSync.DONE,
            uploaded_by=uuid.UUID(user_id),
            created_at=datetime.now(UTC),
        )
        db.add(photo)
        await db.flush()
        photo.staging_key = f"studios/{folder.studio_id}/staging/{photo.id.hex}"
        await get_storage().put(photo.staging_key, data, photo.content_type)
        await db.commit()
        pid = str(photo.id)
    await enqueue("media.process_photo", lock=f"process:{pid}", photo_id=pid)
