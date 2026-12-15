"""Scoped desktop access to booking summaries and private photo uploads."""

import uuid
from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy import select

from app.core import security
from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError, UnauthorizedError
from app.core.pagination import Page, PageParams, page_params
from app.core.permissions import Capability
from app.features.auth import service as auth
from app.features.auth.dependencies import CurrentSession, DbSession
from app.features.bookings import service as bookings
from app.features.bookings import storage
from app.features.bookings.models import Order
from app.features.gallery.models import Gallery, Mark, Pick, Selector
from app.features.media import schemas, service, uploads
from app.features.media.models import Folder, Photo
from app.features.studios.dependencies import CurrentStudio, StudioContext, studio_context

router = APIRouter(prefix="/cull", tags=["desktop cull"])
_GRANT_SECONDS = 8 * 3600


def grant_key() -> str:
    return "desktop-cull:" + get_settings().secret_key.get_secret_value()


class CullConnectionOut(BaseModel):
    token: str


@router.post("/connection")
async def connect(ctx: CurrentSession, studio: CurrentStudio, response: Response) -> CullConnectionOut:
    studio.require(Capability.MEDIA_MANAGE)
    studio.require(Capability.BOOKINGS_READ_ALL)
    response.headers["Cache-Control"] = "no-store"
    return CullConnectionOut(
        token=security.sign_payload(
            grant_key(), {"session": str(ctx.session.id), "studio": str(studio.studio_id)}, _GRANT_SECONDS
        )
    )


async def cull_studio(request: Request, db: DbSession) -> StudioContext:
    header = request.headers.get("authorization", "")
    if not header.startswith("Bearer ") or len(header) > 2048:
        raise UnauthorizedError("Connect Slate Cull from your booking's Photos tab.")
    payload = security.verify_signed_payload(grant_key(), header[7:])
    if payload is None:
        raise UnauthorizedError("Your Slate Cull connection expired. Copy a new connection code.")
    ctx = await auth.resolve_session_id(db, uuid.UUID(payload["session"]))
    if ctx is None or str(ctx.session.active_studio_id) != payload["studio"]:
        raise UnauthorizedError("Reconnect Slate Cull from the active studio in your browser.")
    studio = await studio_context(ctx, db)
    studio.require(Capability.MEDIA_MANAGE)
    studio.require(Capability.BOOKINGS_READ_ALL)
    return studio


CullStudio = Annotated[StudioContext, Depends(cull_studio)]


class CullBookingOut(BaseModel):
    id: uuid.UUID
    number: str
    title: str
    client_name: str
    first_date: date | None


@router.get("/bookings")
async def list_bookings(
    studio: CullStudio,
    db: DbSession,
    response: Response,
    page: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=150)] = None,
) -> Page[CullBookingOut]:
    response.headers["Cache-Control"] = "no-store"
    result = await bookings.list_orders(db, studio, page, status=None, q=q, date_from=None, date_to=None)
    return Page[CullBookingOut](
        items=[CullBookingOut.model_validate(item, from_attributes=True) for item in result.items],
        total=result.total,
        limit=result.limit,
        offset=result.offset,
    )


class CullFolderOut(BaseModel):
    id: uuid.UUID


class CullAlbumPhoto(BaseModel):
    id: uuid.UUID
    filename: str
    folder: str


class CullAlbumSelection(BaseModel):
    submitted_at: datetime | None
    photos: list[CullAlbumPhoto]


@router.get("/bookings/{order_id}/album")
async def album_selection(
    order_id: uuid.UUID,
    studio: CullStudio,
    db: DbSession,
    response: Response,
) -> CullAlbumSelection:
    await service.order_for_media(db, studio, order_id, write=False)
    response.headers["Cache-Control"] = "no-store"
    selector = await db.scalar(
        select(Selector)
        .join(Gallery, Gallery.id == Selector.gallery_id)
        .where(Gallery.order_id == order_id, Selector.is_primary.is_(True))
    )
    if selector is None or selector.submitted_at is None:
        return CullAlbumSelection(submitted_at=None, photos=[])
    rows = await db.execute(
        select(Photo.id, Photo.original_filename, Folder.name)
        .join(Pick, Pick.photo_id == Photo.id)
        .join(Folder, Folder.id == Photo.folder_id)
        .where(Pick.selector_id == selector.id, Pick.mark == Mark.SELECTED, Photo.order_id == order_id)
        .order_by(Pick.updated_at, Pick.id)
    )
    return CullAlbumSelection(
        submitted_at=selector.submitted_at,
        photos=[CullAlbumPhoto(id=pid, filename=filename, folder=folder) for pid, filename, folder in rows],
    )


