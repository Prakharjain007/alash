import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.pagination import Page, PageParams, page_params
from app.features.auth.dependencies import DbSession
from app.features.clients import schemas, service
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/clients", tags=["clients"])


@router.get("", response_model=Page[schemas.ClientOut])
async def list_clients(
    studio: CurrentStudio,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=100)] = None,
    stage: service.Stage | None = None,
) -> Page[schemas.ClientOut]:
    """`stage` keeps clients with a booked booking, a query, a cancelled or declined one, or none."""
    return await service.list_clients(db, studio, page, q, stage)


@router.post("", response_model=schemas.ClientOut, status_code=status.HTTP_201_CREATED)
async def create_client(
    body: schemas.ClientCreate, studio: CurrentStudio, db: DbSession
) -> schemas.ClientOut:
    return schemas.ClientOut.model_validate(await service.create_client(db, studio, body))


@router.get("/{client_id}", response_model=schemas.ClientOut)
async def get_client(client_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> schemas.ClientOut:
    return schemas.ClientOut.model_validate(await service.get_client(db, studio, client_id))


@router.patch("/{client_id}", response_model=schemas.ClientOut)
async def update_client(
    client_id: uuid.UUID, body: schemas.ClientUpdate, studio: CurrentStudio, db: DbSession
) -> schemas.ClientOut:
    return schemas.ClientOut.model_validate(await service.update_client(db, studio, client_id, body))


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_client(client_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    await service.delete_client(db, studio, client_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
