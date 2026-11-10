"""Excel exports (PRD C): clients, a booking's selections, and who viewed or downloaded a gallery."""

import io
import uuid

from openpyxl import Workbook
from openpyxl.styles import Font
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.core.permissions import Capability
from app.features.bookings.models import Order
from app.features.clients.models import Client
from app.features.gallery.models import Gallery, GalleryView, Pick, Selector
from app.features.media.models import Folder, Photo
from app.features.studios.dependencies import StudioContext


def _book(title: str, headers: list[str], rows: list[list[object]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = title[:31]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in rows:
        # Guard against formula injection: text starting with = + - @ is stored as plain text.
        ws.append([f"'{v}" if isinstance(v, str) and v[:1] in ("=", "+", "-", "@") else v for v in row])
    for column in ws.columns:
        width = max(len(str(c.value or "")) for c in column)
        ws.column_dimensions[column[0].column_letter].width = min(max(width + 2, 10), 60)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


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
