"""Quotations (uploaded PDFs with versions), rendered documents and login-free share links."""

import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.errors import NotFoundError, UnprocessableError
from app.features.audit import service as audit
from app.features.billing import pdf, schemas
from app.features.billing import service as billing
from app.features.billing.models import (
    BusinessProfile,
    Invoice,
    InvoiceStatus,
    Payment,
    Quotation,
    QuotationVersion,
    ShareDocument,
    ShareLink,
)
from app.features.bookings.models import EventFunction, FunctionCrew, Order
from app.features.clients.models import Client
from app.features.studios.dependencies import StudioContext
from app.integrations.storage import get_storage

QUOTE_MAX_BYTES = 10 * 1024 * 1024
SHARE_TTL = timedelta(days=365)


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass
class Document:
    filename: str
    content: bytes | None = None  # rendered PDF
    redirect_url: str | None = None  # stored PDF (quotations)


# --- quotations -----------------------------------------------------------------------------


def quotation_upload(ctx: StudioContext, data: schemas.QuotationUploadIn) -> schemas.UploadTicket:
    billing.require_manage(ctx)
    key = f"studios/{ctx.studio_id}/quotations/{uuid.uuid4().hex}.pdf"
    signed = get_storage().presign_upload(key, "application/pdf", QUOTE_MAX_BYTES)
    return schemas.UploadTicket(
        key=key,
        upload_url=signed.url,
        method=signed.method,
        headers=signed.headers,
        expires_in=signed.expires_in,
    )


async def _verify_pdf(ctx: StudioContext, key: str) -> int:
    if not key.startswith(f"studios/{ctx.studio_id}/quotations/"):
        raise UnprocessableError("Upload not found.", code="invalid_upload")
    storage = get_storage()
    info = await storage.head(key)
    if info is None:
        raise UnprocessableError("Upload not found. Please upload the file again.", code="invalid_upload")
    if info.size > QUOTE_MAX_BYTES or not (await storage.read_prefix(key, 5)).startswith(b"%PDF-"):
        await storage.delete(key)
        raise UnprocessableError("The quotation must be a PDF under 10 MB.", code="invalid_pdf")
    return info.size


async def _quotation_out(db: AsyncSession, q: Quotation) -> schemas.QuotationOut:
    client_name = await db.scalar(select(Client.full_name).where(Client.id == q.client_id)) or ""
    invoice_ids = list(await db.scalars(select(Invoice.id).where(Invoice.quotation_id == q.id)))
    storage = get_storage()
    versions = [
        schemas.QuotationVersionOut(
            version=v.version,
            file_size=v.file_size,
            note=v.note,
            created_at=v.created_at,
            download_url=storage.presign_download(v.file_key, 900),
        )
        for v in sorted(q.versions, key=lambda v: v.version, reverse=True)
    ]
    return schemas.QuotationOut(
        id=q.id,
        title=q.title,
        client_id=q.client_id,
        client_name=client_name,
        order_id=q.order_id,
        amount_paise=q.amount_paise,
        current_version=max(v.version for v in q.versions),
        versions=versions,
        invoice_ids=invoice_ids,
        created_at=q.created_at,
        updated_at=q.updated_at,
    )


async def _load_quotation(db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID) -> Quotation:
    q = await db.scalar(
        select(Quotation)
        .where(Quotation.id == quotation_id, Quotation.studio_id == ctx.studio_id)
        .options(selectinload(Quotation.versions))
        .execution_options(populate_existing=True)
    )
    if q is None:
        raise NotFoundError("Quotation not found.")
    return q


async def create_quotation(
    db: AsyncSession, ctx: StudioContext, data: schemas.QuotationIn
) -> schemas.QuotationOut:
    billing.require_manage(ctx)
    client = await db.scalar(
        select(Client).where(Client.id == data.client_id, Client.studio_id == ctx.studio_id)
    )
    if client is None:
        raise UnprocessableError("Client not found.", code="invalid_client")
    if data.order_id and not await db.scalar(
        select(Order.id).where(
            Order.id == data.order_id,
            Order.studio_id == ctx.studio_id,
            Order.client_id == client.id,
        )
    ):
        raise UnprocessableError("Booking not found for this client.", code="invalid_order")
    size = await _verify_pdf(ctx, data.key)
    q = Quotation(
        studio_id=ctx.studio_id,
        client_id=client.id,
        order_id=data.order_id,
        title=data.title,
        amount_paise=data.amount_paise,
    )
    q.versions = [
        QuotationVersion(
            version=1, file_key=data.key, file_size=size, note=data.note, uploaded_by=ctx.user.id
        )
    ]
    db.add(q)
    await db.flush()
    audit.record(
        db,
        "quotation.created",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="quotation",
        entity_id=q.id,
    )
    await db.commit()
    return await _quotation_out(db, await _load_quotation(db, ctx, q.id))


