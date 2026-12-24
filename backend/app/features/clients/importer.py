"""Clients from a spreadsheet: a template to fill in, and the import of a filled one.

The studio's old client list usually lives in Excel. Rows are checked one by one; a bad row is
reported with its row number and skipped, a mobile already on file is skipped as a duplicate.
"""

import io
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import UnprocessableError
from app.core.permissions import Capability
from app.features.audit import service as audit
from app.features.bookings.models import Order
from app.features.clients import schemas
from app.features.clients.models import Client
from app.features.clients.service import _STAGES, _check_tax_id
from app.features.studios.dependencies import StudioContext

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 2000
# Header (lower-cased) → client field. A few common spellings are accepted.
COLUMNS: dict[str, str] = {
    "name": "full_name",
    "full name": "full_name",
    "client name": "full_name",
    "mobile": "phone",
    "phone": "phone",
    "mobile number": "phone",
    "whatsapp": "phone",
    "email": "email",
    "city": "city",
    "address": "address",
    "source": "source",
    "company": "company",
    "gstin": "gstin",
    "notes": "notes",
}
# The template's columns: header, width, what to write, an example.
TEMPLATE: tuple[tuple[str, int, str, str], ...] = (
    ("Name", 26, "Needed. The client or couple.", "Priya Sharma"),
    ("Mobile", 18, "A mobile already in your client list is skipped.", "9812345678"),
    ("Email", 28, "Optional.", "priya@example.com"),
    ("City", 16, "Optional.", "Jaipur"),
    ("Address", 34, "Optional. Prints on quotations and invoices.", "12 Civil Lines, Jaipur"),
    ("Source", 16, "Optional. How they found you.", "Instagram"),
    ("Company", 22, "Optional. Only when you bill a business.", ""),
    ("GSTIN", 20, "Optional. 15 characters, only for a business.", ""),
    ("Notes", 34, "Optional. Anything you want to remember.", "Wedding in February"),
)


def template_xlsx() -> bytes:
    """An empty "Clients" sheet to fill in, and a "How to fill" sheet with the example. Only the first
    sheet is imported, so the example never becomes a client."""
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Clients"
    ws.append([header for header, *_ in TEMPLATE])
    ws.freeze_panes = "A2"
    guide = wb.create_sheet("How to fill")
    guide.append(["Column", "What to write", "Example"])
    for row in TEMPLATE:
        header, _, help_text, example = row
        guide.append([header, help_text, example])
    guide.append([])
    guide.append(
        [f"Fill the Clients sheet, one client per row, up to {MAX_ROWS:,} rows. Keep the first row."]
    )
    for sheet in (ws, guide):
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="3A1620")
    for index, (header, width, _, _) in enumerate(TEMPLATE, start=1):
        column = ws.column_dimensions[get_column_letter(index)]
        column.width = width
        if header in ("Mobile", "GSTIN"):
            column.number_format = "@"  # text, so Excel keeps +91 and never shows 9.81E+09
    for letter, width in zip("ABC", (14, 52, 28), strict=True):
        guide.column_dimensions[letter].width = width
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)  # a mobile typed as a number
    return str(value).strip()


async def import_clients(db: AsyncSession, ctx: StudioContext, data: bytes) -> schemas.ClientImportOut:
    ctx.require(Capability.CLIENTS_WRITE)
    if len(data) > MAX_BYTES:
        raise UnprocessableError(
            "The file is over 2 MB. Split it into smaller files.", code="import_too_large"
        )
    try:
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:
        raise UnprocessableError(
            "That isn't an Excel file we can read. Save it as .xlsx and try again.", code="import_unreadable"
        ) from exc
    ws = wb.worksheets[0]
    rows = ws.iter_rows(values_only=True)
    header = [_cell(h).lower() for h in next(rows, ())]
    fields = [COLUMNS.get(h) for h in header]
    if "full_name" not in fields:
        raise UnprocessableError(
            "The first row needs a Name column. Download the Excel template to see the layout.",
            code="import_no_name_column",
        )
    known = {
        p
        for p in await db.scalars(select(Client.phone).where(Client.studio_id == ctx.studio_id))
        if p is not None
    }
    added = 0
    duplicates = 0
    problems: list[schemas.ImportProblem] = []
    for number, row in enumerate(rows, start=2):
        if number - 1 > MAX_ROWS:
            problems.append(
                schemas.ImportProblem(row=number, message=f"Only the first {MAX_ROWS} rows are read.")
            )
            break
        values = {f: _cell(v) for f, v in zip(fields, row, strict=False) if f}
        if not any(values.values()):
            continue
        try:
            body = schemas.ClientCreate.model_validate({k: v for k, v in values.items() if v})
            dumped = body.model_dump(mode="json")
            _check_tax_id(ctx, dumped)
        except ValidationError as exc:
            first = exc.errors()[0]
            where = str(first["loc"][0]) if first["loc"] else "row"
            label = {"full_name": "Name", "phone": "Mobile", "email": "Email", "gstin": "GSTIN"}.get(
                where, where
            )
            problems.append(schemas.ImportProblem(row=number, message=f"{label}: {first['msg']}"))
            continue
        except UnprocessableError as exc:
            problems.append(schemas.ImportProblem(row=number, message=exc.message))
            continue
        if dumped.get("phone") and dumped["phone"] in known:
            duplicates += 1
            continue
        db.add(Client(studio_id=ctx.studio_id, **dumped))
        if dumped.get("phone"):
            known.add(dumped["phone"])
        added += 1
    wb.close()
    audit.record(
        db,
        "client.imported",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="client",
        data={"added": added, "duplicates": duplicates, "problems": len(problems)},
    )
    await db.commit()
    return schemas.ClientImportOut(added=added, duplicates=duplicates, problems=problems[:50])


async def summary(db: AsyncSession, ctx: StudioContext) -> schemas.ClientSummary:
    """Counts for the cards above the client list."""
    ctx.require(Capability.CLIENTS_READ)
    total = await db.scalar(select(func.count()).select_from(Client).where(Client.studio_id == ctx.studio_id))

    def with_stage(statuses: tuple[str, ...]) -> Any:
        return (
            select(func.count())
            .select_from(Client)
            .where(
                Client.studio_id == ctx.studio_id,
                select(Order.id).where(Order.client_id == Client.id, Order.status.in_(statuses)).exists(),
            )
        )

    booked = await db.scalar(with_stage(_STAGES["booked"]))
    queries = await db.scalar(with_stage(_STAGES["query"]))
    none = await db.scalar(
        select(func.count())
        .select_from(Client)
        .where(
            Client.studio_id == ctx.studio_id, ~select(Order.id).where(Order.client_id == Client.id).exists()
        )
    )
    return schemas.ClientSummary(
        total=total or 0, booked=booked or 0, queries=queries or 0, no_bookings=none or 0
    )
