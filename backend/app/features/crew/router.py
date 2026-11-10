import uuid

from fastapi import APIRouter, Response, status

from app.features.auth.dependencies import DbSession
from app.features.crew import schemas, service
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/crew", tags=["crew"])


@router.get("", response_model=list[schemas.CrewOut])
async def list_crew(
    studio: CurrentStudio, db: DbSession, include_inactive: bool = False
) -> list[schemas.CrewOut]:
    return await service.list_crew(db, studio, include_inactive)


@router.post("", response_model=schemas.CrewOut, status_code=status.HTTP_201_CREATED)
async def create_crew(body: schemas.CrewCreate, studio: CurrentStudio, db: DbSession) -> schemas.CrewOut:
    return await service.create_crew(db, studio, body)


@router.patch("/{crew_id}", response_model=schemas.CrewOut)
async def update_crew(
    crew_id: uuid.UUID, body: schemas.CrewUpdate, studio: CurrentStudio, db: DbSession
) -> schemas.CrewOut:
    return await service.update_crew(db, studio, crew_id, body)


@router.delete("/{crew_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_crew(crew_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    await service.delete_crew(db, studio, crew_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
