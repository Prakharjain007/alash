"""Scoped desktop access to booking summaries and private photo uploads."""

import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Literal, Self

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field, model_validator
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
from app.features.media import cull_handoff, schemas, service, uploads
from app.features.media.models import Folder, Photo, PhotoStatus
from app.features.studios.dependencies import CurrentStudio, StudioContext, studio_context
from app.features.subscriptions import entitlements
from app.features.subscriptions.entitlements import Feature

router = APIRouter(prefix="/cull", tags=["desktop cull"])
_GRANT_SECONDS = 8 * 3600


def grant_key() -> str:
    return "desktop-cull:" + get_settings().secret_key.get_secret_value()


class CullConnectionOut(BaseModel):
    token: str
    ai_edit: bool = Field(default=False, description="The studio's plan includes AI Edit and AI Retouch")


@router.post("/connection")
async def connect(
    ctx: CurrentSession, studio: CurrentStudio, response: Response, db: DbSession
) -> CullConnectionOut:
    studio.require(Capability.MEDIA_MANAGE)
    studio.require(Capability.BOOKINGS_READ_ALL)
    await entitlements.require(db, studio.studio_id, Feature.DESKTOP_APP)
    response.headers["Cache-Control"] = "no-store"
    return CullConnectionOut(
        token=security.sign_payload(
            grant_key(), {"session": str(ctx.session.id), "studio": str(studio.studio_id)}, _GRANT_SECONDS
        ),
        ai_edit=await entitlements.has(db, studio.studio_id, Feature.DESKTOP_AI_EDIT),
    )


async def cull_studio(request: Request, db: DbSession) -> StudioContext:
    header = request.headers.get("authorization", "")
    if not header.startswith("Bearer ") or len(header) > 2048:
        raise UnauthorizedError("Connect Slate Cull from your booking's Album selection tab.")
    payload = security.verify_signed_payload(grant_key(), header[7:])
    if payload is None:
        raise UnauthorizedError("Your Slate Cull connection expired. Copy a new connection code.")
    ctx = await auth.resolve_session_id(db, uuid.UUID(payload["session"]))
    if ctx is None or str(ctx.session.active_studio_id) != payload["studio"]:
        raise UnauthorizedError("Reconnect Slate Cull from the active studio in your browser.")
    studio = await studio_context(ctx, db)
    studio.require(Capability.MEDIA_MANAGE)
    studio.require(Capability.BOOKINGS_READ_ALL)
    await entitlements.require(db, studio.studio_id, Feature.DESKTOP_APP)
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


class ChecklistItem(BaseModel):
    id: uuid.UUID
    title: str = Field(min_length=1, max_length=160)
    function: str = Field(default="", max_length=32)
    crew: str = Field(default="", max_length=120)
    due: datetime | None = None
    confirmed_by_studio: bool = False
    confirmed_by_couple: bool = False
    captured: bool = False
    selected: bool = False


class Checklist(BaseModel):
    revision: int = Field(default=0, ge=0)
    items: list[ChecklistItem] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def distinct_items(self) -> Self:
        if len({item.id for item in self.items}) != len(self.items):
            raise ValueError("Checklist item IDs must be unique.")
        return self


async def coverage_order(order_id: uuid.UUID, studio: StudioContext, db: DbSession) -> Order:
    await service.order_for_media(db, studio, order_id, write=True)
    order = await db.scalar(
        select(Order).where(Order.id == order_id).with_for_update().execution_options(populate_existing=True)
    )
    if order is None:
        raise NotFoundError("Booking not found.")
    return order


async def read_checklist(order_id: uuid.UUID, studio: StudioContext, db: DbSession) -> Checklist:
    order = await service.order_for_media(db, studio, order_id, write=False)
    return Checklist.model_validate(order.cull_checklist or {})


async def save_checklist(
    order_id: uuid.UUID, body: Checklist, studio: StudioContext, db: DbSession
) -> Checklist:
    order = await coverage_order(order_id, studio, db)
    previous = Checklist.model_validate(order.cull_checklist or {})
    if body.revision != previous.revision:
        raise ConflictError("Coverage changed on another device. Refresh before saving.")
    prior = {item.id: item for item in previous.items}
    for item in body.items:
        old = prior.get(item.id)
        item.confirmed_by_couple = bool(
            old and old.title == item.title and old.function == item.function and old.confirmed_by_couple
        )
    body.revision += 1
    order.cull_checklist = body.model_dump(mode="json") | {
        "client_nonce": (order.cull_checklist or {}).get("client_nonce")
    }
    await db.commit()
    return body


@router.get("/bookings/{order_id}/checklist")
async def desktop_checklist(order_id: uuid.UUID, studio: CullStudio, db: DbSession) -> Checklist:
    return await read_checklist(order_id, studio, db)


@router.post("/bookings/{order_id}/checklist")
async def write_desktop_checklist(
    order_id: uuid.UUID, body: Checklist, studio: CullStudio, db: DbSession
) -> Checklist:
    return await save_checklist(order_id, body, studio, db)


