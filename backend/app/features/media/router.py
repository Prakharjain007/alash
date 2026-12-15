import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status
from fastapi.responses import RedirectResponse

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.permissions import Capability
from app.features.auth.dependencies import CurrentSession, DbSession
from app.features.media import schemas, service, uploads
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/media", tags=["media"])


@router.get("/drive", response_model=schemas.DriveStatusOut)
async def drive_status(studio: CurrentStudio, db: DbSession) -> schemas.DriveStatusOut:
    return await service.drive_status(db, studio)


@router.put("/drive/settings", status_code=status.HTTP_204_NO_CONTENT)
async def drive_settings(data: schemas.DriveSettingsIn, studio: CurrentStudio, db: DbSession) -> Response:
    """Whether a full Drive hands over to the next connected Drive with room."""
    await service.set_drive_settings(db, studio, data)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/drive/order", status_code=status.HTTP_204_NO_CONTENT)
async def drive_order(data: schemas.DriveOrderIn, studio: CurrentStudio, db: DbSession) -> Response:
    """Arrange the studio's Drives: the first is active, the rest take over in turn when one is full."""
    await service.set_drive_order(db, studio, data)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/folders/{folder_id}/drive-space", response_model=schemas.DriveSpaceOut)
async def drive_space(folder_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> schemas.DriveSpaceOut:
    """Where this folder's new originals go and how much room is left there."""
    return await service.drive_space(db, studio, folder_id)


@router.get("/drive/connect", status_code=status.HTTP_302_FOUND, response_class=RedirectResponse)
async def drive_connect(studio: CurrentStudio) -> RedirectResponse:
    return RedirectResponse(service.drive_connect_url(studio), status_code=status.HTTP_302_FOUND)


@router.get("/drive/callback", status_code=status.HTTP_302_FOUND, response_class=RedirectResponse)
async def drive_callback(
    ctx: CurrentSession,
    db: DbSession,
    code: Annotated[str | None, Query(max_length=2048)] = None,
    state: Annotated[str | None, Query(max_length=2048)] = None,
    error: Annotated[str | None, Query(max_length=200)] = None,
) -> RedirectResponse:
    frontend = get_settings().frontend_url
    if error or not code or not state:
        return RedirectResponse(f"{frontend}/settings/drive?error=denied", status_code=302)
    try:
        await service.drive_callback(db, code, state, ctx.user.id)
    except AppError as exc:
        reason = "scope" if exc.code == "drive_scope" else "failed"
        return RedirectResponse(f"{frontend}/settings/drive?error={reason}", status_code=302)
    return RedirectResponse(f"{frontend}/settings/drive?connected=1", status_code=302)


@router.delete("/drive", status_code=status.HTTP_204_NO_CONTENT)
async def drive_disconnect(studio: CurrentStudio, db: DbSession) -> Response:
    await service.disconnect_drive(db, studio)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/drive/accounts/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def drive_account_disconnect(
    connection_id: uuid.UUID, studio: CurrentStudio, db: DbSession
) -> Response:
    """Disconnect one of the studio's Google Drive accounts."""
    await service.disconnect_drive(db, studio, connection_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/drive/accounts/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def drive_account_update(
    connection_id: uuid.UUID, data: schemas.DriveAccountPatch, studio: CurrentStudio, db: DbSession
) -> Response:
    """Make this account the studio's default Drive."""
    await service.set_default_drive(db, studio, connection_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/orders/{order_id}/drive", response_model=schemas.OrderDriveOut)
async def order_drive(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> schemas.OrderDriveOut:
    return await service.get_order_drive(db, studio, order_id)


@router.put("/orders/{order_id}/drive", response_model=schemas.OrderDriveOut)
async def set_order_drive(
    order_id: uuid.UUID, data: schemas.OrderDriveIn, studio: CurrentStudio, db: DbSession
) -> schemas.OrderDriveOut:
    """Choose which Google Drive this booking's originals go to."""
    return await service.set_order_drive(db, studio, order_id, data)


@router.get("/drive/picker", response_model=schemas.PickerConfig)
async def picker_config(studio: CurrentStudio) -> schemas.PickerConfig:
    studio.require(Capability.MEDIA_UPLOAD)
    settings = get_settings()
    client_id = settings.google_client_id
    prefix = client_id.split("-", 1)[0] if client_id else ""
    return schemas.PickerConfig(
        client_id=client_id, api_key=settings.google_api_key, app_id=prefix if prefix.isdigit() else None
    )


@router.get("/orders/{order_id}/folders", response_model=list[schemas.FolderOut])
async def list_folders(order_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> list[schemas.FolderOut]:
    return await service.list_folders(db, studio, order_id)


@router.post(
    "/orders/{order_id}/folders",
    response_model=schemas.FolderOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_folder(
    order_id: uuid.UUID, body: schemas.FolderIn, studio: CurrentStudio, db: DbSession
) -> schemas.FolderOut:
    return await service.create_folder(db, studio, order_id, body)


@router.patch("/folders/{folder_id}", status_code=status.HTTP_204_NO_CONTENT)
async def update_folder(
    folder_id: uuid.UUID, body: schemas.FolderUpdate, studio: CurrentStudio, db: DbSession
) -> Response:
    await service.update_folder(db, studio, folder_id, body)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/folders/{folder_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_folder(folder_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    await service.delete_folder(db, studio, folder_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/folders/{folder_id}/summary", response_model=schemas.FolderSummary)
async def folder_summary(folder_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> schemas.FolderSummary:
    """Counts of a folder's photos by stage (processed, failed, in Drive). No images."""
    return await service.folder_summary(db, studio, folder_id)


@router.get("/folders/{folder_id}/photos", response_model=schemas.PhotoPage)
async def list_photos(
    folder_id: uuid.UUID,
    studio: CurrentStudio,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> schemas.PhotoPage:
    return await service.list_photos(db, studio, folder_id, limit, offset)


@router.post("/folders/{folder_id}/uploads", response_model=schemas.DriveUploadBatchOut)
async def start_uploads(
    folder_id: uuid.UUID, body: schemas.UploadBatchIn, studio: CurrentStudio, db: DbSession
) -> schemas.DriveUploadBatchOut:
    """Opens a Google Drive upload session per file, on the first of the studio's Drives with room."""
    return await uploads.start_uploads(db, studio, folder_id, body)


@router.post("/folders/{folder_id}/drive-import", response_model=schemas.DriveImportOut)
async def drive_import(
    folder_id: uuid.UUID, body: schemas.DriveImportIn, studio: CurrentStudio, db: DbSession
) -> schemas.DriveImportOut:
    return await service.import_from_drive(db, studio, folder_id, body)


@router.post("/photos/{photo_id}/restart", response_model=schemas.DriveUploadTicket)
async def restart_upload(
    photo_id: uuid.UUID, body: schemas.RestartUploadIn, studio: CurrentStudio, db: DbSession
) -> schemas.DriveUploadTicket:
    """A fresh Drive session for a file Google stopped taking (on the next Drive when it was full)."""
    return await uploads.restart_upload(db, studio, photo_id, body)


@router.post("/photos/{photo_id}/abort", status_code=status.HTTP_204_NO_CONTENT)
async def abort_upload(photo_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    """Discards an unfinished upload. A finished photo is left alone."""
    await uploads.abort_upload(db, studio, photo_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/photos/{photo_id}/complete", response_model=schemas.PhotoOut)
async def complete_upload(
    photo_id: uuid.UUID, body: schemas.DriveUploadDone, studio: CurrentStudio, db: DbSession
) -> schemas.PhotoOut:
    """Checks with Google that the original arrived whole, then starts processing. Repeating it is
    harmless."""
    return await uploads.complete_upload(db, studio, photo_id, body)


@router.delete("/photos/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_photo(photo_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    await service.delete_photo(db, studio, photo_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