async def add_quotation_version(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID, data: schemas.QuotationVersionIn
) -> schemas.QuotationOut:
    """A revised PDF replaces the shared one; older versions stay in history for the studio."""
    billing.require_manage(ctx)
    q = await _load_quotation(db, ctx, quotation_id)
    size = await _verify_pdf(ctx, data.key)
    q.versions.append(
        QuotationVersion(
            version=max(v.version for v in q.versions) + 1,
            file_key=data.key,
            file_size=size,
            note=data.note,
            uploaded_by=ctx.user.id,
        )
    )
    if data.amount_paise is not None:
        q.amount_paise = data.amount_paise
    q.updated_at = _now()
    audit.record(
        db,
        "quotation.revised",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="quotation",
        entity_id=q.id,
    )
    await db.commit()
    return await _quotation_out(db, await _load_quotation(db, ctx, q.id))


async def get_quotation(
    db: AsyncSession, ctx: StudioContext, quotation_id: uuid.UUID
) -> schemas.QuotationOut:
    billing.require_read(ctx)
    return await _quotation_out(db, await _load_quotation(db, ctx, quotation_id))


async def list_quotations(
    db: AsyncSession, ctx: StudioContext, client_id: uuid.UUID | None, order_id: uuid.UUID | None
) -> list[schemas.QuotationOut]:
    billing.require_read(ctx)
    query = (
        select(Quotation)
        .where(Quotation.studio_id == ctx.studio_id)
        .options(selectinload(Quotation.versions))
    )
    if client_id:
        query = query.where(Quotation.client_id == client_id)
    if order_id:
        query = query.where(Quotation.order_id == order_id)
    rows = await db.scalars(query.order_by(Quotation.updated_at.desc()).limit(200))
    return [await _quotation_out(db, q) for q in rows]


# --- rendered documents ---------------------------------------------------------------------


def _letterhead(p: BusinessProfile) -> pdf.Letterhead:
    return pdf.Letterhead(
        name=p.name,
        address=p.address,
        phone=p.phone,
        email=p.email,
        gstin=p.gstin,
        state_code=p.state_code,
        bank_details=p.bank_details,
    )


async def _invoice_document(db: AsyncSession, studio_id: uuid.UUID, invoice_id: uuid.UUID) -> Document:
    inv = await db.scalar(
        select(Invoice)
        .where(Invoice.id == invoice_id, Invoice.studio_id == studio_id)
        .options(selectinload(Invoice.lines))
    )
    if inv is None:
        raise NotFoundError("Invoice not found.")
    profile = await db.get_one(BusinessProfile, inv.business_profile_id)
    client = await db.get_one(Client, inv.client_id)
    paid = (await billing.paid_by_invoice(db, [inv.id])).get(inv.id, 0)
    content = pdf.invoice_pdf(
        pdf.InvoiceData(
            letterhead=_letterhead(profile),
            number=inv.number,
            issue_date=inv.issue_date,
            due_date=inv.due_date,
            client_name=client.full_name,
            client_address=client.address,
            client_phone=client.phone,
            place_of_supply=inv.place_of_supply,
            tax_mode=inv.tax_mode,
            lines=[
                pdf.InvoiceLineData(
                    description=li.description,
                    sac_code=li.sac_code,
                    quantity=li.quantity,
                    unit_price_paise=li.unit_price_paise,
                    gst_rate=li.gst_rate,
                    taxable_paise=li.taxable_paise,
                    tax_paise=li.tax_paise,
                )
                for li in inv.lines
            ],
            subtotal_paise=inv.subtotal_paise,
            cgst_paise=inv.cgst_paise,
            sgst_paise=inv.sgst_paise,
            igst_paise=inv.igst_paise,
            total_paise=inv.total_paise,
            paid_paise=paid,
            notes=inv.notes,
            cancelled=inv.status == InvoiceStatus.CANCELLED,
            version=inv.version,
        )
    )
    return Document(filename=f"invoice-{inv.number}.pdf", content=content)


