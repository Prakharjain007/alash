"""The studio's Google Drives: choosing one, folders, quota, reading originals back, Picker imports.

Folder layout: <root "Studio Photos"> / <booking title> / <folder name>. Originals are sent straight
to Drive by the browser or Slate Cull (`uploads.py`, ADR 0018); nothing is staged in R2.
"""

import time
import uuid
from datetime import UTC, datetime

import structlog
from sqlalchemy import delete, select, text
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
from app.features.notifications.service import notify, send
from app.features.studios.models import Studio
from app.integrations import google_drive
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
        f"Studio Slate can no longer save originals to {account} because access was removed. Uploads "
        "use your other connected Drive, if any, until you reconnect it.",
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


async def drive_for(
    db: AsyncSession, studio_id: uuid.UUID, connection_id: uuid.UUID | None
) -> tuple[DriveConnection, str] | None:
    """The Google account holding a file: its own connection, else the studio's default."""
    found = await connection_by_id(db, connection_id)
    if found is not None:
        return found
    conn = await default_connection(db, studio_id)
    token = _token(conn) if conn else None
    return (conn, token) if conn and token else None


# Root folders Google recently confirmed, per connection: (folder id, monotonic expiry). Asking before
# every photo put all of a studio's upload tickets in one queue behind a round trip to Google.
_ROOT_SEEN: dict[uuid.UUID, tuple[str, float]] = {}
ROOT_SEEN_SECONDS = 600


def _root_seen(conn: DriveConnection) -> bool:
    seen = _ROOT_SEEN.get(conn.id)
    return seen is not None and seen[0] == conn.root_folder_id and seen[1] > time.monotonic()


def recheck_root(connection_id: uuid.UUID | None) -> None:
    """The next upload to this Drive asks Google again whether our root folder is still there."""
    if connection_id is not None:
        _ROOT_SEEN.pop(connection_id, None)


async def _verified_root(client: google_drive.DriveClient, conn: DriveConnection) -> str:
    """The connection's root folder id, made (again) when the studio deleted it. Call with the lock."""
    if conn.root_folder_id and _root_seen(conn):
        return conn.root_folder_id
    if not conn.root_folder_id or not await client.folder_exists(conn.root_folder_id):
        conn.root_folder_id = await client.create_folder(get_settings().drive_root_folder_name, None)
    if len(_ROOT_SEEN) > 1024:
        _ROOT_SEEN.clear()
    _ROOT_SEEN[conn.id] = (conn.root_folder_id, time.monotonic() + ROOT_SEEN_SECONDS)
    return conn.root_folder_id


async def _known_folder(db: AsyncSession, conn: DriveConnection, key: str) -> str | None:
    """A folder already made in this Drive, when its root was confirmed recently: no lock, no Google."""
    if not _root_seen(conn):
        return None
    return await db.scalar(
        select(DriveFolder.drive_folder_id).where(
            DriveFolder.connection_id == conn.id, DriveFolder.key == key
        )
    )


async def forget_folders(conn: DriveConnection, order: Order, folder: Folder) -> None:
    """Google says a booking's folder is gone: the next `ensure_folder` makes it again."""
    recheck_root(conn.id)
    async with session_factory()() as db:
        await db.execute(
            delete(DriveFolder).where(
                DriveFolder.connection_id == conn.id,
                DriveFolder.key.in_([f"order:{order.id}", f"folder:{folder.id}"]),
            )
        )
        await db.commit()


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
    key = f"folder:{folder.id}" if folder is not None else f"order:{order.id}"
    if known := await _known_folder(db, conn, key):
        return known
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

        root_id = await _verified_root(client, fresh_conn)
        order_row = await mapped(f"order:{order.id}")
        if order_row is None:
            order_row = DriveFolder(
                studio_id=order.studio_id,
                connection_id=conn.id,
                key=f"order:{order.id}",
                drive_folder_id=await client.create_folder(order.title, root_id),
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
        parent = root_id = await _verified_root(client, fresh_conn)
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
    conn.root_folder_id = root_id
    return parent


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


async def download_original(db: AsyncSession, photo: Photo) -> bytes | None:
    """The full-resolution original from the studio's Drive (web copies and face AI are made from it)."""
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
    """Adds a Drive file (picked by the user) to the folder; it stays in Drive and is processed from there."""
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
            size = int(str(meta.get("size") or 0))
        photo = Photo(
            studio_id=folder.studio_id,
            order_id=folder.order_id,
            folder_id=folder.id,
            original_filename=name[:255],
            content_type=mime or "application/octet-stream",
            size_bytes=size,
            is_raw=ext in RAW_EXTENSIONS,
            status=PhotoStatus.PROCESSING,
            drive_file_id=drive_file_id,
            drive_connection_id=found[0].id,
            drive_status=DriveSync.DONE,
            uploaded_by=uuid.UUID(user_id),
            created_at=datetime.now(UTC),
        )
        db.add(photo)
        await db.commit()
        pid = str(photo.id)
    await enqueue("media.process_photo", lock=f"process:{pid}", photo_id=pid)