@router.get("/studio/{order_id}/checklist")
async def studio_checklist(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Checklist:
    studio.require(Capability.MEDIA_MANAGE)
    return await read_checklist(order_id, studio, db)


@router.post("/studio/{order_id}/checklist")
async def write_studio_checklist(
    order_id: uuid.UUID, body: Checklist, studio: CurrentStudio, db: DbSession
) -> Checklist:
    studio.require(Capability.MEDIA_MANAGE)
    return await save_checklist(order_id, body, studio, db)


class ChecklistLink(BaseModel):
    token: str


def checklist_key() -> str:
    return "couple-shot-checklist:" + get_settings().secret_key.get_secret_value()


@router.post("/studio/{order_id}/checklist-link")
async def issue_checklist_link(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> ChecklistLink:
    studio.require(Capability.MEDIA_MANAGE)
    order = await coverage_order(order_id, studio, db)
    nonce = uuid.uuid4().hex
    order.cull_checklist = (order.cull_checklist or {}) | {"client_nonce": nonce}
    await db.commit()
    return ChecklistLink(
        token=security.sign_payload(
            checklist_key(),
            {"order": str(order_id), "studio": str(studio.studio_id), "nonce": nonce},
            7 * 86400,
        )
    )


@router.get("/studio/{order_id}/handoff")
async def studio_handoff(
    order_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> cull_handoff.CullHandoff:
    """Culled photos Slate Cull sent to this booking, and whether they are in album selection yet."""
    return await cull_handoff.handoff(db, studio, order_id)


@router.post("/studio/{order_id}/handoff/publish")
async def publish_handoff(
    order_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> cull_handoff.CullHandoff:
    """Adds the finished Slate Cull folders to the booking's album selection."""
    return await cull_handoff.publish(db, studio, order_id)


class CoupleChecklistRequest(BaseModel):
    token: str = Field(max_length=2048)
    revision: int | None = Field(default=None, ge=0)
    confirmed: list[uuid.UUID] | None = Field(default=None, max_length=100)


class CoupleShot(BaseModel):
    id: uuid.UUID
    title: str
    function: str
    confirmed: bool


class CoupleChecklist(BaseModel):
    title: str
    revision: int
    items: list[CoupleShot]


@router.post("/client-checklist")
async def couple_checklist(
    body: CoupleChecklistRequest, db: DbSession, response: Response
) -> CoupleChecklist:
    response.headers["Cache-Control"] = "no-store"
    token = security.verify_signed_payload(checklist_key(), body.token)
    if not token:
        raise UnauthorizedError("This checklist link expired. Ask your studio for a new link.")
    order = await db.scalar(
        select(Order)
        .where(Order.id == uuid.UUID(token["order"]), Order.studio_id == uuid.UUID(token["studio"]))
        .with_for_update()
    )
    if order is None or (order.cull_checklist or {}).get("client_nonce") != token["nonce"]:
        raise UnauthorizedError("This checklist link was replaced. Ask your studio for the latest link.")
    data = Checklist.model_validate(order.cull_checklist or {})
    if body.confirmed is not None:
        if body.revision != data.revision:
            raise ConflictError("The studio updated your checklist. Reload it before confirming.")
        chosen = set(body.confirmed)
        if not chosen <= {item.id for item in data.items}:
            raise ConflictError("One of these shots is no longer on the checklist.")
        for item in data.items:
            item.confirmed_by_couple = item.id in chosen
        data.revision += 1
        order.cull_checklist = data.model_dump(mode="json") | {"client_nonce": token["nonce"]}
        await db.commit()
    return CoupleChecklist(
        title=order.title,
        revision=data.revision,
        items=[
            CoupleShot(
                id=item.id, title=item.title, function=item.function, confirmed=item.confirmed_by_couple
            )
            for item in data.items
        ],
    )


class DeliveryCheck(BaseModel):
    ids: list[uuid.UUID] = Field(max_length=100)


class DeliveryPhoto(BaseModel):
    id: uuid.UUID
    status: Literal["processing", "failed", "hidden", "unpublished", "expired", "published"]


@router.post("/bookings/{order_id}/delivery-status")
async def delivery_status(
    order_id: uuid.UUID, body: DeliveryCheck, studio: CullStudio, db: DbSession
) -> list[DeliveryPhoto]:
    await service.order_for_media(db, studio, order_id, write=False)
    gallery = await db.scalar(select(Gallery).where(Gallery.order_id == order_id))
    rows = await db.execute(
        select(Photo, Folder.hidden)
        .join(Folder, Folder.id == Photo.folder_id)
        .where(Photo.order_id == order_id, Photo.id.in_(body.ids), Photo.is_raw.is_(False))
    )
    result = []
    for photo, hidden in rows:
        if photo.status == PhotoStatus.FAILED:
            status: Literal["processing", "failed", "hidden", "unpublished", "expired", "published"] = (
                "failed"
            )
        elif photo.status != PhotoStatus.READY or not photo.thumb_key or not photo.display_key:
            status = "processing"
        elif hidden:
            status = "hidden"
        elif gallery is None or not gallery.published:
            status = "unpublished"
        elif gallery.expires_at < datetime.now(UTC):
            status = "expired"
        else:
            status = "published"
        result.append(DeliveryPhoto(id=photo.id, status=status))
    return result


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
    name = cull_handoff.cull_folder_name(body.name)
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
