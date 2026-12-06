import uuid

from fastapi import APIRouter, Depends, Request, Response, status

from app.core import rate_limit
from app.features.auth.dependencies import DbSession
from app.features.shares import schemas, service
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/shares", tags=["shares"])


@router.get("", response_model=list[schemas.PhotoShareOut])
async def list_shares(
    studio: CurrentStudio, db: DbSession, order_id: uuid.UUID | None = None
) -> list[schemas.PhotoShareOut]:
    """The studio's shares, newest first; `order_id` narrows to those made from one booking."""
    return await service.list_shares(db, studio, order_id)


@router.post("", response_model=schemas.PhotoShareOut, status_code=status.HTTP_201_CREATED)
async def create_share(
    body: schemas.PhotoShareIn, studio: CurrentStudio, db: DbSession
) -> schemas.PhotoShareOut:
    """A new share link; upload its photos to the returned `folder_id`."""
    return await service.create_share(db, studio, body)


@router.get("/{share_id}", response_model=schemas.PhotoShareDetail)
async def get_share(share_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> schemas.PhotoShareDetail:
    return await service.get_share(db, studio, share_id)


@router.patch("/{share_id}", response_model=schemas.PhotoShareOut)
async def update_share(
    share_id: uuid.UUID, body: schemas.PhotoShareUpdate, studio: CurrentStudio, db: DbSession
) -> schemas.PhotoShareOut:
    return await service.update_share(db, studio, share_id, body)


@router.delete("/{share_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_share(share_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    """The link stops working at once and its web copies are deleted."""
    await service.delete_share(db, studio, share_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{share_id}/photos/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_photo(
    share_id: uuid.UUID, photo_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> Response:
    await service.remove_photo(db, studio, share_id, photo_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{share_id}/uploads", response_model=schemas.ShareUploadsOut)
async def start_uploads(
    share_id: uuid.UUID, body: schemas.ShareUploadsIn, studio: CurrentStudio, db: DbSession
) -> schemas.ShareUploadsOut:
    """Upload slots: each original goes from the browser straight to the studio's Google Drive
    (`Shares/<title>`); the browser also PUTs the two WebP web copies it made to the signed URLs."""
    return await service.start_uploads(db, studio, share_id, body)


@router.post("/{share_id}/photos/{photo_id}/complete", response_model=schemas.SharePhotoOut)
async def complete_upload(
    share_id: uuid.UUID,
    photo_id: uuid.UUID,
    body: schemas.ShareUploadDone,
    studio: CurrentStudio,
    db: DbSession,
) -> schemas.SharePhotoOut:
    """Confirms with Google that the original arrived, checks the web copies, then shows the photo."""
    return await service.complete_upload(db, studio, share_id, photo_id, body)


public_router = APIRouter(
    prefix="/public/shares",
    tags=["shares"],
    dependencies=[Depends(rate_limit.ceiling_by_ip("public-share", limit=600, window_seconds=600))],
)


@public_router.get("/{code}", response_model=schemas.PublicShare)
async def public_share(code: str, db: DbSession) -> schemas.PublicShare:
    """The share's title and studio; its photos too unless it has a PIN."""
    return await service.public_share(db, code)


@public_router.post("/{code}/open", response_model=schemas.PublicShare)
async def open_share(
    code: str, body: schemas.OpenShareIn, request: Request, db: DbSession
) -> schemas.PublicShare:
    """Check the PIN and return the photos."""
    return await service.open_share(db, code, request, body)
