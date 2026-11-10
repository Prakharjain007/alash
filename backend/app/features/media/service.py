"""Photo folders, uploads (signed direct-to-storage), photo lists and the Drive connection.

Owners and managers manage every booking's photos (MEDIA_MANAGE). Photographers and editors
can upload to, and view, bookings they're assigned to (MEDIA_UPLOAD).
"""

import re
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import crypto, security
from app.core.config import get_settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.bookings.models import EventFunction, FunctionStaff, Order
from app.features.media import schemas
from app.features.media.models import (
    DriveConnection,
    DriveStatus,
    DriveSync,
    Folder,
    Photo,
    PhotoStatus,
)
from app.features.studios.dependencies import StudioContext
from app.integrations import google_drive
from app.integrations.storage import get_storage, sniff_image
from app.jobs.queue import enqueue

RAW_EXTENSIONS = {".cr2", ".cr3", ".nef", ".arw", ".dng", ".raf", ".orf", ".rw2", ".pef", ".srw"}
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._\- ]+")


def _now() -> datetime:
    return datetime.now(UTC)


# --- access -------------------------------------------------------------------------------


async def order_for_media(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, *, write: bool) -> Order:
    order = await db.scalar(select(Order).where(Order.id == order_id, Order.studio_id == ctx.studio_id))
    if order is None:
        raise NotFoundError("Booking not found.")
    if ctx.can(Capability.MEDIA_MANAGE):
        return order
    if not ctx.can(Capability.MEDIA_UPLOAD):
        raise ForbiddenError()
    assigned = await db.scalar(
        select(FunctionStaff.function_id)
        .join(EventFunction, EventFunction.id == FunctionStaff.function_id)
        .where(EventFunction.order_id == order.id, FunctionStaff.membership_id == ctx.membership.id)
        .limit(1)
    )
    if assigned is None:
        raise NotFoundError("Booking not found.")
    return order


async def _folder(db: AsyncSession, ctx: StudioContext, folder_id: uuid.UUID, *, write: bool) -> Folder:
    folder = await db.scalar(select(Folder).where(Folder.id == folder_id, Folder.studio_id == ctx.studio_id))
    if folder is None:
        raise NotFoundError("Folder not found.")
    await order_for_media(db, ctx, folder.order_id, write=write)
    return folder


# --- folders -------------------------------------------------------------------------------


async def ensure_function_folders(db: AsyncSession, order: Order) -> None:
    """Every function of a booking has a folder named after it (PRD F: uploads mapped to functions)."""

    async def missing() -> list[tuple[int, EventFunction]]:
        functions = await db.scalars(
            select(EventFunction)
            .where(EventFunction.order_id == order.id)
            .order_by(EventFunction.event_date, EventFunction.position)
        )
        have = {f.function_id for f in await db.scalars(select(Folder).where(Folder.order_id == order.id))}
        return [(i, fn) for i, fn in enumerate(functions) if fn.id not in have]

    if not await missing():
        return
    # Serialise concurrent callers (folder list and gallery load in parallel) on the booking row.
    await db.execute(select(Order.id).where(Order.id == order.id).with_for_update())
    for i, fn in await missing():
        db.add(
            Folder(studio_id=order.studio_id, order_id=order.id, function_id=fn.id, name=fn.name, position=i)
        )
    await db.flush()


def _url(key: str | None, ttl: int = 3600) -> str | None:
    return get_storage().presign_download(key, ttl) if key else None


