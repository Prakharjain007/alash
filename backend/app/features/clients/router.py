import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status

from app.core.pagination import Page, PageParams, page_params
from app.features.auth.dependencies import DbSession
from app.features.clients import importer, schemas, service
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/clients", tags=["clients"])


@router.get("", response_model=Page[schemas.ClientOut])
async def list_clients(
    studio: CurrentStudio,
    db: DbSession,
    page: Annotated[PageParams, Depends(page_params)],
    q: Annotated[str | None, Query(max_length=100)] = None,
    stage: service.Stage | None = None,
    status_filter: Annotated[schemas.ClientStatus | None, Query(alias="status")] = None,
) -> Page[schemas.ClientOut]:
    """`stage` keeps clients with a booked booking, a query, a cancelled or declined one, or none.
    `status` keeps leads, booked, past or lost clients."""
    return await service.list_clients(db, studio, page, q, stage, status_filter)


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/summary", response_model=schemas.ClientSummary)
async def client_summary(studio: CurrentStudio, db: DbSession) -> schemas.ClientSummary:
    """Counts for the cards above the client list."""
    return await importer.summary(db, studio)


@router.get("/import-template.xlsx", response_class=Response, responses={200: {"content": {XLSX: {}}}})
async def import_template(studio: CurrentStudio) -> Response:
    """A sample spreadsheet to fill in with the studio's clients."""
    return Response(
        importer.template_xlsx(),
        media_type=XLSX,
        headers={"Content-Disposition": 'attachment; filename="studio-slate-clients-template.xlsx"'},
    )


@router.post("/import", response_model=schemas.ClientImportOut)
async def import_clients(
    studio: CurrentStudio, db: DbSession, file: Annotated[UploadFile, File()]
) -> schemas.ClientImportOut:
    """Adds clients from an .xlsx file (first sheet, a header row with at least Name). Rows with a mobile
    already on file are skipped; rows with a problem are skipped and listed."""
    data = await file.read(importer.MAX_BYTES + 1)
    return await importer.import_clients(db, studio, data)


@router.post("", response_model=schemas.ClientOut, status_code=status.HTTP_201_CREATED)
async def create_client(
    body: schemas.ClientCreate, studio: CurrentStudio, db: DbSession
) -> schemas.ClientOut:
    return await service.client_out(db, studio, await service.create_client(db, studio, body))


@router.get("/{client_id}", response_model=schemas.ClientOut)
async def get_client(client_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> schemas.ClientOut:
    return await service.client_out(db, studio, await service.get_client(db, studio, client_id))


@router.patch("/{client_id}", response_model=schemas.ClientOut)
async def update_client(
    client_id: uuid.UUID, body: schemas.ClientUpdate, studio: CurrentStudio, db: DbSession
) -> schemas.ClientOut:
    return await service.client_out(db, studio, await service.update_client(db, studio, client_id, body))


@router.put("/{client_id}/lost", response_model=schemas.ClientOut)
async def mark_lost(
    client_id: uuid.UUID, body: schemas.LostIn, studio: CurrentStudio, db: DbSession
) -> schemas.ClientOut:
    """Marks the client as lost (they went elsewhere), with an optional reason."""
    return await service.client_out(db, studio, await service.mark_lost(db, studio, client_id, body))


@router.delete("/{client_id}/lost", response_model=schemas.ClientOut)
async def clear_lost(client_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> schemas.ClientOut:
    """Clears a manual Lost: the status is computed from the bookings again."""
    return await service.client_out(db, studio, await service.clear_lost(db, studio, client_id))


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_client(client_id: uuid.UUID, studio: CurrentStudio, db: DbSession) -> Response:
    await service.delete_client(db, studio, client_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
