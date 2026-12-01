"""Excel exports (PRD C): clients, a booking's selections, who viewed or downloaded a gallery, and the
GST sales register a studio's accountant files from."""

import io
import uuid
from collections import defaultdict
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import NotFoundError
from app.core.permissions import Capability
from app.features.billing import gst
from app.features.billing.models import BusinessProfile, Invoice, InvoiceStatus
from app.features.bookings.models import Order
from app.features.clients.models import Client
from app.features.gallery.models import Gallery, GalleryView, Pick, Selector
from app.features.media.models import Folder, Photo
from app.features.studios.dependencies import StudioContext


def _safe(value: object) -> object:
    """Guards against formula injection: text starting with = + - @ is stored as plain text."""
    return f"'{value}" if isinstance(value, str) and value[:1] in ("=", "+", "-", "@") else value


def _fill(ws: Worksheet, title: str, headers: list[str], rows: list[list[object]]) -> None:
    ws.title = title[:31]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in rows:
        ws.append([_safe(v) for v in row])
    for column in ws.columns:
        width = max(len(str(c.value or "")) for c in column)
        ws.column_dimensions[column[0].column_letter].width = min(max(width + 2, 10), 60)


def _save(wb: Workbook) -> bytes:
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _book(title: str, headers: list[str], rows: list[list[object]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    _fill(ws, title, headers, rows)
    return _save(wb)


async def clients_xlsx(db: AsyncSession, ctx: StudioContext) -> bytes:
    ctx.require(Capability.CLIENTS_READ)
    rows = await db.scalars(
        select(Client).where(Client.studio_id == ctx.studio_id).order_by(Client.full_name)
    )
    return _book(
        "Clients",
        ["Name", "Mobile", "Email", "City", "Address", "Notes", "Added"],
        [
            [
                c.full_name,
                c.phone,
                c.email,
                c.city,
                c.address,
                c.notes,
                c.created_at.date().isoformat(),
            ]
            for c in rows
        ],
    )


async def _gallery(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> Gallery:
    ctx.require(Capability.MEDIA_MANAGE)
    gallery = await db.scalar(
        select(Gallery)
        .join(Order, Order.id == Gallery.order_id)
        .where(Gallery.order_id == order_id, Order.studio_id == ctx.studio_id)
    )
    if gallery is None:
        raise NotFoundError("This booking has no gallery yet.")
    return gallery


async def selections_xlsx(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> bytes:
    gallery = await _gallery(db, ctx, order_id)
    rows = await db.execute(
        select(
            Folder.name,
            Photo.original_filename,
            Selector.name,
            Pick.mark,
            Pick.comment,
            Pick.updated_at,
        )
        .join(Photo, Photo.id == Pick.photo_id)
        .join(Folder, Folder.id == Photo.folder_id)
        .join(Selector, Selector.id == Pick.selector_id)
        .where(Selector.gallery_id == gallery.id)
        .order_by(Folder.position, Photo.position, Selector.name)
    )
    return _book(
        "Selections",
        ["Folder", "File", "Selector", "Mark", "Comment", "Updated"],
        [[f, n, s, m or "", c or "", u.replace(tzinfo=None) if u else None] for f, n, s, m, c, u in rows],
    )


async def views_xlsx(db: AsyncSession, ctx: StudioContext, order_id: uuid.UUID) -> bytes:
    gallery = await _gallery(db, ctx, order_id)
    rows = await db.scalars(
        select(GalleryView)
        .where(GalleryView.gallery_id == gallery.id)
        .order_by(GalleryView.created_at.desc())
    )
    return _book(
        "Gallery activity",
        ["When", "Activity", "Who", "Type", "Photos"],
        [[v.created_at.replace(tzinfo=None), v.kind, v.actor_name or "", v.actor, v.count] for v in rows],
    )


def _rupees(paise: int) -> float:
    return paise / 100


async def gst_register_xlsx(
    db: AsyncSession, ctx: StudioContext, start: date | None, end: date | None
) -> bytes:
    """One row per invoice and GST rate (how GSTR-1 reports B2C sales), plus totals by rate.
    Cancelled invoices are listed with zero amounts so the numbering has no gaps."""
    ctx.require(Capability.FINANCE_READ)
    query = (
        select(Invoice, Client.full_name, BusinessProfile.name, BusinessProfile.gstin)
        .join(Client, Client.id == Invoice.client_id)
        .join(BusinessProfile, BusinessProfile.id == Invoice.business_profile_id)
        .where(Invoice.studio_id == ctx.studio_id)
        .options(selectinload(Invoice.lines))
        .order_by(Invoice.issue_date, Invoice.number)
    )
    if start:
        query = query.where(Invoice.issue_date >= start)
    if end:
        query = query.where(Invoice.issue_date <= end)

    rows: list[list[object]] = []
    by_rate: dict[float, list[int]] = defaultdict(lambda: [0, 0, 0, 0, 0])
    for invoice, client, letterhead, gstin in (await db.execute(query)).all():
        cancelled = invoice.status == InvoiceStatus.CANCELLED
        groups: dict[float, list[int]] = defaultdict(lambda: [0, 0])
        sacs: dict[float, set[str]] = defaultdict(set)
        for line in invoice.lines:
            groups[line.gst_rate][0] += line.taxable_paise
            groups[line.gst_rate][1] += line.tax_paise
            if line.sac_code:
                sacs[line.gst_rate].add(line.sac_code)
        intra = invoice.igst_paise == 0
        for rate, (taxable, tax) in sorted(groups.items()) or [(0.0, [0, 0])]:
            split = gst.totals([gst.LineAmounts(taxable, tax)], intra_state=intra)
            amounts = (
                [0, 0, 0, 0, 0]
                if cancelled
                else [
                    split.subtotal_paise,
                    split.cgst_paise,
                    split.sgst_paise,
                    split.igst_paise,
                    split.total_paise,
                ]
            )
            if not cancelled:
                bucket = by_rate[rate]
                for i, value in enumerate(amounts):
                    bucket[i] += value
            state = gst.STATES.get(invoice.place_of_supply, invoice.place_of_supply)
            rows.append(
                [
                    invoice.issue_date,
                    invoice.number,
                    "Cancelled" if cancelled else "Issued",
                    client,
                    "",  # client GSTIN: wedding clients are consumers (B2C)
                    f"{invoice.place_of_supply}-{state}",
                    letterhead,
                    gstin or "",
                    ", ".join(sorted(sacs[rate])),
                    rate,
                    *(_rupees(v) for v in amounts),
                ]
            )

    wb = Workbook()
    ws = wb.active
    assert ws is not None
    _fill(
        ws,
        "GST register",
        [
            "Invoice date",
            "Invoice number",
            "Status",
            "Client",
            "Client GSTIN",
            "Place of supply",
            "Letterhead",
            "Your GSTIN",
            "SAC",
            "GST rate %",
            "Taxable value",
            "CGST",
            "SGST",
            "IGST",
            "Invoice value",
        ],
        rows,
    )
    summary: list[list[object]] = [
        [rate, *(_rupees(v) for v in values)] for rate, values in sorted(by_rate.items())
    ]
    if summary:
        totals = [sum(col) for col in zip(*(values for values in by_rate.values()), strict=True)]
        summary.append(["Total", *(_rupees(v) for v in totals)])
    _fill(
        wb.create_sheet(),
        "By GST rate",
        ["GST rate %", "Taxable value", "CGST", "SGST", "IGST", "Invoice value"],
        summary,
    )
    return _save(wb)
