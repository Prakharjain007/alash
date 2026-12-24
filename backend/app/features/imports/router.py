from typing import Annotated

from fastapi import APIRouter, File, Form, Response, UploadFile

from app.features.auth.dependencies import DbSession
from app.features.imports import schemas, service
from app.features.studios.dependencies import CurrentStudio

router = APIRouter(prefix="/imports", tags=["imports"])

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


async def _table(file: UploadFile) -> service.Table:
    data = await file.read(service.MAX_BYTES + 1)
    return service.read_table(data, file.filename or "")


@router.get("/template.xlsx", response_class=Response, responses={200: {"content": {XLSX: {}}}})
async def template(studio: CurrentStudio, mode: schemas.ImportMode = "bookings") -> Response:
    """A sample spreadsheet whose headings match the columns, to fill in or compare with."""
    return Response(
        service.template_xlsx(mode),
        media_type=XLSX,
        headers={"Content-Disposition": f'attachment; filename="{mode}-sample.xlsx"'},
    )


@router.post("/inspect", response_model=schemas.ImportInspectOut)
async def inspect_file(
    studio: CurrentStudio,
    file: Annotated[UploadFile, File()],
    mode: Annotated[schemas.ImportMode, Form()] = "bookings",
) -> schemas.ImportInspectOut:
    """Reads the headings and a few rows of an .xlsx or .csv file; suggests a column for each field."""
    return service.inspect(studio, await _table(file), mode)


@router.post("/preview", response_model=schemas.ImportReport)
async def preview_import(
    studio: CurrentStudio,
    db: DbSession,
    file: Annotated[UploadFile, File()],
    mapping: Annotated[str, Form(description="JSON: field key to 0-based column")],
    mode: Annotated[schemas.ImportMode, Form()] = "bookings",
) -> schemas.ImportReport:
    """What the import would do, row by row. Saves nothing."""
    table = await _table(file)
    return await service.preview(db, studio, table, service.parse_mapping(mapping, table.headers, mode), mode)


@router.post("/run", response_model=schemas.ImportReport)
async def run_import(
    studio: CurrentStudio,
    db: DbSession,
    file: Annotated[UploadFile, File()],
    mapping: Annotated[str, Form(description="JSON: field key to 0-based column")],
    mode: Annotated[schemas.ImportMode, Form()] = "bookings",
) -> schemas.ImportReport:
    """Imports the rows that pass, in one transaction. Rows with problems are skipped and listed."""
    table = await _table(file)
    return await service.run(db, studio, table, service.parse_mapping(mapping, table.headers, mode), mode)
