"""The guest page look: the studio's own, each event's, their images. HTTP only; rules in service.py."""

import uuid

from fastapi import APIRouter

from app.features.auth.dependencies import DbSession
from app.features.guest_brand import schemas, service
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/guest-brand", tags=["guest brand"])


@router.get("/options", response_model=schemas.GuestBrandOptions)
async def options(studio: CurrentStudio) -> schemas.GuestBrandOptions:
    """The templates and the fonts a look may use."""
    return service.options()


@router.get("", response_model=schemas.GuestBrandOut)
async def get_studio_look(studio: CurrentStudio, db: DbSession) -> schemas.GuestBrandOut:
    """The studio's guest page look (every event uses it unless it has its own)."""
    return await service.get_studio(db, studio)


@router.put("", response_model=schemas.GuestBrandOut)
async def save_studio_look(
    body: schemas.GuestBrandIn, studio: CurrentStudio, db: DbSession
) -> schemas.GuestBrandOut:
    return await service.save_studio(db, studio, body)


@router.post("/upload", response_model=schemas.BrandUploadOut)
async def upload(body: schemas.BrandUploadIn, studio: CurrentStudio) -> schemas.BrandUploadOut:
    """A signed URL to upload a cover photo or logo; send its key with the look to use it."""
    return service.upload_ticket(studio, body)


@router.get("/orders/{order_id}", response_model=schemas.GuestBrandOut)
async def get_event_look(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> schemas.GuestBrandOut:
    """An event's look: its own if it has one (saved), else the studio's."""
    return await service.get_event(db, studio, order_id)


@router.put("/orders/{order_id}", response_model=schemas.GuestBrandOut)
async def save_event_look(
    order_id: uuid.UUID, body: schemas.GuestBrandIn, studio: CurrentStudio, db: DbSession
) -> schemas.GuestBrandOut:
    return await service.save_event(db, studio, order_id, body)


@router.delete("/orders/{order_id}", response_model=schemas.GuestBrandOut)
async def reset_event_look(
    order_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> schemas.GuestBrandOut:
    """The event goes back to the studio's look."""
    return await service.reset_event(db, studio, order_id)