@router.post("/bookings/{order_id}/folder")
async def private_folder(
    order_id: uuid.UUID,
    body: schemas.FolderIn,
    studio: CullStudio,
    db: DbSession,
) -> CullFolderOut:
    order = await service.order_for_media(db, studio, order_id, write=True)
    await db.execute(select(Order.id).where(Order.id == order.id).with_for_update())
    name = ("Slate Cull · " + body.name)[:120].rstrip()
    existing = await db.scalar(
        select(Folder.id)
        .where(Folder.order_id == order.id, Folder.hidden.is_(True), Folder.name == name)
        .order_by(Folder.created_at)
        .limit(1)
    )
    if existing is not None:
        return CullFolderOut(id=existing)
    folder = await service.create_folder(db, studio, order_id, schemas.FolderIn(name=name), hidden=True)
    return CullFolderOut(id=folder.id)


@router.put("/bookings/{order_id}/storage")
async def report_storage(
    order_id: uuid.UUID, body: storage.StorageIn, studio: CullStudio, db: DbSession
) -> storage.StorageOut:
    """Where the culled originals sit on this computer, so the booking page shows the disk and folder."""
    return await storage.set_storage(db, studio, order_id, body, source="cull")


_UPDATE = "Update Slate Cull to upload: photos now go straight to the studio's Google Drive."


@router.post("/folders/{folder_id}/uploads", include_in_schema=False)
@router.post("/photos/{photo_id}/resume", include_in_schema=False)
async def retired_upload_route() -> None:
    """The R2-staging upload of Slate Cull releases before Drive uploads (ADR 0018). Their users see
    this message and update; no original is staged in R2 any more."""
    raise ConflictError(_UPDATE, code="cull_update_required")


async def require_private_folder(db: DbSession, studio: CullStudio, folder_id: uuid.UUID) -> None:
    folder = await db.scalar(
        select(Folder).where(Folder.id == folder_id, Folder.studio_id == studio.studio_id).with_for_update()
    )
    if folder is None:
        raise NotFoundError("Folder not found.")
    if not folder.hidden:
        raise ConflictError("This folder is already shared. Start the upload again to use a private folder.")


@router.post("/folders/{folder_id}/drive-uploads")
async def start(
    folder_id: uuid.UUID,
    body: schemas.UploadBatchIn,
    studio: CullStudio,
    db: DbSession,
) -> schemas.DriveUploadBatchOut:
    """A Google Drive resumable session per file, the same as the browser gets (ADR 0018): Slate Cull
    sends the bytes straight to the studio's Drive in `chunk_size` chunks, then calls complete."""
    await require_private_folder(db, studio, folder_id)
    return await uploads.start_uploads(db, studio, folder_id, body)


async def require_private_photo(db: DbSession, studio: CullStudio, photo_id: uuid.UUID) -> None:
    folder = await db.scalar(
        select(Folder)
        .join(Photo, Photo.folder_id == Folder.id)
        .where(Photo.id == photo_id, Folder.studio_id == studio.studio_id)
        .with_for_update(of=Folder)
    )
    if folder is None:
        raise NotFoundError("Photo not found.")
    if not folder.hidden:
        raise ConflictError("Hide this folder in Slate web before resuming its uploads.")


@router.post("/photos/{photo_id}/restart")
async def restart(
    photo_id: uuid.UUID,
    body: schemas.RestartUploadIn,
    studio: CullStudio,
    db: DbSession,
) -> schemas.DriveUploadTicket:
    """A fresh Drive session when Google stopped taking the file (full, daily limit, gone, damaged)."""
    await require_private_photo(db, studio, photo_id)
    return await uploads.restart_upload(db, studio, photo_id, body)


@router.post("/photos/{photo_id}/complete")
async def complete(
    photo_id: uuid.UUID,
    body: schemas.DriveUploadDone,
    studio: CullStudio,
    db: DbSession,
) -> schemas.PhotoOut:
    """Checks with Google that the original arrived whole (size, MD5), then starts processing."""
    await require_private_photo(db, studio, photo_id)
    return await uploads.complete_upload(db, studio, photo_id, body)
