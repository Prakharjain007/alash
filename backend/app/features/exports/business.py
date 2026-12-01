"""Business data export: one ZIP of readable CSV files (clients, bookings, functions, invoices,
payments, expenses, suppliers, leads, tasks, galleries) for the owner's accountant or a move to
another tool. Names replace internal IDs, money is in rupees. Owner only.

Different from the privacy export (raw JSON of every table): this one is for people, opened in Excel.
"""

import csv
import io
import zipfile
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime, time
from typing import Any

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ForbiddenError
from app.core.permissions import Role
from app.features.audit import service as audit
from app.features.billing.models import Expense, Invoice, Payment, Supplier
from app.features.bookings.models import EventFunction, Order
from app.features.clients.models import Client
from app.features.crm.models import Lead, Task
from app.features.gallery.models import Gallery
from app.features.studios.dependencies import StudioContext


class ExportCount(BaseModel):
    name: str
    label: str
    rows: int


class ExportPreview(BaseModel):
    files: list[ExportCount]


def _cell(v: Any) -> Any:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.astimezone(UTC).strftime("%Y-%m-%d %H:%M")
    if isinstance(v, (date, time)):
        return v.isoformat()
    if isinstance(v, bool):
        return "Yes" if v else "No"
    text = str(v)
    # A cell starting with = + - @ would run as a formula in Excel; keep text as text.
    return f"'{text}" if text[:1] in "=+-@" else text


def _rs(paise: int | None) -> str:
    return "" if paise is None else f"{paise / 100:.2f}"


Dataset = tuple[str, str, list[str], Callable[[StudioContext], Any], Callable[[Any], list[Any]]]


def _datasets() -> list[Dataset]:
    client_name = Client.full_name.label("client")
    return [
        (
            "clients",
            "Clients",
            ["Name", "Mobile", "Email", "City", "Address", "Company", "GSTIN", "Source", "Notes", "Added"],
            lambda ctx: select(Client).where(Client.studio_id == ctx.studio_id).order_by(Client.created_at),
            lambda c: [
                c.full_name,
                c.phone,
                c.email,
                c.city,
                c.address,
                c.company,
                c.gstin,
                c.source,
                c.notes,
                c.created_at,
            ],
        ),
        (
            "bookings",
            "Bookings",
            [
                "Number",
                "Title",
                "Client",
                "Status",
                "Package",
                "Total",
                "Dispatch on",
                "Deliver by",
                "Notes",
                "Added",
            ],
            lambda ctx: (
                select(Order, client_name)
                .join(Client, Client.id == Order.client_id)
                .where(Order.studio_id == ctx.studio_id)
                .order_by(Order.created_at)
            ),
            lambda r: [
                r[0].number,
                r[0].title,
                r[1],
                r[0].status,
                r[0].package_name,
                _rs(r[0].total_amount_paise),
                r[0].dispatch_on,
                r[0].deliver_by,
                r[0].notes,
                r[0].created_at,
            ],
        ),
        (
            "functions",
            "Functions",
            ["Booking", "Function", "Date", "Tentative", "Start", "End", "Venue"],
            lambda ctx: (
                select(EventFunction, Order.number)
                .join(Order, Order.id == EventFunction.order_id)
                .where(EventFunction.studio_id == ctx.studio_id)
                .order_by(EventFunction.event_date.nulls_last())
            ),
            lambda r: [
                r[1],
                r[0].name,
                r[0].event_date,
                r[0].date_tentative,
                r[0].start_time,
                r[0].end_time,
                r[0].venue,
            ],
        ),
        (
            "invoices",
            "Invoices",
            ["Number", "Date", "Due", "Client", "Status", "Taxable", "CGST", "SGST", "IGST", "Total"],
            lambda ctx: (
                select(Invoice, client_name)
                .join(Client, Client.id == Invoice.client_id)
                .where(Invoice.studio_id == ctx.studio_id)
                .order_by(Invoice.issue_date)
            ),
            lambda r: [
                r[0].number,
                r[0].issue_date,
                r[0].due_date,
                r[1],
                r[0].status,
                _rs(r[0].subtotal_paise),
                _rs(r[0].cgst_paise),
                _rs(r[0].sgst_paise),
                _rs(r[0].igst_paise),
                _rs(r[0].total_paise),
            ],
        ),
        (
            "payments",
            "Payments",
            ["Date", "Client", "Amount", "Method", "Reference", "Receipt", "Voided", "Notes"],
            lambda ctx: (
                select(Payment, client_name)
                .join(Client, Client.id == Payment.client_id)
                .where(Payment.studio_id == ctx.studio_id)
                .order_by(Payment.paid_on)
            ),
            lambda r: [
                r[0].paid_on,
                r[1],
                _rs(r[0].amount_paise),
                r[0].method,
                r[0].reference,
                r[0].receipt_number,
                r[0].voided_at is not None,
                r[0].notes,
            ],
        ),
        (
            "expenses",
            "Expenses",
            ["Date", "Category", "Amount", "GST", "Supplier", "Paid to", "Bill number", "Method", "Notes"],
            lambda ctx: (
                select(Expense, Supplier.name)
                .outerjoin(Supplier, Supplier.id == Expense.supplier_id)
                .where(Expense.studio_id == ctx.studio_id)
                .order_by(Expense.spent_on)
            ),
            lambda r: [
                r[0].spent_on,
                r[0].category,
                _rs(r[0].amount_paise),
                _rs(r[0].gst_paise),
                r[1],
                r[0].paid_to,
                r[0].bill_number,
                r[0].method,
                r[0].notes,
            ],
        ),
        (
            "suppliers",
            "Suppliers",
            ["Name", "Category", "Phone", "GSTIN", "Notes", "Removed"],
            lambda ctx: select(Supplier).where(Supplier.studio_id == ctx.studio_id).order_by(Supplier.name),
            lambda s: [s.name, s.category, s.phone, s.gstin, s.notes, s.archived],
        ),
        (
            "leads",
            "Enquiries",
            [
                "Received",
                "Name",
                "Mobile",
                "Email",
                "Event date",
                "Service",
                "From",
                "Channel",
                "Status",
                "Message",
            ],
            lambda ctx: select(Lead).where(Lead.studio_id == ctx.studio_id).order_by(Lead.created_at),
            lambda x: [
                x.created_at,
                x.name,
                x.phone,
                x.email,
                x.event_date,
                x.service,
                x.source,
                x.source_ref,
                x.status,
                x.message,
            ],
        ),
        (
            "tasks",
            "Tasks",
            ["Title", "Due", "Priority", "Done", "Notes"],
            lambda ctx: select(Task).where(Task.studio_id == ctx.studio_id).order_by(Task.created_at),
            lambda t: [t.title, t.due_at, t.priority, t.done_at, t.notes],
        ),
        (
            "galleries",
            "Galleries",
            ["Booking", "Title", "Shared", "Closes", "Album ID"],
            lambda ctx: (
                select(Gallery, Order.number)
                .join(Order, Order.id == Gallery.order_id)
                .where(Gallery.studio_id == ctx.studio_id)
                .order_by(Gallery.created_at)
            ),
            lambda r: [r[1], r[0].title, r[0].published, r[0].expires_at, r[0].album_id],
        ),
    ]


