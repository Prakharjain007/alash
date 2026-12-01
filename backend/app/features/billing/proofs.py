import base64
import binascii
import io
import uuid

from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.features.billing import documents, schemas
from app.features.billing import service as billing
from app.features.billing.models import Invoice, InvoiceProof, InvoiceStatus, PaymentMethod, ShareDocument
from app.features.notifications.service import notify
from app.features.studios.dependencies import StudioContext


def screenshot_bytes(encoded: str | None) -> bytes | None:
    if not encoded:
        return None
    try:
        raw = base64.b64decode(encoded, validate=True)
        with Image.open(io.BytesIO(raw), formats=["PNG", "JPEG"]) as image:
            if image.width * image.height > 8_000_000:
                raise ValueError("Image is too large")
            image.thumbnail((1600, 1600))
            out = io.BytesIO()
            image.convert("RGB").save(out, "JPEG", quality=85)
            return out.getvalue()
    except (ValueError, OSError, Image.DecompressionBombError, UnidentifiedImageError, binascii.Error) as exc:
        raise UnprocessableError("Choose a smaller PNG or JPEG screenshot.", code="bad_proof_image") from exc


async def _invoice(db: AsyncSession, studio_id: uuid.UUID, invoice_id: uuid.UUID) -> Invoice:
    invoice = await db.scalar(
        select(Invoice).where(Invoice.id == invoice_id, Invoice.studio_id == studio_id).with_for_update()
    )
    if invoice is None:
        raise NotFoundError("Invoice not found.")
    return invoice


async def _check_due(db: AsyncSession, invoice: Invoice, amount: int) -> None:
    paid = (await billing.paid_by_invoice(db, [invoice.id])).get(invoice.id, 0)
    if invoice.status != InvoiceStatus.ISSUED or amount > invoice.total_paise - paid:
        raise ConflictError("The amount exceeds the current payable balance.", code="proof_exceeds_due")


async def submit(db: AsyncSession, token: str, data: schemas.ProofIn) -> None:
    link = await documents._live_link(db, token)
    if link.document_type != ShareDocument.INVOICE:
        raise NotFoundError("Invoice not found.")
    invoice = await _invoice(db, link.studio_id, link.document_id)
    prior = await db.scalar(
        select(InvoiceProof.id).where(
            InvoiceProof.invoice_id == invoice.id, InvoiceProof.submission_key == data.submission_key
        )
    )
    if prior:
        return
    await _check_due(db, invoice, data.amount_paise)
    db.add(
        InvoiceProof(
            invoice_id=invoice.id,
            submission_key=data.submission_key,
            paid_on=data.paid_on,
            method=data.method,
            amount_paise=data.amount_paise,
            reference=data.reference or None,
            image=screenshot_bytes(data.screenshot),
        )
    )
    notify(
        db,
        invoice.studio_id,
        "invoice_payment_reported",
        "Client reported an invoice payment",
        "Review the payment against your bank or cash records.",
        f"/billing/invoices/{invoice.id}",
    )
    await db.commit()


async def list_proofs(db: AsyncSession, ctx: StudioContext, invoice_id: uuid.UUID) -> list[schemas.ProofOut]:
    billing.require_manage(ctx)
    rows = await db.execute(
        select(InvoiceProof, InvoiceProof.image.is_not(None))
        .join(Invoice)
        .where(InvoiceProof.invoice_id == invoice_id, Invoice.studio_id == ctx.studio_id)
        .order_by(InvoiceProof.created_at.desc())
    )
    return [
        schemas.ProofOut(
            id=p.id,
            amount_paise=p.amount_paise,
            paid_on=p.paid_on,
            method=p.method,
            reference=p.reference,
            status=p.status,
            payment_id=p.payment_id,
            has_image=has_image,
        )
        for p, has_image in rows
    ]


async def image(db: AsyncSession, ctx: StudioContext, proof_id: uuid.UUID) -> bytes:
    billing.require_manage(ctx)
    data = await db.scalar(
        select(InvoiceProof.image)
        .join(Invoice)
        .where(InvoiceProof.id == proof_id, Invoice.studio_id == ctx.studio_id)
    )
    if not data:
        raise NotFoundError("Screenshot not found.")
    return data


async def review(
    db: AsyncSession, ctx: StudioContext, invoice_id: uuid.UUID, proof_id: uuid.UUID, decision: str
) -> None:
    billing.require_manage(ctx)
    invoice = await _invoice(db, ctx.studio_id, invoice_id)
    proof = await db.scalar(
        select(InvoiceProof)
        .where(InvoiceProof.id == proof_id, InvoiceProof.invoice_id == invoice.id)
        .with_for_update()
    )
    if proof is None:
        raise NotFoundError("Payment report not found.")
    target = "approved" if decision == "approve" else "declined"
    if proof.status == target:
        return
    if proof.status != "pending":
        raise ConflictError("This payment report has already been reviewed.", code="proof_reviewed")
    if decision == "approve":
        await _check_due(db, invoice, proof.amount_paise)
        payment = await billing.record_payment(
            db,
            ctx,
            schemas.PaymentIn(
                invoice_id=invoice.id,
                method=PaymentMethod(proof.method),
                amount_paise=proof.amount_paise,
                paid_on=proof.paid_on,
                reference=proof.reference,
            ),
            commit=False,
        )
        proof.payment_id = payment.id
    proof.status = target
    proof.reviewed_by = ctx.user.id
    await db.commit()
