"""GST credit notes (B6, 2026-12-11): a numbered document that lowers what an issued invoice
charges, without touching the invoice. Its tax is split from the invoice's own lines in
proportion, per rate, so the GST report can net it. An optional refund is stored as a negative
payment (`Payment.credit_note_id`), so balances and money-in figures follow on their own.

Once an invoice has a credit note it is fixed: no revisions (by hand or automatic) and no
cancelling; further changes are further credit notes.
"""

import asyncio
import uuid
from collections import defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.features.audit import service as audit
from app.features.billing import documents, gst, pdf, schemas
from app.features.billing import service as billing
from app.features.billing.models import (
    BusinessProfile,
    CreditNote,
    Invoice,
    InvoiceStatus,
    Payment,
)
from app.features.clients.models import Client
from app.features.studios.dependencies import StudioContext


async def credited_by_invoice(db: AsyncSession, invoice_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    return await billing._credited(db, invoice_ids)


def split(invoice: Invoice, amount_paise: int) -> list[dict[str, Any]]:
    """`amount_paise` (tax included) shared across the invoice's tax rates in proportion to what
    each rate charged. Rounding lands on the largest rate's taxable value, so the parts add up."""
    by_rate: dict[float, list[int]] = defaultdict(lambda: [0, 0])
    for line in invoice.lines:
        by_rate[float(line.gst_rate)][0] += line.taxable_paise
        by_rate[float(line.gst_rate)][1] += line.tax_paise
    total = invoice.total_paise
    parts = [
        {"rate": rate, "taxable": taxable * amount_paise // total, "tax": tax * amount_paise // total}
        for rate, (taxable, tax) in sorted(by_rate.items())
        if taxable or tax
    ]
    if not parts:
        return [{"rate": 0.0, "taxable": amount_paise, "tax": 0}]
    gap = amount_paise - sum(p["taxable"] + p["tax"] for p in parts)
    max(parts, key=lambda p: p["taxable"] + p["tax"])["taxable"] += gap
    return parts


def _out(cn: CreditNote, refund: Payment | None) -> schemas.CreditNoteOut:
    return schemas.CreditNoteOut(
        id=cn.id,
        number=cn.number,
        invoice_id=cn.invoice_id,
        issue_date=cn.issue_date,
        reason=cn.reason,
        taxable_paise=cn.taxable_paise,
        cgst_paise=cn.cgst_paise,
        sgst_paise=cn.sgst_paise,
        igst_paise=cn.igst_paise,
        total_paise=cn.total_paise,
        refund_paise=-refund.amount_paise if refund is not None and refund.voided_at is None else 0,
        refund_payment_id=refund.id if refund is not None else None,
        created_at=cn.created_at,
    )


async def list_for_invoice(
    db: AsyncSession, ctx: StudioContext, invoice_id: uuid.UUID
) -> list[schemas.CreditNoteOut]:
    billing.require_read(ctx)
    await billing._load_invoice(db, ctx, invoice_id)
    notes = (
        await db.scalars(
            select(CreditNote)
            .where(CreditNote.invoice_id == invoice_id, CreditNote.studio_id == ctx.studio_id)
            .order_by(CreditNote.issue_date, CreditNote.number)
        )
    ).all()
    refunds = {
        p.credit_note_id: p
        for p in (
            await db.scalars(select(Payment).where(Payment.credit_note_id.in_([n.id for n in notes])))
        ).all()
    }
    return [_out(n, refunds.get(n.id)) for n in notes]


async def create(
    db: AsyncSession, ctx: StudioContext, invoice_id: uuid.UUID, data: schemas.CreditNoteIn
) -> schemas.CreditNoteOut:
    billing.require_manage(ctx)
    from app.features.subscriptions import entitlements

    await entitlements.require(db, ctx.studio_id, entitlements.Feature.FINANCE_REPORTS)
    invoice = await billing._load_invoice(db, ctx, invoice_id)
    if invoice.status == InvoiceStatus.CANCELLED:
        raise ConflictError("A cancelled invoice can't get a credit note.", code="invoice_cancelled")
    credited = (await credited_by_invoice(db, [invoice.id])).get(invoice.id, 0)
    left = invoice.total_paise - credited
    amount = left if data.full else data.amount_paise
    if amount is None or amount <= 0:
        raise UnprocessableError("Enter the amount to credit.", code="credit_amount_missing")
    if amount > left:
        raise UnprocessableError(
            f"At most {left / 100:,.2f} can still be credited on this invoice.", code="credit_too_large"
        )
    if data.issue_date < invoice.issue_date:
        raise UnprocessableError(
            "A credit note can't be dated before its invoice.", code="credit_before_invoice"
        )
    refund = data.refund
    if refund is not None:
        paid = (await billing.paid_by_invoice(db, [invoice.id])).get(invoice.id, 0)
        if refund.amount_paise > min(amount, paid):
            raise UnprocessableError(
                "The refund can't be more than the credit note or what was received on this invoice.",
                code="refund_too_large",
            )

    profile = await db.scalar(
        select(BusinessProfile).where(BusinessProfile.id == invoice.business_profile_id).with_for_update()
    )
    assert profile is not None
    number = f"{profile.credit_note_prefix}{profile.next_credit_note_number:04d}"
    profile.next_credit_note_number += 1

    parts = split(invoice, amount)
    totals = gst.totals(
        [gst.LineAmounts(p["taxable"], p["tax"]) for p in parts], intra_state=invoice.igst_paise == 0
    )
    cn = CreditNote(
        studio_id=ctx.studio_id,
        business_profile_id=profile.id,
        invoice_id=invoice.id,
        client_id=invoice.client_id,
        order_id=invoice.order_id,
        number=number,
        issue_date=data.issue_date,
        reason=data.reason,
        by_rate=parts,
        taxable_paise=totals.subtotal_paise,
        cgst_paise=totals.cgst_paise,
        sgst_paise=totals.sgst_paise,
        igst_paise=totals.igst_paise,
        total_paise=totals.total_paise,
        created_by=ctx.user.id,
    )
    db.add(cn)
    # The invoice is now fixed: the booking changing no longer revises it.
    invoice.auto_managed = False
    await db.flush()
    payment: Payment | None = None
    if refund is not None:
        payment = Payment(
            studio_id=ctx.studio_id,
            business_profile_id=profile.id,
            client_id=invoice.client_id,
            order_id=invoice.order_id,
            invoice_id=invoice.id,
            amount_paise=-refund.amount_paise,
            method=refund.method,
            paid_on=refund.paid_on,
            reference=refund.reference,
            notes=f"Refund under credit note {number}",
            receipt_number=f"{number}-R",
            credit_note_id=cn.id,
            created_by=ctx.user.id,
        )
        db.add(payment)
    audit.record(
        db,
        "credit_note.issued",
        actor_user_id=ctx.user.id,
        studio_id=ctx.studio_id,
        entity_type="invoice",
        entity_id=invoice.id,
        data={
            "number": number,
            "total_paise": cn.total_paise,
            "refund_paise": refund.amount_paise if refund else 0,
        },
    )
    await db.commit()
    await db.refresh(cn)
    return _out(cn, payment)


async def get_note(db: AsyncSession, studio_id: uuid.UUID, credit_note_id: uuid.UUID) -> CreditNote:
    cn = await db.scalar(
        select(CreditNote).where(CreditNote.id == credit_note_id, CreditNote.studio_id == studio_id)
    )
    if cn is None:
        raise NotFoundError("Credit note not found.")
    return cn


async def document(db: AsyncSession, ctx: StudioContext, credit_note_id: uuid.UUID) -> documents.Document:
    """The credit note PDF, on the invoice's letterhead."""
    billing.require_read(ctx)
    cn = await get_note(db, ctx.studio_id, credit_note_id)
    invoice = await db.get_one(Invoice, cn.invoice_id)
    client = await db.get_one(Client, cn.client_id)
    profile = await db.get_one(BusinessProfile, cn.business_profile_id)
    refund = await db.scalar(
        select(Payment).where(Payment.credit_note_id == cn.id, Payment.voided_at.is_(None))
    )
    data = pdf.CreditNoteData(
        letterhead=await documents._letterhead(db, profile),
        number=cn.number,
        issue_date=cn.issue_date,
        invoice_number=invoice.number,
        invoice_date=invoice.issue_date,
        client_name=client.full_name,
        client_gstin=client.gstin,
        client_address=client.address,
        place_of_supply=gst.STATES.get(invoice.place_of_supply) if ctx.studio.country == "IN" else None,
        reason=cn.reason,
        taxable_paise=cn.taxable_paise,
        cgst_paise=cn.cgst_paise,
        sgst_paise=cn.sgst_paise,
        igst_paise=cn.igst_paise,
        total_paise=cn.total_paise,
        refund_paise=-refund.amount_paise if refund else 0,
        refund_method=refund.method if refund else None,
        refund_on=refund.paid_on if refund else None,
    )
    content = await asyncio.to_thread(pdf.credit_note_pdf, data)
    return documents.Document(filename=f"credit-note-{cn.number}.pdf", content=content)
