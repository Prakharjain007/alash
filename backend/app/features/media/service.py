"""Photo folders, uploads (signed direct-to-storage), photo lists and the Drive connection.

Owners and managers manage every booking's photos (MEDIA_MANAGE). Photographers and editors
can upload to, and view, bookings they're assigned to (MEDIA_UPLOAD).
"""

import re
import uuid
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import crypto, security
from app.core.config import get_settings
from app.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ServiceUnavailableError,
    UnprocessableError,
)
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.bookings.models import EventFunction, FunctionStaff, Order
from app.features.media import schemas
from app.features.media.models import (
    DRIVE_ORDER,
    DriveConnection,
    DriveStatus,
    DriveSync,
    Folder,
    Photo,
    PhotoStatus,
)
from app.features.studios.dependencies import StudioContext
from app.integrations import google_drive
from app.integrations.storage import MultipartUploadGone, UploadedPart, get_storage, sniff_image
from app.jobs.queue import enqueue

log = structlog.get_logger(__name__)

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
        from app.features.bookings.models import OrderEditor

        assigned = await db.scalar(
            select(OrderEditor.order_id).where(
                OrderEditor.order_id == order.id, OrderEditor.membership_id == ctx.membership.id
            )
        )
    if assigned is None:
        raise NotFoundError("Booking not found.")
    if write and await _delivered_lock(db, order.id):
        raise ConflictError(
            "This gallery is marked as delivered, so uploads are locked. Ask the studio owner.",
            code="uploads_locked",
        )
    if write and await _selection_submitted(db, order.id):
        # Once the couple has submitted, new photos would land after they chose. Owners and
        # managers can still upload, or reopen the selection to let the team add more.
        raise ConflictError(
            "The couple has submitted their selection, so uploads are locked. "
            "Ask the studio owner to reopen it.",
            code="uploads_locked",
        )
    return order


async def _delivered_lock(db: AsyncSession, order_id: uuid.UUID) -> bool:
    """The studio marked the gallery as delivered: only owners and managers change its photos."""
    from app.features.gallery.models import Gallery

    return bool(await db.scalar(select(Gallery.uploads_locked).where(Gallery.order_id == order_id)))


async def _selection_submitted(db: AsyncSession, order_id: uuid.UUID) -> bool:
    from app.features.gallery.models import Gallery, Selector

    return bool(
        await db.scalar(
            select(Selector.id)
            .join(Gallery, Gallery.id == Selector.gallery_id)
            .where(
                Gallery.order_id == order_id,
                Selector.is_primary.is_(True),
                Selector.submitted_at.is_not(None),
            )
            .limit(1)
        )
    )


async def _folder(db: AsyncSession, ctx: StudioContext, folder_id: uuid.UUID, *, write: bool) -> Folder:
    folder = await db.scalar(select(Folder).where(Folder.id == folder_id, Folder.studio_id == ctx.studio_id))
    if folder is None:
        raise NotFoundError("Folder not found.")
    await _folder_access(db, ctx, folder, write=write)
    return folder