async def _receipt_document(db: AsyncSession, studio_id: uuid.UUID, payment_id: uuid.UUID) -> Document:
    pay = await db.scalar(select(Payment).where(Payment.id == payment_id, Payment.studio_id == studio_id))
    if pay is None:
        raise NotFoundError("Receipt not found.")
    profile = await db.get_one(BusinessProfile, pay.business_profile_id)
    client = await db.get_one(Client, pay.client_id)
    invoice_number = (
        await db.scalar(select(Invoice.number).where(Invoice.id == pay.invoice_id))
        if pay.invoice_id
        else None
    )
    title = await db.scalar(select(Order.title).where(Order.id == pay.order_id)) if pay.order_id else None
    content = pdf.receipt_pdf(
        pdf.ReceiptData(
            letterhead=_letterhead(profile),
            number=pay.receipt_number,
            paid_on=pay.paid_on,
            client_name=client.full_name,
            amount_paise=pay.amount_paise,
            method=pay.method,
            reference=pay.reference,
            invoice_number=invoice_number,
            booking_title=title,
            notes=pay.notes,
            voided=pay.voided_at is not None,
        )
    )
    return Document(filename=f"receipt-{pay.receipt_number}.pdf", content=content)


async def _order_document(db: AsyncSession, ctx_or_studio: StudioContext, order_id: uuid.UUID) -> Document:
    ctx = ctx_or_studio
    order = await db.scalar(
        select(Order)
        .where(Order.id == order_id, Order.studio_id == ctx.studio_id)
        .options(
            selectinload(Order.functions)
            .selectinload(EventFunction.crew_links)
            .selectinload(FunctionCrew.crew_member),
            selectinload(Order.contacts),
            selectinload(Order.client),
        )
    )
    if order is None:
        raise NotFoundError("Booking not found.")
    profile = await billing.default_profile(db, ctx)
    paid = (await billing.paid_for_orders(db, [order.id])).get(order.id, 0)
    functions = [
        pdf.OrderFunctionData(
            name=f.name,
            when=pdf.fmt_date(f.event_date)
            + (f" {f.start_time.strftime('%I:%M %p').lstrip('0')}" if f.start_time else ""),
            venue=f.venue,
            crew=", ".join(link.crew_member.name for link in f.crew_links),
        )
        for f in order.functions
    ]
    content = pdf.order_pdf(
        pdf.OrderData(
            letterhead=_letterhead(profile),
            title=order.title,
            client_name=order.client.full_name,
            client_phone=order.client.phone,
            package_name=order.package_name,
            total_paise=order.total_amount_paise,
            paid_paise=paid,
            status=order.status,
            functions=functions,
            contacts=[
                f"{c.name}{f' ({c.relation})' if c.relation else ''}: {c.phone}" for c in order.contacts
            ],
            notes=order.notes,
            created_on=order.created_at.date(),
        )
    )
    await db.commit()
    return Document(filename=f"booking-{order.id.hex[:8]}.pdf", content=content)


async def _quotation_document(db: AsyncSession, studio_id: uuid.UUID, quotation_id: uuid.UUID) -> Document:
    version = await db.scalar(
        select(QuotationVersion)
        .join(Quotation, Quotation.id == QuotationVersion.quotation_id)
        .where(Quotation.id == quotation_id, Quotation.studio_id == studio_id)
        .order_by(QuotationVersion.version.desc())
        .limit(1)
    )
    if version is None:
        raise NotFoundError("Quotation not found.")
    return Document(
        filename="quotation.pdf", redirect_url=get_storage().presign_download(version.file_key, 300)
    )


async def render(
    db: AsyncSession, ctx: StudioContext, kind: ShareDocument, document_id: uuid.UUID
) -> Document:
    """Renders a document for a signed-in studio member (finance access is checked by callers)."""
    if kind == ShareDocument.INVOICE:
        return await _invoice_document(db, ctx.studio_id, document_id)
    if kind == ShareDocument.RECEIPT:
        return await _receipt_document(db, ctx.studio_id, document_id)
    if kind == ShareDocument.ORDER:
        return await _order_document(db, ctx, document_id)
    return await _quotation_document(db, ctx.studio_id, document_id)


# --- share links ---------------------------------------------------------------------------


def _share_url(token: str) -> str:
    return f"{get_settings().api_public_url.rstrip('/')}/api/v1/share/{token}"


def _share_out(link: ShareLink) -> schemas.ShareOut:
    return schemas.ShareOut(
        id=link.id,
        document_type=ShareDocument(link.document_type),
        document_id=link.document_id,
        url=_share_url(link.token),
        created_at=link.created_at,
        expires_at=link.expires_at,
        open_count=link.open_count,
        last_opened_at=link.last_opened_at,
    )