def _require_owner(ctx: StudioContext) -> None:
    if ctx.role != Role.OWNER:
        raise ForbiddenError("Only the studio owner can export the studio's business data.")


async def preview(db: AsyncSession, ctx: StudioContext) -> ExportPreview:
    """How many rows each file will have, before downloading."""
    _require_owner(ctx)
    files = []
    for name, label, _, query, _ in _datasets():
        count = await db.scalar(select(func.count()).select_from(query(ctx).subquery()))
        files.append(ExportCount(name=name, label=label, rows=int(count or 0)))
    return ExportPreview(files=files)


def _rows(result: Iterable[Any], single: bool) -> Iterable[Any]:
    return (row[0] if single else row for row in result)


async def export_zip(db: AsyncSession, ctx: StudioContext) -> bytes:
    _require_owner(ctx)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, _, headers, query, to_row in _datasets():
            q = query(ctx)
            single = len(q.column_descriptions) == 1
            out = io.StringIO()
            out.write("﻿")  # Excel opens UTF-8 (names in Hindi, rupee signs) correctly with a BOM
            writer = csv.writer(out)
            writer.writerow(headers)
            for row in _rows(await db.execute(q), single):
                writer.writerow([_cell(v) for v in to_row(row)])
            archive.writestr(f"{name}.csv", out.getvalue())
        archive.writestr(
            "README.txt",
            f"{ctx.studio.name}: business data exported {datetime.now(UTC):%Y-%m-%d %H:%M} UTC.\n"
            "Money is in rupees. Photos stay in your Google Drive.\n",
        )
    audit.record(db, "exports.business_csv", actor_user_id=ctx.user.id, studio_id=ctx.studio_id)
    await db.commit()
    return buffer.getvalue()
