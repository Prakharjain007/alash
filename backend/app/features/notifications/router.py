import uuid

from fastapi import APIRouter, Response, status

from app.features.auth.dependencies import DbSession
from app.features.notifications import service
from app.features.notifications.service import NotificationsOut
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationsOut)
async def list_notifications(studio: CurrentStudio, db: DbSession) -> NotificationsOut:
    return await service.list_for_studio(db, studio)


@router.post("/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_all_read(studio: CurrentStudio, db: DbSession) -> Response:
    await service.mark_read(db, studio, None)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_read(notification_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    await service.mark_read(db, studio, notification_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
