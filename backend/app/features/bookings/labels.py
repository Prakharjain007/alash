"""Printable courier labels for sending albums, prints, frames or drives: the client's address
and the studio's return address, in common label sizes or a custom one."""

import asyncio
import uuid
from io import BytesIO
from typing import Literal

from reportlab.lib.pagesizes import A4, A5, A6
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch, mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Frame, Paragraph, Spacer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError, UnprocessableError
from app.core.permissions import Capability
from app.features.bookings.models import Order
from app.features.clients.models import Client
from app.features.studios.dependencies import StudioContext
from app.features.studios.models import Studio

LabelSize = Literal["4x6", "4x4", "a6", "a5", "a4", "custom"]
SIZES: dict[str, tuple[float, float]] = {
    "4x6": (4 * inch, 6 * inch),
    "4x4": (4 * inch, 4 * inch),
    "a6": A6,
    "a5": A5,
    "a4": A4,
}


def _esc(text: str | None) -> str:
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")


def label_pdf(
    *,
    size: tuple[float, float],
    to_name: str,
    to_address: str | None,
    to_phone: str | None,
    from_name: str,
    from_address: str | None,
    from_phone: str | None,
    reference: str,
    note: str | None,
) -> bytes:
    width, height = size
    scale = max(0.6, min(1.6, width / (4 * inch)))
    head = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=9 * scale, leading=12 * scale)
    big = ParagraphStyle("b", fontName="Helvetica-Bold", fontSize=15 * scale, leading=19 * scale)
    body = ParagraphStyle("p", fontName="Helvetica", fontSize=11 * scale, leading=14 * scale)
    small = ParagraphStyle("s", fontName="Helvetica", fontSize=8.5 * scale, leading=11 * scale)
    story: list[object] = [
        Paragraph("TO", head),
        Paragraph(_esc(to_name), big),
        Paragraph(_esc(to_address) or "Address not saved: write it here", body),
    ]
    if to_phone:
        story.append(Paragraph(f"Phone: {_esc(to_phone)}", body))
    story += [Spacer(1, 8 * scale), Paragraph(f"Ref: {_esc(reference)}", small)]
    if note:
        story.append(Paragraph(_esc(note), small))
    story += [Spacer(1, 10 * scale), Paragraph("IF UNDELIVERED, RETURN TO", head)]
    story.append(Paragraph(_esc(from_name), body))
    if from_address:
        story.append(Paragraph(_esc(from_address), small))
    if from_phone:
        story.append(Paragraph(f"Phone: {_esc(from_phone)}", small))
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=size)
    pdf.setTitle(f"Label {reference}")
    margin = 6 * mm
    pdf.setLineWidth(0.8)
    pdf.rect(margin / 2, margin / 2, width - margin, height - margin)
    Frame(margin, margin, width - 2 * margin, height - 2 * margin, showBoundary=0).addFromList(story, pdf)
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


async def booking_label(
    db: AsyncSession,
    ctx: StudioContext,
    order_id: uuid.UUID,
    size: LabelSize,
    width_mm: float | None,
    height_mm: float | None,
) -> bytes:
    ctx.require(Capability.CLIENTS_READ)
    order = await db.scalar(select(Order).where(Order.id == order_id, Order.studio_id == ctx.studio_id))
    if order is None:
        raise NotFoundError("Booking not found.")
    if size == "custom":
        if not width_mm or not height_mm or not (50 <= width_mm <= 300 and 50 <= height_mm <= 420):
            raise UnprocessableError(
                "Give a custom size between 50 and 300 mm wide and 50 and 420 mm tall.", code="invalid_size"
            )
        dims = (width_mm * mm, height_mm * mm)
    else:
        dims = SIZES[size]
    client = await db.get_one(Client, order.client_id)
    studio = await db.get_one(Studio, ctx.studio_id)
    to_address = ", ".join(x for x in (client.address, client.city) if x) or None
    from_address = ", ".join(x for x in (studio.address, studio.city) if x) or None
    return await asyncio.to_thread(
        label_pdf,
        size=dims,
        to_name=client.full_name,
        to_address=to_address,
        to_phone=order.couple_phone or client.phone,
        from_name=studio.name,
        from_address=from_address,
        from_phone=studio.phone or studio.whatsapp,
        reference=f"{order.number} {order.title}",
        note=order.dispatch_note,
    )