async def list_folders(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> list[schemas.FolderOut]:
    order = await order_for_media(db, ctx, order_id, write=False)
    await ensure_function_folders(db, order)
    await db.commit()
    counts = dict(
        (
            await db.execute(
                select(Photo.folder_id, func.count())
                .where(Photo.order_id == order.id, Photo.status != PhotoStatus.UPLOADING)
                .group_by(Photo.folder_id)
            )
        ).all()
    )
    folders = list(
        await db.scalars(
            select(Folder).where(Folder.order_id == order.id).order_by(Folder.position, Folder.created_at)
        )
    )
    covers: dict[uuid.UUID, str | None] = {}
    for f in folders:
        cover_key = None
        if f.cover_photo_id:
            cover_key = await db.scalar(select(Photo.thumb_key).where(Photo.id == f.cover_photo_id))
        if cover_key is None:
            cover_key = await db.scalar(
                select(Photo.thumb_key)
                .where(Photo.folder_id == f.id, Photo.thumb_key.is_not(None))
                .order_by(Photo.position)
                .limit(1)
            )
        covers[f.id] = _url(cover_key)
    return [
        schemas.FolderOut(
            id=f.id,
            name=f.name,
            function_id=f.function_id,
            position=f.position,
            hidden=f.hidden,
            photo_count=int(counts.get(f.id, 0)),
            cover_url=covers[f.id],
            drive_connection_id=f.drive_connection_id,
        )
        for f in folders
    ]


async def create_folder(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, data: schemas.FolderIn
) -> schemas.FolderOut:
    ctx.require(Capability.MEDIA_MANAGE)
    order = await order_for_media(db, ctx, order_id, write=True)
    position = await db.scalar(
        select(func.coalesce(func.max(Folder.position), -1) + 1).where(Folder.order_id == order.id)
    )
    folder = Folder(studio_id=ctx.studio_id, order_id=order.id, name=data.name, position=int(position or 0))
    db.add(folder)
    await db.commit()
    return schemas.FolderOut(
        id=folder.id,
        name=folder.name,
        function_id=None,
        position=folder.position,
        hidden=False,
        photo_count=0,
        cover_url=None,
    )


async def update_folder(
    db: AsyncSession, ctx: StudioContext, folder_id: uuid.UUID, data: schemas.FolderUpdate
) -> None:
    ctx.require(Capability.MEDIA_MANAGE)
    folder = await _folder(db, ctx, folder_id, write=True)
    changes = data.model_dump(exclude_unset=True)
    if "drive_connection_id" in changes:
        if changes["drive_connection_id"] is not None:
            await _own_connection(db, ctx, changes["drive_connection_id"])
        folder.drive_connection_id = changes.pop("drive_connection_id")
    for field, value in changes.items():
        if value is not None:
            setattr(folder, field, value)
    await db.commit()


async def delete_folder(db: AsyncSession, ctx: StudioContext, folder_id: uuid.UUID) -> None:
    ctx.require(Capability.MEDIA_MANAGE)
    folder = await _folder(db, ctx, folder_id, write=True)
    if await db.scalar(select(Photo.id).where(Photo.folder_id == folder.id).limit(1)):
        raise ConflictError("Move or delete the photos in this folder first.", code="folder_not_empty")
    await db.delete(folder)
    await db.commit()


# --- uploads -------------------------------------------------------------------------------


def _classify(file: schemas.FileIn) -> tuple[bool, str] | str:
    """Returns (is_raw, content_type) or a rejection reason."""
    name = file.filename.lower()
    ext = name[name.rfind(".") :] if "." in name else ""
    if ext in RAW_EXTENSIONS:
        return True, "application/octet-stream"
    if file.content_type in IMAGE_TYPES:
        return False, file.content_type
    return f"{file.filename}: only JPEG, PNG, WebP and camera RAW files can be uploaded"


async def start_uploads(
    db: AsyncSession, ctx: StudioContext, folder_id: uuid.UUID, data: schemas.UploadBatchIn
) -> schemas.UploadBatchOut:
    folder = await _folder(db, ctx, folder_id, write=True)
    from app.features.subscriptions.service import require_active

    await require_active(db, ctx.studio)
    settings = get_settings()
    storage = get_storage()
    position = int(
        await db.scalar(
            select(func.coalesce(func.max(Photo.position), -1) + 1).where(Photo.folder_id == folder.id)
        )
        or 0
    )
    tickets: list[schemas.UploadTicket] = []
    rejected: list[str] = []
    for file in data.files:
        kind = _classify(file)
        if isinstance(kind, str):
            rejected.append(kind)
            continue
        if file.size_bytes > settings.upload_max_bytes:
            rejected.append(f"{file.filename}: larger than {settings.upload_max_bytes // (1024 * 1024)} MB")
            continue
        is_raw, content_type = kind
        photo = Photo(
            studio_id=ctx.studio_id,
            order_id=folder.order_id,
            folder_id=folder.id,
            original_filename=_SAFE_NAME.sub("_", file.filename)[:255],
            content_type=content_type,
            size_bytes=file.size_bytes,
            is_raw=is_raw,
            status=PhotoStatus.UPLOADING,
            position=position,
            uploaded_by=ctx.user.id,
        )
        position += 1
        db.add(photo)
        await db.flush()
        photo.staging_key = f"studios/{ctx.studio_id}/staging/{photo.id.hex}"
        signed = storage.presign_upload(photo.staging_key, content_type, file.size_bytes)
        tickets.append(
            schemas.UploadTicket(
                photo_id=photo.id,
                filename=file.filename,
                upload_url=signed.url,
                method=signed.method,
                headers=signed.headers,
            )
        )
    await db.commit()
    return schemas.UploadBatchOut(tickets=tickets, rejected=rejected)


async def complete_upload(db: AsyncSession, ctx: StudioContext, photo_id: uuid.UUID) -> schemas.PhotoOut:
    """Verifies the object arrived intact and is what it claims, then starts processing."""
    photo = await db.scalar(select(Photo).where(Photo.id == photo_id, Photo.studio_id == ctx.studio_id))
    if photo is None:
        raise NotFoundError("Photo not found.")
    await order_for_media(db, ctx, photo.order_id, write=True)
    if photo.status != PhotoStatus.UPLOADING:
        return photo_out(photo)
    storage = get_storage()
    assert photo.staging_key
    info = await storage.head(photo.staging_key)
    if info is None:
        raise UnprocessableError("The file didn't arrive. Upload it again.", code="upload_missing")
    if info.size != photo.size_bytes or (
        not photo.is_raw and sniff_image(await storage.read_prefix(photo.staging_key, 16)) is None
    ):
        await storage.delete(photo.staging_key)
        await db.delete(photo)
        await db.commit()
        raise UnprocessableError("That file isn't a valid image.", code="invalid_image")
    photo.status = PhotoStatus.PROCESSING
    await db.commit()
    await enqueue("media.process_photo", lock=f"process:{photo.id}", photo_id=str(photo.id))
    await db.refresh(photo)
    return photo_out(photo)


def photo_out(p: Photo) -> schemas.PhotoOut:
    return schemas.PhotoOut(
        id=p.id,
        folder_id=p.folder_id,
        original_filename=p.original_filename,
        is_raw=p.is_raw,
        status=PhotoStatus(p.status),
        error=p.error,
        width=p.width,
        height=p.height,
        taken_at=p.taken_at,
        thumb_url=_url(p.thumb_key),
        display_url=_url(p.display_key),
        drive_status=DriveSync(p.drive_status),
        size_bytes=p.size_bytes,
    )


async def list_photos(
    db: AsyncSession, ctx: StudioContext, folder_id: uuid.UUID, limit: int, offset: int
) -> schemas.PhotoPage:
    folder = await _folder(db, ctx, folder_id, write=False)
    query = select(Photo).where(Photo.folder_id == folder.id, Photo.status != PhotoStatus.UPLOADING)
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = await db.scalars(query.order_by(Photo.position, Photo.created_at).limit(limit).offset(offset))
    return schemas.PhotoPage(items=[photo_out(p) for p in rows], total=total or 0, limit=limit, offset=offset)


async def delete_photo(db: AsyncSession, ctx: StudioContext, photo_id: uuid.UUID) -> None:
    """Removes the photo from the gallery and our storage. The original in Drive is never deleted."""
    ctx.require(Capability.MEDIA_MANAGE)
    photo = await db.scalar(select(Photo).where(Photo.id == photo_id, Photo.studio_id == ctx.studio_id))
    if photo is None:
        raise NotFoundError("Photo not found.")
    storage = get_storage()
    for key in (photo.staging_key, photo.thumb_key, photo.display_key):
        if key:
            await storage.delete(key)
    await db.delete(photo)
    audit.record(
        db,
        "photo.deleted",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="photo",
        entity_id=photo_id,
    )
    await db.commit()


# --- Drive connection ------------------------------------------------------------------------


async def _own_connection(db: AsyncSession, ctx: StudioContext, connection_id: uuid.UUID) -> DriveConnection:
    conn = await db.get(DriveConnection, connection_id)
    if conn is None or conn.studio_id != ctx.studio_id:
        raise NotFoundError("Drive account not found.")
    return conn


async def drive_status(db: AsyncSession, ctx: StudioContext) -> schemas.DriveStatusOut:
    accounts = (
        await db.scalars(
            select(DriveConnection)
            .where(DriveConnection.studio_id == ctx.studio_id)
            .order_by(DriveConnection.is_default.desc(), DriveConnection.created_at)
        )
    ).all()
    conn = accounts[0] if accounts else None
    waiting = await db.scalar(
        select(func.count())
        .select_from(Photo)
        .where(
            Photo.studio_id == ctx.studio_id,
            Photo.drive_status.in_([DriveSync.WAITING, DriveSync.NOT_CONNECTED, DriveSync.PENDING]),
        )
    )
    settings = get_settings()
    return schemas.DriveStatusOut(
        configured=bool(settings.google_client_id and settings.google_client_secret),
        connected=any(a.status == DriveStatus.ACTIVE for a in accounts),
        status=DriveStatus(conn.status) if conn else None,
        google_email=conn.google_email if conn else None,
        last_error=conn.last_error if conn else None,
        waiting_photos=int(waiting or 0),
        accounts=[
            schemas.DriveAccountOut(
                id=a.id,
                google_email=a.google_email,
                status=DriveStatus(a.status),
                is_default=a.is_default,
                last_error=a.last_error,
            )
            for a in accounts
        ],
    )


def drive_connect_url(ctx: StudioContext) -> str:
    ctx.require(Capability.MEDIA_MANAGE)
    settings = get_settings()
    google_drive.require_configured(settings)
    state = security.sign_payload(
        settings.secret_key.get_secret_value(),
        {"studio": str(ctx.studio_id), "user": str(ctx.user.id)},
        ttl_seconds=600,
    )
    return google_drive.consent_url(settings, state=state)


async def drive_callback(db: AsyncSession, code: str, state: str, user_id: uuid.UUID) -> uuid.UUID:
    settings = get_settings()
    payload = security.verify_signed_payload(settings.secret_key.get_secret_value(), state)
    if payload is None or payload.get("user") != str(user_id):
        raise UnprocessableError("The Drive connection link expired. Try again.", code="drive_state")
    studio_id = uuid.UUID(str(payload["studio"]))
    grant = await google_drive.exchange_code(settings, code)
    # Reconnecting the same Google account updates it; another account is added alongside.
    conn = await db.scalar(
        select(DriveConnection).where(
            DriveConnection.studio_id == studio_id, DriveConnection.google_email == grant.email
        )
    )
    if conn is None:
        has_default = await db.scalar(
            select(DriveConnection.id).where(
                DriveConnection.studio_id == studio_id, DriveConnection.is_default.is_(True)
            )
        )
        conn = DriveConnection(
            studio_id=studio_id, refresh_token_encrypted="", is_default=has_default is None
        )
        db.add(conn)
    conn.refresh_token_encrypted = crypto.encrypt(grant.refresh_token)
    conn.google_email = grant.email
    conn.status = DriveStatus.ACTIVE
    conn.last_error = None
    conn.connected_by = user_id
    audit.record(db, "drive.connected", actor_user_id=user_id, studio_id=studio_id)
    await db.commit()
    from app.features.media.drive import requeue_waiting

    await requeue_waiting(studio_id)
    return studio_id


async def disconnect_drive(
    db: AsyncSession, ctx: StudioContext, connection_id: uuid.UUID | None = None
) -> None:
    """Disconnects one Drive account (the default when none is given). Originals already there stay
    in the studio's Drive; bookings and folders that used it fall back to the default Drive."""
    ctx.require(Capability.MEDIA_MANAGE)
    if connection_id:
        conn: DriveConnection | None = await _own_connection(db, ctx, connection_id)
    else:
        conn = await db.scalar(
            select(DriveConnection)
            .where(DriveConnection.studio_id == ctx.studio_id)
            .order_by(DriveConnection.is_default.desc(), DriveConnection.created_at)
            .limit(1)
        )
    if conn is None:
        return
    was_default = conn.is_default
    await db.delete(conn)
    await db.flush()
    if was_default:
        nxt = await db.scalar(
            select(DriveConnection)
            .where(DriveConnection.studio_id == ctx.studio_id)
            .order_by(DriveConnection.created_at)
            .limit(1)
        )
        if nxt is not None:
            nxt.is_default = True
    audit.record(db, "drive.disconnected", actor_user_id=ctx.user.id, studio_id=ctx.studio_id)
    await db.commit()


async def set_default_drive(db: AsyncSession, ctx: StudioContext, connection_id: uuid.UUID) -> None:
    ctx.require(Capability.MEDIA_MANAGE)
    target = await _own_connection(db, ctx, connection_id)
    for conn in (
        await db.scalars(select(DriveConnection).where(DriveConnection.studio_id == ctx.studio_id))
    ).all():
        conn.is_default = conn.id == target.id
    await db.commit()


async def get_order_drive(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> schemas.OrderDriveOut:
    order = await order_for_media(db, ctx, order_id, write=False)
    return schemas.OrderDriveOut(connection_id=order.drive_connection_id)


async def set_order_drive(
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, data: schemas.OrderDriveIn
) -> schemas.OrderDriveOut:
    """Which Drive this booking's new originals go to (folders can override it)."""
    ctx.require(Capability.MEDIA_MANAGE)
    order = await order_for_media(db, ctx, order_id, write=True)
    if data.connection_id is not None:
        await _own_connection(db, ctx, data.connection_id)
    order.drive_connection_id = data.connection_id
    await db.commit()
    return schemas.OrderDriveOut(connection_id=order.drive_connection_id)


async def import_from_drive(
    db: AsyncSession, ctx: StudioContext, folder_id: uuid.UUID, data: schemas.DriveImportIn
) -> schemas.DriveImportOut:
    """Queues files the user picked in Google Picker; they're copied into staging and processed."""
    folder = await _folder(db, ctx, folder_id, write=True)
    active = await db.scalar(
        select(DriveConnection.id).where(
            DriveConnection.studio_id == ctx.studio_id, DriveConnection.status == DriveStatus.ACTIVE
        )
    )
    if active is None:
        raise ConflictError("Connect Google Drive first.", code="drive_not_connected")
    for file_id in dict.fromkeys(data.file_ids):
        await enqueue(
            "media.import_from_drive",
            lock=f"import:{folder.id}:{file_id}",
            studio_id=str(ctx.studio_id),
            folder_id=str(folder.id),
            drive_file_id=file_id,
            user_id=str(ctx.user.id),
        )
    return schemas.DriveImportOut(queued=len(set(data.file_ids)))