async def _document_exists(
    db: AsyncSession, ctx: StudioContext, kind: ShareDocument, doc_id: uuid.UUID
) -> bool:
    model: Any = {
        ShareDocument.INVOICE: Invoice,
        ShareDocument.RECEIPT: Payment,
        ShareDocument.ORDER: Order,
        ShareDocument.QUOTATION: Quotation,
    }[kind]
    return bool(await db.scalar(select(model.id).where(model.id == doc_id, model.studio_id == ctx.studio_id)))


async def create_share(db: AsyncSession, ctx: StudioContext, data: schemas.ShareIn) -> schemas.ShareOut:
    """Returns the document's live link, creating one if needed (one active link per document)."""
    billing.require_manage(ctx)
    if not await _document_exists(db, ctx, data.document_type, data.document_id):
        raise NotFoundError("Document not found.")
    link = await db.scalar(
        select(ShareLink).where(
            ShareLink.studio_id == ctx.studio_id,
            ShareLink.document_type == data.document_type,
            ShareLink.document_id == data.document_id,
            ShareLink.revoked_at.is_(None),
            ShareLink.expires_at > _now(),
        )
    )
    if link is None:
        link = ShareLink(
            studio_id=ctx.studio_id,
            document_type=data.document_type,
            document_id=data.document_id,
            token=secrets.token_urlsafe(16),
            created_by=ctx.user.id,
            expires_at=_now() + SHARE_TTL,
        )
        db.add(link)
        await db.flush()
        audit.record(
            db,
            "share.created",
            actor_user_id=ctx.user.id,
            studio_id=ctx.studio_id,
            entity_type=data.document_type,
            entity_id=data.document_id,
        )
        await db.commit()
        await db.refresh(link)
    return _share_out(link)


async def list_shares(
    db: AsyncSession, ctx: StudioContext, kind: ShareDocument, document_id: uuid.UUID
) -> list[schemas.ShareOut]:
    billing.require_read(ctx)
    rows = await db.scalars(
        select(ShareLink)
        .where(
            ShareLink.studio_id == ctx.studio_id,
            ShareLink.document_type == kind,
            ShareLink.document_id == document_id,
            ShareLink.revoked_at.is_(None),
        )
        .order_by(ShareLink.created_at.desc())
    )
    return [_share_out(link) for link in rows]


async def revoke_share(db: AsyncSession, ctx: StudioContext, share_id: uuid.UUID) -> None:
    billing.require_manage(ctx)
    result = await db.execute(
        update(ShareLink)
        .where(
            ShareLink.id == share_id,
            ShareLink.studio_id == ctx.studio_id,
            ShareLink.revoked_at.is_(None),
        )
        .values(revoked_at=_now())
    )
    if not getattr(result, "rowcount", 0):
        raise NotFoundError("Link not found.")
    audit.record(
        db,
        "share.revoked",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="share_link",
        entity_id=share_id,
    )
    await db.commit()


async def open_share(db: AsyncSession, token: str) -> Document:
    """Public: resolves a share token, records the open, and renders the document."""
    link = await db.scalar(
        select(ShareLink)
        .where(ShareLink.token == token, ShareLink.revoked_at.is_(None), ShareLink.expires_at > _now())
        .with_for_update()
    )
    if link is None:
        raise NotFoundError(
            "This link has expired or was withdrawn. Ask the studio for a new one.",
            code="link_expired",
        )
    link.open_count += 1
    link.last_opened_at = _now()
    await db.commit()
    kind = ShareDocument(link.document_type)
    if kind == ShareDocument.ORDER:
        from app.features.studios.models import Studio

        studio = await db.get_one(Studio, link.studio_id)
        return await _order_document(db, _PublicCtx(studio), link.document_id)  # type: ignore[arg-type]
    if kind == ShareDocument.INVOICE:
        return await _invoice_document(db, link.studio_id, link.document_id)
    if kind == ShareDocument.RECEIPT:
        return await _receipt_document(db, link.studio_id, link.document_id)
    return await _quotation_document(db, link.studio_id, link.document_id)


class _PublicCtx:
    """Minimal studio context for rendering a shared booking summary without a signed-in user."""

    def __init__(self, studio: object) -> None:
        self.studio = studio

    @property
    def studio_id(self) -> uuid.UUID:
        return self.studio.id  # type: ignore[attr-defined, no-any-return]