async def _folder_access(db: AsyncSession, ctx: StudioContext, folder: Folder, *, write: bool) -> None:
    if folder.share_id is not None:
        from app.features.shares.service import share_for_media

        await share_for_media(db, ctx, folder.share_id)
        return
    assert folder.order_id is not None
    await order_for_media(db, ctx, folder.order_id, write=write)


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
    db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID, data: schemas.FolderIn, *, hidden: bool = False
) -> schemas.FolderOut:
    ctx.require(Capability.MEDIA_MANAGE)
    order = await order_for_media(db, ctx, order_id, write=True)
    position = await db.scalar(
        select(func.coalesce(func.max(Folder.position), -1) + 1).where(Folder.order_id == order.id)
    )
    folder = Folder(
        studio_id=ctx.studio_id, order_id=order.id, name=data.name, position=int(position or 0), hidden=hidden
    )
    db.add(folder)
    await db.commit()
    return schemas.FolderOut(
        id=folder.id,
        name=folder.name,
        function_id=None,
        position=folder.position,
        hidden=folder.hidden,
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
    if folder.share_id is not None:
        # A share's originals go straight from the browser to Drive (shares.service.start_uploads).
        raise ConflictError("Add photos to a share from its own page.", code="share_folder")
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
            share_id=folder.share_id,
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
        with _storage_errors():
            upload_id = await storage.create_multipart(photo.staging_key, content_type)
        plan = _UploadPlan(photo.id, upload_id, settings.upload_part_bytes, file.size_bytes)
        tickets.append(
            schemas.UploadTicket(
                photo_id=photo.id,
                filename=file.filename,
                upload_token=plan.token(),
                part_size=plan.part_size,
                part_count=plan.part_count,
                parts=plan.urls(photo.staging_key, range(1, plan.part_count + 1)),
            )
        )
    await db.commit()
    return schemas.UploadBatchOut(tickets=tickets, rejected=rejected)


# --- resumable (multipart) uploads ---------------------------------------------------------------


@contextmanager
def _storage_errors() -> Iterator[None]:
    """Storage hiccups answer 503 `storage_unavailable` (the browser retries), never a bare 500."""
    from botocore.exceptions import BotoCoreError, ClientError

    try:
        yield
    except (BotoCoreError, ClientError, OSError) as exc:
        log.warning("storage_error", error=type(exc).__name__)
        raise ServiceUnavailableError(
            "Photo storage didn't answer. The upload will try again.", code="storage_unavailable"
        ) from exc


@dataclass(frozen=True)
class _UploadPlan:
    """What the signed upload token carries: which multipart upload belongs to which photo."""

    photo_id: uuid.UUID
    upload_id: str
    part_size: int
    size_bytes: int

    @property
    def part_count(self) -> int:
        return max(1, -(-self.size_bytes // self.part_size))

    def token(self) -> str:
        settings = get_settings()
        payload = {"p": str(self.photo_id), "u": self.upload_id, "ps": self.part_size, "s": self.size_bytes}
        return security.sign_payload(
            settings.secret_key.get_secret_value(), payload, settings.upload_resume_seconds
        )

    @classmethod
    def from_token(cls, token: str, photo: Photo) -> _UploadPlan:
        payload = security.verify_signed_payload(get_settings().secret_key.get_secret_value(), token)
        if payload is None or payload.get("p") != str(photo.id) or payload.get("s") != photo.size_bytes:
            raise ConflictError("This upload can't be resumed. Start it again.", code="upload_expired")
        return cls(photo.id, str(payload["u"]), int(payload["ps"]), photo.size_bytes)

    def part_bytes(self, number: int) -> int:
        return min(self.part_size, self.size_bytes - (number - 1) * self.part_size)

    def urls(self, key: str, numbers: Iterable[int]) -> list[schemas.PartUrl]:
        storage = get_storage()
        return [
            schemas.PartUrl(
                part_number=n, url=storage.presign_part(key, self.upload_id, n, self.part_bytes(n))
            )
            for n in numbers
        ]

    def whole(self, parts: list[UploadedPart]) -> bool:
        """Every part is there at its expected size."""
        sizes = {p.number: p.size for p in parts}
        return all(sizes.get(n) == self.part_bytes(n) for n in range(1, self.part_count + 1))


async def _uploading_photo(db: AsyncSession, ctx: StudioContext, photo_id: uuid.UUID, *, lock: bool) -> Photo:
    query = select(Photo).where(Photo.id == photo_id, Photo.studio_id == ctx.studio_id)
    photo = await db.scalar(query.with_for_update() if lock else query)
    if photo is None:
        raise NotFoundError("Photo not found.")
    # An upload already started may finish.
    if photo.share_id is not None:
        from app.features.shares.service import share_for_media

        await share_for_media(db, ctx, photo.share_id)
    else:
        assert photo.order_id is not None
        await order_for_media(db, ctx, photo.order_id, write=False)
    return photo


async def resume_upload(
    db: AsyncSession, ctx: StudioContext, photo_id: uuid.UUID, data: schemas.ResumeIn
) -> schemas.ResumeOut:
    """Parts storage already holds, and fresh signed URLs for the rest (after a reload, a lost
    connection or expired URLs). Safe to call any number of times."""
    photo = await _uploading_photo(db, ctx, photo_id, lock=False)
    plan = _UploadPlan.from_token(data.upload_token, photo)
    if photo.status != PhotoStatus.UPLOADING:
        all_parts = list(range(1, plan.part_count + 1))
        return schemas.ResumeOut(
            photo_id=photo.id,
            completed=True,
            part_size=plan.part_size,
            part_count=plan.part_count,
            done_parts=all_parts,
            parts=[],
        )
    assert photo.staging_key
    storage = get_storage()
    try:
        with _storage_errors():
            parts = await storage.list_parts(photo.staging_key, plan.upload_id)
    except MultipartUploadGone:
        with _storage_errors():
            joined = await storage.head(photo.staging_key)
        if joined is None:  # aborted or expired: the browser starts this file again
            raise ConflictError("This upload has ended. Start it again.", code="upload_expired") from None
        parts = [UploadedPart(n, plan.part_bytes(n), "") for n in range(1, plan.part_count + 1)]
    done = sorted(p.number for p in parts if p.size == plan.part_bytes(p.number))
    missing = [n for n in range(1, plan.part_count + 1) if n not in done]
    return schemas.ResumeOut(
        photo_id=photo.id,
        completed=False,
        part_size=plan.part_size,
        part_count=plan.part_count,
        done_parts=done,
        parts=plan.urls(photo.staging_key, missing),
    )


async def abort_upload(
    db: AsyncSession, ctx: StudioContext, photo_id: uuid.UUID, data: schemas.ResumeIn
) -> None:
    """The studio discards an unfinished upload: its parts and hidden photo row go. A photo that
    already finished is never touched here (deleting photos is MEDIA_MANAGE's job)."""
    photo = await _uploading_photo(db, ctx, photo_id, lock=True)
    if photo.status != PhotoStatus.UPLOADING:
        return
    plan = _UploadPlan.from_token(data.upload_token, photo)
    assert photo.staging_key
    with _storage_errors():
        await get_storage().abort_multipart(photo.staging_key, plan.upload_id)
        await get_storage().delete(photo.staging_key)
    await db.delete(photo)
    await db.commit()


async def complete_upload(
    db: AsyncSession, ctx: StudioContext, photo_id: uuid.UUID, data: schemas.ResumeIn
) -> schemas.PhotoOut:
    """Joins the parts, verifies the file is whole and what it claims, then starts processing.
    Idempotent: a repeated call (a retry after a lost answer) returns the photo as it is."""
    photo = await _uploading_photo(db, ctx, photo_id, lock=True)  # parallel retries queue here
    if photo.status != PhotoStatus.UPLOADING:
        return photo_out(photo)
    plan = _UploadPlan.from_token(data.upload_token, photo)
    storage = get_storage()
    assert photo.staging_key
    try:
        with _storage_errors():
            parts = await storage.list_parts(photo.staging_key, plan.upload_id)
        if not plan.whole(parts):
            missing = [n for n in range(1, plan.part_count + 1) if n not in {p.number for p in parts}]
            raise UnprocessableError(
                "Some of the file hasn't arrived yet.", code="upload_incomplete", details={"missing": missing}
            )
        with _storage_errors():
            await storage.complete_multipart(
                photo.staging_key, plan.upload_id, sorted(parts, key=lambda p: p.number)
            )
    except MultipartUploadGone:
        pass  # already joined by an earlier call, or gone: head() below decides
    with _storage_errors():
        info = await storage.head(photo.staging_key)
    if info is None:
        raise ConflictError("This upload has ended. Start it again.", code="upload_expired")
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


async def folder_summary(db: AsyncSession, ctx: StudioContext, folder_id: uuid.UUID) -> schemas.FolderSummary:
    """Counts only (no images): how many photos arrived, are processed, failed, and reached Drive.
    One grouped query, so it stays cheap for folders of thousands of photos."""
    folder = await _folder(db, ctx, folder_id, write=False)
    rows = (
        await db.execute(
            select(Photo.status, Photo.drive_status, func.count())
            .where(Photo.folder_id == folder.id, Photo.status != PhotoStatus.UPLOADING)
            .group_by(Photo.status, Photo.drive_status)
        )
    ).all()
    by_status: dict[str, int] = {}
    by_drive: dict[str, int] = {}
    for photo_status, drive_status, n in rows:
        by_status[photo_status] = by_status.get(photo_status, 0) + n
        by_drive[drive_status] = by_drive.get(drive_status, 0) + n
    failed = list(
        await db.scalars(
            select(Photo)
            .where(Photo.folder_id == folder.id, Photo.status == PhotoStatus.FAILED)
            .order_by(Photo.position)
            .limit(50)
        )
    )
    return schemas.FolderSummary(
        total=sum(by_status.values()),
        ready=by_status.get(PhotoStatus.READY, 0),
        processing=by_status.get(PhotoStatus.PROCESSING, 0),
        failed=by_status.get(PhotoStatus.FAILED, 0),
        in_drive=by_drive.get(DriveSync.DONE, 0),
        drive_waiting=sum(by_drive.get(s, 0) for s in (DriveSync.PENDING, DriveSync.WAITING)),
        drive_failed=by_drive.get(DriveSync.FAILED, 0),
        drive_not_connected=by_drive.get(DriveSync.NOT_CONNECTED, 0),
        failed_photos=[
            schemas.FailedPhoto(id=p.id, filename=p.original_filename, error=p.error) for p in failed
        ],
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


async def _refresh_stale_quotas(db: AsyncSession, accounts: Iterable[DriveConnection]) -> None:
    """Best effort: Google's storage figures for accounts not checked in the last few minutes."""
    from app.features.media import drive

    settings = get_settings()
    if not (settings.google_client_id and settings.google_client_secret):
        return
    cutoff = datetime.now(UTC) - QUOTA_FRESH
    changed = False
    for conn in accounts:
        if conn.status != DriveStatus.ACTIVE or (conn.quota_checked_at and conn.quota_checked_at > cutoff):
            continue
        token = drive._token(conn)
        if not token:
            continue
        try:
            async with google_drive.DriveClient(settings, token) as client:
                await drive.refresh_quota(conn, client)
            changed = True
        except google_drive.ANY_ERROR:
            continue
    if changed:
        await db.commit()


async def drive_status(db: AsyncSession, ctx: StudioContext) -> schemas.DriveStatusOut:
    accounts = (
        await db.scalars(
            select(DriveConnection).where(DriveConnection.studio_id == ctx.studio_id).order_by(*DRIVE_ORDER)
        )
    ).all()
    await _refresh_stale_quotas(db, accounts)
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
        accounts=[_account_out(a) for a in accounts],
        spillover=ctx.studio.drive_spillover,
    )


def _account_out(a: DriveConnection) -> schemas.DriveAccountOut:
    from app.features.media.drive import free_bytes

    return schemas.DriveAccountOut(
        id=a.id,
        google_email=a.google_email,
        status=DriveStatus(a.status),
        is_default=a.is_default,
        last_error=a.last_error,
        quota_limit=a.quota_limit,
        quota_used=a.quota_used,
        free_bytes=free_bytes(a),
        full=a.full_since is not None,
        quota_checked_at=a.quota_checked_at,
    )


async def set_drive_settings(db: AsyncSession, ctx: StudioContext, data: schemas.DriveSettingsIn) -> None:
    ctx.require(Capability.MEDIA_MANAGE)
    ctx.studio.drive_spillover = data.spillover
    audit.record(
        db,
        "drive.settings_updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        data={"spillover": data.spillover},
    )
    await db.commit()


QUOTA_FRESH = timedelta(minutes=10)


async def drive_space(db: AsyncSession, ctx: StudioContext, folder_id: uuid.UUID) -> schemas.DriveSpaceOut:
    """Where this folder's new originals go and the room left there (asks Google if the figures are old)."""
    from app.features.media import drive

    folder = await _folder(db, ctx, folder_id, write=False)
    order = await db.get_one(Order, folder.order_id) if folder.order_id else None
    found = await drive.resolve_connection(db, ctx.studio_id, order, folder)
    conn = found[0] if found else None
    stale = conn is not None and (
        conn.quota_checked_at is None or conn.quota_checked_at < datetime.now(UTC) - QUOTA_FRESH
    )
    if found and stale:
        settings = get_settings()
        if settings.google_client_id and settings.google_client_secret:
            try:
                async with google_drive.DriveClient(settings, found[1]) as client:
                    await drive.refresh_quota(found[0], client)
                await db.commit()
            except (
                google_drive.DriveAuthError,
                google_drive.DriveQuotaError,
                google_drive.DriveTransientError,
            ):
                await db.rollback()
    others = (
        await db.scalars(
            select(DriveConnection)
            .where(
                DriveConnection.studio_id == ctx.studio_id,
                DriveConnection.status == DriveStatus.ACTIVE,
                DriveConnection.id != (conn.id if conn else None),
            )
            .order_by(*DRIVE_ORDER)
        )
    ).all()
    return schemas.DriveSpaceOut(
        connection_id=conn.id if conn else None,
        google_email=conn.google_email if conn else None,
        free_bytes=drive.free_bytes(conn) if conn else None,
        full=bool(conn and conn.full_since),
        checked_at=conn.quota_checked_at if conn else None,
        spillover=ctx.studio.drive_spillover,
        others=[
            schemas.DriveRoom(
                id=o.id,
                google_email=o.google_email,
                free_bytes=drive.free_bytes(o),
                full=o.full_since is not None,
            )
            for o in others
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
        last = await db.scalar(
            select(func.max(DriveConnection.position)).where(DriveConnection.studio_id == studio_id)
        )
        conn = DriveConnection(
            studio_id=studio_id,
            refresh_token_encrypted="",
            is_default=has_default is None,
            position=0 if last is None else last + 1,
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
            .order_by(*DRIVE_ORDER)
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
            .order_by(*DRIVE_ORDER)
            .limit(1)
        )
        if nxt is not None:
            nxt.is_default = True
    audit.record(db, "drive.disconnected", actor_user_id=ctx.user.id, studio_id=ctx.studio_id)
    await db.commit()


async def set_default_drive(db: AsyncSession, ctx: StudioContext, connection_id: uuid.UUID) -> None:
    ctx.require(Capability.MEDIA_MANAGE)
    target = await _own_connection(db, ctx, connection_id)
    # The active Drive moves to the top; the others keep their order behind it.
    rest = (
        await db.scalars(
            select(DriveConnection)
            .where(DriveConnection.studio_id == ctx.studio_id, DriveConnection.id != target.id)
            .order_by(*DRIVE_ORDER)
        )
    ).all()
    for n, conn in enumerate([target, *rest]):
        conn.position = n
        conn.is_default = conn is target
    await db.commit()


async def set_drive_order(db: AsyncSession, ctx: StudioContext, data: schemas.DriveOrderIn) -> None:
    """The studio's Drives in the order they are used: the first is active (new originals go there);
    when one is full, the next with room takes over. Every connected account must be listed once."""
    ctx.require(Capability.MEDIA_MANAGE)
    conns = {
        c.id: c
        for c in (
            await db.scalars(select(DriveConnection).where(DriveConnection.studio_id == ctx.studio_id))
        ).all()
    }
    if len(set(data.ids)) != len(data.ids) or set(data.ids) != set(conns):
        raise UnprocessableError(
            "The list of Drives changed. Reload the page and try again.", code="drive_order"
        )
    for n, conn_id in enumerate(data.ids):
        conns[conn_id].position = n
        conns[conn_id].is_default = n == 0
    audit.record(
        db,
        "drive.order_updated",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        data={"ids": [str(i) for i in data.ids]},
    )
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
