import uuid
from datetime import date, datetime
from typing import Annotated, Literal
from urllib.parse import quote
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import FileResponse, RedirectResponse

from app.core import rate_limit
from app.core.errors import NotFoundError
from app.core.pagination import Page, PageParams, page_params
from app.features.ai_entry.service import Extraction
from app.features.auth.dependencies import CurrentSession, DbSession, OptionalSession
from app.features.billing import (
    credit_notes,
    documents,
    gst,
    overheads,
    plan,
    proofs,
    reminders,
    schemas,
    suppliers,
    web_quote,
)
from app.features.billing import service as billing
from app.features.billing import terms as terms_library
from app.features.billing.models import ShareDocument
from app.features.exports import service as exports
from app.features.profile import reviews as family_reviews
from app.features.studios.dependencies import CurrentStudio, StudioContext

router = APIRouter(prefix="/billing", tags=["billing"])
public_router = APIRouter(tags=["share"])
PNG_SIGNATURE = bytes([0x89]) + b"PNG"


async def unlocked_studio(studio: CurrentStudio, session: CurrentSession, db: DbSession) -> StudioContext:
    """Studio context that also enforces the billing passcode lock."""
    await billing.ensure_unlocked(db, studio, session.session)
    return studio


Billing = Annotated[StudioContext, Depends(unlocked_studio)]
Pages = Annotated[PageParams, Depends(page_params)]


def _pdf_response(doc: documents.Document, *, inline: bool) -> Response:
    if doc.redirect_url:
        return RedirectResponse(doc.redirect_url, status_code=status.HTTP_302_FOUND)
    disposition = "inline" if inline else "attachment"
    return Response(
        content=doc.content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(doc.filename)}",
            # The browser's PDF viewer needs object/plugin access that the API's default CSP denies.
            "Content-Security-Policy": "frame-ancestors 'none'",
            "Cache-Control": "private, no-store",
        },
    )


# --- meta, lock, letterheads ---------------------------------------------------------------


@router.get("/states", response_model=list[schemas.StateOut])
async def states() -> list[schemas.StateOut]:
    return [schemas.StateOut(code=c, name=n) for c, n in sorted(gst.STATES.items(), key=lambda kv: kv[1])]


@router.get("/lock", response_model=schemas.LockStatus)
async def lock_status(studio: CurrentStudio, session: CurrentSession) -> schemas.LockStatus:
    billing.require_read(studio)
    return await billing.lock_status(studio, session.session)


@router.post("/lock/unlock", response_model=schemas.LockStatus)
async def unlock(
    body: schemas.PasscodeUnlock, studio: CurrentStudio, session: CurrentSession, db: DbSession
) -> schemas.LockStatus:
    return await billing.unlock(db, studio, session.session, body.passcode)


@router.post("/lock/lock", status_code=status.HTTP_204_NO_CONTENT)
async def lock(session: CurrentSession, db: DbSession) -> Response:
    await billing.lock_now(db, session.session)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/lock/passcode", response_model=schemas.LockStatus)
async def set_passcode(
    body: schemas.PasscodeSet, studio: CurrentStudio, session: CurrentSession, db: DbSession
) -> schemas.LockStatus:
    return await billing.set_passcode(db, studio, session.session, body)


@router.get("/settings", response_model=schemas.BillingSettings)
async def get_settings(ctx: Billing) -> schemas.BillingSettings:
    return await billing.billing_settings(ctx)


@router.get("/invoices/design", response_model=schemas.InvoiceDesign)
async def invoice_design(ctx: Billing) -> schemas.InvoiceDesign:
    return await billing.invoice_design(ctx)


@router.put("/invoices/design", response_model=schemas.InvoiceDesign)
async def save_invoice_design(
    body: schemas.InvoiceDesign, ctx: Billing, db: DbSession
) -> schemas.InvoiceDesign:
    return await billing.save_invoice_design(db, ctx, body)


@router.post(
    "/invoices/design/preview",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def invoice_design_preview(body: schemas.InvoiceDesign, ctx: Billing, db: DbSession) -> Response:
    """Your latest invoice (or a sample) drawn with this design, before you save it."""
    return _pdf_response(await documents.invoice_design_preview(db, ctx, body), inline=True)


@router.post(
    "/invoices/preview",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def invoice_preview(
    body: schemas.InvoiceIn,
    ctx: Billing,
    db: DbSession,
    invoice_id: Annotated[
        uuid.UUID | None, Query(description="The invoice being revised; leave out for a new one")
    ] = None,
) -> Response:
    """The PDF of the invoice editor's unsaved values (the live preview). Nothing is saved and no
    invoice number is used up."""
    return _pdf_response(await documents.invoice_draft_preview(db, ctx, body, invoice_id), inline=True)


@router.get("/document-templates", response_model=list[schemas.DocumentTemplate])
async def document_templates(ctx: Billing) -> list[schemas.DocumentTemplate]:
    """The designs a quotation can start from (thumbnails: /document-templates/<id>.png on the web)."""
    from app.features.billing.render.design import TEMPLATES

    return TEMPLATES


@router.post("/document-palettes", response_model=list[schemas.DocumentPalette])
async def document_palettes(body: schemas.DocumentPaletteIn, ctx: Billing) -> list[schemas.DocumentPalette]:
    """The colour schemes made from one brand colour, every text colour checked to 4.5:1."""
    from app.features.billing.render.design import palettes

    return palettes(body.brand)


@router.get("/quotations/default-layout", response_model=schemas.QuoteLayoutDefault)
async def quote_layout_default(ctx: Billing) -> schemas.QuoteLayoutDefault:
    return await billing.quote_layout_default(ctx)


@router.put("/quotations/default-layout", response_model=schemas.QuoteLayoutDefault)
async def save_quote_layout_default(
    body: schemas.QuoteLayoutDefault, ctx: Billing, db: DbSession
) -> schemas.QuoteLayoutDefault:
    return await billing.save_quote_layout_default(db, ctx, body)


@router.put("/settings", response_model=schemas.BillingSettings)
async def save_settings(
    body: schemas.BillingSettingsIn, ctx: Billing, db: DbSession
) -> schemas.BillingSettings:
    return await billing.save_billing_settings(db, ctx, body)


@router.get("/profiles", response_model=list[schemas.ProfileOut])
async def list_profiles(ctx: Billing, db: DbSession) -> list[schemas.ProfileOut]:
    return await billing.list_profiles(db, ctx)


@router.post("/profiles", response_model=schemas.ProfileOut, status_code=status.HTTP_201_CREATED)
async def create_profile(body: schemas.ProfileIn, ctx: Billing, db: DbSession) -> schemas.ProfileOut:
    return await billing.save_profile(db, ctx, body)


@router.put("/profiles/{profile_id}", response_model=schemas.ProfileOut)
async def update_profile(
    profile_id: uuid.UUID, body: schemas.ProfileIn, ctx: Billing, db: DbSession
) -> schemas.ProfileOut:
    return await billing.save_profile(db, ctx, body, profile_id)


@router.post("/profiles/{profile_id}/signature/upload", response_model=schemas.UploadTicket)
async def signature_upload(
    profile_id: uuid.UUID, body: schemas.SignatureUploadIn, ctx: Billing, db: DbSession
) -> schemas.UploadTicket:
    """A presigned upload for the letterhead's signature image (PNG or JPG, up to 1 MB)."""
    return await billing.signature_upload(db, ctx, profile_id, body)


@router.put("/profiles/{profile_id}/signature", response_model=schemas.ProfileOut)
async def set_signature(
    profile_id: uuid.UUID, body: schemas.SignatureConfirm, ctx: Billing, db: DbSession
) -> schemas.ProfileOut:
    """Saves the uploaded signature; it prints above "Authorised signatory" (not an e-signature)."""
    return await billing.set_signature(db, ctx, profile_id, body.key)


@router.delete("/profiles/{profile_id}/signature", response_model=schemas.ProfileOut)
async def remove_signature(profile_id: uuid.UUID, ctx: Billing, db: DbSession) -> schemas.ProfileOut:
    return await billing.set_signature(db, ctx, profile_id, None)


# --- terms library --------------------------------------------------------------------------


@router.get("/terms", response_model=list[schemas.TermsSnippetOut])
async def list_terms(ctx: Billing, db: DbSession) -> list[schemas.TermsSnippetOut]:
    return await terms_library.list_snippets(db, ctx)


@router.post("/terms", response_model=schemas.TermsSnippetOut, status_code=status.HTTP_201_CREATED)
async def create_terms(body: schemas.TermsSnippetIn, ctx: Billing, db: DbSession) -> schemas.TermsSnippetOut:
    return await terms_library.create_snippet(db, ctx, body)


@router.put("/terms/order", response_model=list[schemas.TermsSnippetOut])
async def reorder_terms(
    body: schemas.TermsOrderIn, ctx: Billing, db: DbSession
) -> list[schemas.TermsSnippetOut]:
    return await terms_library.reorder(db, ctx, body)


@router.put("/terms/{snippet_id}", response_model=schemas.TermsSnippetOut)
async def update_terms(
    snippet_id: uuid.UUID, body: schemas.TermsSnippetIn, ctx: Billing, db: DbSession
) -> schemas.TermsSnippetOut:
    return await terms_library.update_snippet(db, ctx, snippet_id, body)


@router.delete("/terms/{snippet_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_terms(snippet_id: uuid.UUID, ctx: Billing, db: DbSession) -> Response:
    await terms_library.delete_snippet(db, ctx, snippet_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/summary", response_model=schemas.SummaryOut)
async def summary(ctx: Billing, db: DbSession, start: date, end: date) -> schemas.SummaryOut:
    return await billing.summary(db, ctx, start, end)


@router.get("/trends", response_model=list[schemas.MonthTrend])
async def trends(
    ctx: Billing, db: DbSession, months: Annotated[int, Query(ge=1, le=24)] = 6
) -> list[schemas.MonthTrend]:
    """Invoiced, received and spent per month for the last `months` months (studio's calendar)."""
    return await billing.trends(db, ctx, months, datetime.now(ZoneInfo(ctx.studio.timezone)).date())


@router.get("/clients/{client_id}/ledger", response_model=schemas.LedgerOut)
async def client_ledger(client_id: uuid.UUID, ctx: Billing, db: DbSession) -> schemas.LedgerOut:
    return await billing.ledger(db, ctx, client_id)


# --- invoices -------------------------------------------------------------------------------


@router.get("/invoices", response_model=Page[schemas.InvoiceSummary])
async def list_invoices(
    ctx: Billing,
    db: DbSession,
    page: Pages,
    client_id: uuid.UUID | None = None,
    order_id: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    start: Annotated[date | None, Query(description="Issued on or after")] = None,
    end: Annotated[date | None, Query(description="Issued on or before")] = None,
) -> Page[schemas.InvoiceSummary]:
    return await billing.list_invoices(
        db, ctx, page, client_id=client_id, order_id=order_id, q=q, start=start, end=end
    )


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get(
    "/exports/gst-register.xlsx",
    response_class=Response,
    responses={200: {"content": {XLSX: {}}}},
    summary="GST sales register for the accountant",
)
async def export_gst_register(
    ctx: Billing,
    db: DbSession,
    start: Annotated[date | None, Query(description="Issued on or after")] = None,
    end: Annotated[date | None, Query(description="Issued on or before")] = None,
) -> Response:
    data = await exports.gst_register_xlsx(db, ctx, start, end)
    name = f"gst-register-{start or 'all'}-to-{end or 'today'}.xlsx"
    return Response(
        content=data,
        media_type=XLSX,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
            "Cache-Control": "private, no-store",
        },
    )


@router.post("/invoices/{invoice_id}/reminder", response_model=schemas.ReminderOut)
async def payment_reminder(invoice_id: uuid.UUID, ctx: Billing, db: DbSession) -> schemas.ReminderOut:
    """A WhatsApp reminder for the balance due, with the invoice link (and UPI ID in India)."""
    return await documents.payment_reminder(db, ctx, invoice_id)


@router.post("/invoices", response_model=schemas.InvoiceOut, status_code=status.HTTP_201_CREATED)
async def create_invoice(body: schemas.InvoiceIn, ctx: Billing, db: DbSession) -> schemas.InvoiceOut:
    return await billing.create_invoice(db, ctx, body)


@router.get("/invoices/{invoice_id}", response_model=schemas.InvoiceOut)
async def get_invoice(invoice_id: uuid.UUID, ctx: Billing, db: DbSession) -> schemas.InvoiceOut:
    return await billing.get_invoice(db, ctx, invoice_id)


@router.put("/invoices/{invoice_id}", response_model=schemas.InvoiceOut)
async def update_invoice(
    invoice_id: uuid.UUID, body: schemas.InvoiceIn, ctx: Billing, db: DbSession
) -> schemas.InvoiceOut:
    return await billing.update_invoice(db, ctx, invoice_id, body)


@router.post("/invoices/{invoice_id}/cancel", response_model=schemas.InvoiceOut)
async def cancel_invoice(invoice_id: uuid.UUID, ctx: Billing, db: DbSession) -> schemas.InvoiceOut:
    return await billing.cancel_invoice(db, ctx, invoice_id)


@router.get("/invoices/{invoice_id}/credit-notes", response_model=list[schemas.CreditNoteOut])
async def list_credit_notes(
    invoice_id: uuid.UUID, ctx: Billing, db: DbSession
) -> list[schemas.CreditNoteOut]:
    return await credit_notes.list_for_invoice(db, ctx, invoice_id)


@router.post(
    "/invoices/{invoice_id}/credit-notes",
    response_model=schemas.CreditNoteOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_credit_note(
    invoice_id: uuid.UUID, body: schemas.CreditNoteIn, ctx: Billing, db: DbSession
) -> schemas.CreditNoteOut:
    """Lowers what the invoice charges (GST credit note), optionally refunding money now."""
    return await credit_notes.create(db, ctx, invoice_id, body)


@router.get(
    "/credit-notes/{credit_note_id}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def credit_note_pdf(credit_note_id: uuid.UUID, ctx: Billing, db: DbSession) -> Response:
    return _pdf_response(await credit_notes.document(db, ctx, credit_note_id), inline=False)


@router.get("/invoices/{invoice_id}/revisions", response_model=list[schemas.RevisionOut])
async def invoice_revisions(invoice_id: uuid.UUID, ctx: Billing, db: DbSession) -> list[schemas.RevisionOut]:
    return await billing.invoice_revisions(db, ctx, invoice_id)


@router.get(
    "/invoices/{invoice_id}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def invoice_pdf(invoice_id: uuid.UUID, ctx: Billing, db: DbSession) -> Response:
    billing.require_read(ctx)
    return _pdf_response(await documents.render(db, ctx, ShareDocument.INVOICE, invoice_id), inline=False)


# --- payments -------------------------------------------------------------------------------


@router.get("/payments", response_model=Page[schemas.PaymentOut])
async def list_payments(
    ctx: Billing,
    db: DbSession,
    page: Pages,
    client_id: uuid.UUID | None = None,
    order_id: uuid.UUID | None = None,
    invoice_id: uuid.UUID | None = None,
    start: Annotated[date | None, Query(description="Received on or after")] = None,
    end: Annotated[date | None, Query(description="Received on or before")] = None,
    unlinked: Annotated[bool, Query(description="Only active payments not on any invoice")] = False,
) -> Page[schemas.PaymentOut]:
    return await billing.list_payments(
        db,
        ctx,
        page,
        client_id=client_id,
        order_id=order_id,
        invoice_id=invoice_id,
        start=start,
        end=end,
        unlinked=unlinked,
    )


@router.post("/payments", response_model=schemas.PaymentOut, status_code=status.HTTP_201_CREATED)
async def create_payment(body: schemas.PaymentIn, ctx: Billing, db: DbSession) -> schemas.PaymentOut:
    return await billing.create_payment(db, ctx, body)


@router.get("/payments/{payment_id}", response_model=schemas.PaymentOut)
async def get_payment(payment_id: uuid.UUID, ctx: Billing, db: DbSession) -> schemas.PaymentOut:
    return await billing.get_payment(db, ctx, payment_id)


@router.put("/payments/{payment_id}/proof", response_model=schemas.PaymentOut)
async def set_payment_proof(
    payment_id: uuid.UUID, body: schemas.PaymentProofIn, ctx: Billing, db: DbSession
) -> schemas.PaymentOut:
    """Attach a screenshot or photo of the payment (UPI screen, cheque, bank slip)."""
    return await billing.set_payment_proof(db, ctx, payment_id, body.image)


@router.get(
    "/payments/{payment_id}/proof", response_class=Response, responses={200: {"content": {"image/jpeg": {}}}}
)
async def payment_proof(payment_id: uuid.UUID, ctx: Billing, db: DbSession) -> Response:
    return Response(
        await billing.payment_proof(db, ctx, payment_id),
        media_type="image/jpeg",
        headers={"Cache-Control": "private, no-store"},
    )


@router.post("/payments/{payment_id}/link", response_model=schemas.PaymentOut)
async def link_payment(
    payment_id: uuid.UUID, data: schemas.PaymentLinkIn, ctx: Billing, db: DbSession
) -> schemas.PaymentOut:
    """Count a payment recorded earlier towards an invoice, or set `invoice_id` to null to unlink."""
    return await billing.link_payment(db, ctx, payment_id, data)


@router.post("/payments/{payment_id}/void", response_model=schemas.PaymentOut)
async def void_payment(payment_id: uuid.UUID, ctx: Billing, db: DbSession) -> schemas.PaymentOut:
    return await billing.void_payment(db, ctx, payment_id)


@router.get(
    "/payments/{payment_id}/receipt",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def receipt_pdf(payment_id: uuid.UUID, ctx: Billing, db: DbSession) -> Response:
    billing.require_read(ctx)
    return _pdf_response(await documents.render(db, ctx, ShareDocument.RECEIPT, payment_id), inline=False)


# --- expenses -------------------------------------------------------------------------------


@router.get("/suppliers", response_model=list[suppliers.SupplierOut])
async def list_suppliers(ctx: Billing, db: DbSession) -> list[suppliers.SupplierOut]:
    return await suppliers.list_suppliers(db, ctx)


@router.post("/suppliers", response_model=suppliers.SupplierOut, status_code=status.HTTP_201_CREATED)
async def create_supplier(body: suppliers.SupplierIn, ctx: Billing, db: DbSession) -> suppliers.SupplierOut:
    return await suppliers.save_supplier(db, ctx, body)


@router.put("/suppliers/{supplier_id}", response_model=suppliers.SupplierOut)
async def update_supplier(
    supplier_id: uuid.UUID, body: suppliers.SupplierIn, ctx: Billing, db: DbSession
) -> suppliers.SupplierOut:
    return await suppliers.save_supplier(db, ctx, body, supplier_id)


@router.delete("/suppliers/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_supplier(supplier_id: uuid.UUID, ctx: Billing, db: DbSession) -> Response:
    await suppliers.archive_supplier(db, ctx, supplier_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/expense-categories", response_model=list[overheads.ExpenseCategoryOut])
async def list_expense_categories(ctx: Billing, db: DbSession) -> list[overheads.ExpenseCategoryOut]:
    """The studio's own expense categories (the built-in ones are the `ExpenseCategory` values)."""
    return await overheads.list_categories(db, ctx)


@router.post(
    "/expense-categories", response_model=overheads.ExpenseCategoryOut, status_code=status.HTTP_201_CREATED
)
async def create_expense_category(
    body: overheads.ExpenseCategoryIn, ctx: Billing, db: DbSession
) -> overheads.ExpenseCategoryOut:
    return await overheads.save_category(db, ctx, body)


@router.put("/expense-categories/{category_id}", response_model=overheads.ExpenseCategoryOut)
async def update_expense_category(
    category_id: uuid.UUID, body: overheads.ExpenseCategoryIn, ctx: Billing, db: DbSession
) -> overheads.ExpenseCategoryOut:
    return await overheads.save_category(db, ctx, body, category_id)


@router.delete("/expense-categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_expense_category(category_id: uuid.UUID, ctx: Billing, db: DbSession) -> Response:
    await overheads.archive_category(db, ctx, category_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/overheads", response_model=list[overheads.OverheadOut])
async def list_overheads(ctx: Billing, db: DbSession) -> list[overheads.OverheadOut]:
    """Fixed monthly costs the studio-level P&L counts each month."""
    return await overheads.list_overheads(db, ctx)


@router.post("/overheads", response_model=overheads.OverheadOut, status_code=status.HTTP_201_CREATED)
async def create_overhead(body: overheads.OverheadIn, ctx: Billing, db: DbSession) -> overheads.OverheadOut:
    return await overheads.save_overhead(db, ctx, body)


@router.put("/overheads/{overhead_id}", response_model=overheads.OverheadOut)
async def update_overhead(
    overhead_id: uuid.UUID, body: overheads.OverheadIn, ctx: Billing, db: DbSession
) -> overheads.OverheadOut:
    return await overheads.save_overhead(db, ctx, body, overhead_id)


@router.delete("/overheads/{overhead_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_overhead(overhead_id: uuid.UUID, ctx: Billing, db: DbSession) -> Response:
    await overheads.delete_overhead(db, ctx, overhead_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/expenses", response_model=Page[schemas.ExpenseOut])
async def list_expenses(
    ctx: Billing,
    db: DbSession,
    page: Pages,
    order_id: uuid.UUID | None = None,
    crew_member_id: uuid.UUID | None = None,
    start: date | None = None,
    end: date | None = None,
) -> Page[schemas.ExpenseOut]:
    return await billing.list_expenses(
        db, ctx, page, order_id=order_id, crew_member_id=crew_member_id, start=start, end=end
    )


@router.post("/expenses", response_model=schemas.ExpenseOut, status_code=status.HTTP_201_CREATED)
async def create_expense(body: schemas.ExpenseIn, ctx: Billing, db: DbSession) -> schemas.ExpenseOut:
    return await billing.save_expense(db, ctx, body)


@router.put("/expenses/{expense_id}", response_model=schemas.ExpenseOut)
async def update_expense(
    expense_id: uuid.UUID, body: schemas.ExpenseIn, ctx: Billing, db: DbSession
) -> schemas.ExpenseOut:
    return await billing.save_expense(db, ctx, body, expense_id)


@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_expense(expense_id: uuid.UUID, ctx: Billing, db: DbSession) -> Response:
    await billing.delete_expense(db, ctx, expense_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- quotations -----------------------------------------------------------------------------


@router.post("/quotations/images/upload", response_model=schemas.UploadTicket)
async def quotation_image_upload(body: schemas.QuoteImageUploadIn, ctx: Billing) -> schemas.UploadTicket:
    """A presigned upload for an image block in the quotation designer (PNG or JPG, up to 2 MB).
    Save the returned key in the block; only this studio's quotation images print."""
    return documents.quote_image_upload(ctx, body)


@router.post("/quotations/upload", response_model=schemas.UploadTicket)
async def quotation_upload(body: schemas.QuotationUploadIn, ctx: Billing) -> schemas.UploadTicket:
    return documents.quotation_upload(ctx, body)


@router.get("/quotations", response_model=list[schemas.QuotationOut])
async def list_quotations(
    ctx: Billing,
    db: DbSession,
    client_id: uuid.UUID | None = None,
    order_id: uuid.UUID | None = None,
) -> list[schemas.QuotationOut]:
    return await documents.list_quotations(db, ctx, client_id, order_id)


@router.post("/quotations", response_model=schemas.QuotationOut, status_code=status.HTTP_201_CREATED)
async def create_quotation(body: schemas.QuotationIn, ctx: Billing, db: DbSession) -> schemas.QuotationOut:
    return await documents.create_quotation(db, ctx, body)


@router.get("/quotations/{quotation_id}", response_model=schemas.QuotationOut)
async def get_quotation(quotation_id: uuid.UUID, ctx: Billing, db: DbSession) -> schemas.QuotationOut:
    return await documents.get_quotation(db, ctx, quotation_id)


@router.post("/quotations/{quotation_id}/versions", response_model=schemas.QuotationOut)
async def add_quotation_version(
    quotation_id: uuid.UUID, body: schemas.QuotationVersionIn, ctx: Billing, db: DbSession
) -> schemas.QuotationOut:
    return await documents.add_quotation_version(db, ctx, quotation_id, body)


@router.post("/quotations/build", response_model=schemas.QuotationOut, status_code=status.HTTP_201_CREATED)
async def build_quotation(
    body: schemas.QuotationBuildIn, ctx: Billing, db: DbSession
) -> schemas.QuotationOut:
    return await documents.build_quotation(db, ctx, body)


@router.put("/quotations/{quotation_id}/draft", response_model=schemas.QuotationOut)
async def save_quotation_draft(
    quotation_id: uuid.UUID, body: schemas.QuotationDraftIn, ctx: Billing, db: DbSession
) -> schemas.QuotationOut:
    return await documents.save_draft(db, ctx, quotation_id, body)


@router.post("/quotations/{quotation_id}/revise", response_model=schemas.QuotationOut)
async def revise_quotation(
    quotation_id: uuid.UUID, body: schemas.QuotationReviseIn, ctx: Billing, db: DbSession
) -> schemas.QuotationOut:
    return await documents.revise_quotation(db, ctx, quotation_id, body)


@router.post("/quotations/{quotation_id}/agree", response_model=schemas.QuotationOut)
async def agree_quotation(
    quotation_id: uuid.UUID, body: schemas.AgreeIn, ctx: Billing, db: DbSession
) -> schemas.QuotationOut:
    """Fixes a sent version as the agreed quotation (the studio's final step)."""
    return await documents.agree(db, ctx, quotation_id, body.version)


@router.post("/quotations/{quotation_id}/sent", response_model=schemas.QuotationOut)
async def mark_quotation_sent(quotation_id: uuid.UUID, ctx: Billing, db: DbSession) -> schemas.QuotationOut:
    return await documents.mark_sent(db, ctx, quotation_id)


@router.post(
    "/quotations/{quotation_id}/duplicate",
    response_model=schemas.QuotationOut,
    status_code=status.HTTP_201_CREATED,
)
async def duplicate_quotation(
    quotation_id: uuid.UUID, body: schemas.QuotationDuplicateIn, ctx: Billing, db: DbSession
) -> schemas.QuotationOut:
    """Copies this quotation into another booking as a new draft (returns the target's quotation).
    The packages, prices, add-ons, design and notes are copied; the functions, dates and names come
    from the target booking. Sent state, the family's comments and acceptance are never copied."""
    return await documents.duplicate_quotation(db, ctx, quotation_id, body)


@router.post("/quotations/{quotation_id}/extend", response_model=schemas.QuotationOut)
async def extend_quotation(
    quotation_id: uuid.UUID, body: schemas.QuotationExtendIn, ctx: Billing, db: DbSession
) -> schemas.QuotationOut:
    """Moves the sent quotation's "valid until" date, so the family can accept it again."""
    return await documents.extend_quotation(db, ctx, quotation_id, body)


@router.post("/quotations/{quotation_id}/expiry-reminder", response_model=schemas.QuoteNudgeOut)
async def quotation_expiry_reminder(
    quotation_id: uuid.UUID, ctx: Billing, db: DbSession
) -> schemas.QuoteNudgeOut:
    """A WhatsApp reminder to the family about the quotation's validity, for the studio to send
    from its own WhatsApp (no template message)."""
    return await documents.expiry_nudge(db, ctx, quotation_id)


@router.get("/quotations/{quotation_id}/invoice-lines", response_model=schemas.QuoteInvoiceLines)
async def quotation_invoice_lines(
    quotation_id: uuid.UUID, ctx: Billing, db: DbSession
) -> schemas.QuoteInvoiceLines:
    return await documents.invoice_lines(db, ctx, quotation_id)


@router.get(
    "/quotations/{quotation_id}/versions/{version}/file",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def quotation_file(quotation_id: uuid.UUID, version: int, ctx: Billing, db: DbSession) -> Response:
    return _pdf_response(await documents.quotation_file(db, ctx, quotation_id, version), inline=True)


@router.post(
    "/quotations/{quotation_id}/preview",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def quotation_preview(
    quotation_id: uuid.UUID, body: schemas.QuotationDraftIn, ctx: Billing, db: DbSession
) -> Response:
    """The PDF of unsaved maker content (the live preview). Nothing is saved."""
    return _pdf_response(await documents.preview_draft(db, ctx, quotation_id, body.content), inline=True)


# --- booking PDF and share links ------------------------------------------------------------


@router.get(
    "/orders/{order_id}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def order_pdf(order_id: uuid.UUID, ctx: Billing, db: DbSession) -> Response:
    billing.require_read(ctx)
    return _pdf_response(await documents.render(db, ctx, ShareDocument.ORDER, order_id), inline=False)


@router.get("/shares", response_model=list[schemas.ShareOut])
async def list_shares(
    ctx: Billing, db: DbSession, document_type: ShareDocument, document_id: uuid.UUID
) -> list[schemas.ShareOut]:
    return await documents.list_shares(db, ctx, document_type, document_id)


@router.post("/shares", response_model=schemas.ShareOut)
async def create_share(body: schemas.ShareIn, ctx: Billing, db: DbSession) -> schemas.ShareOut:
    return await documents.create_share(db, ctx, body)


@router.delete("/shares/{share_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_share(share_id: uuid.UUID, ctx: Billing, db: DbSession) -> Response:
    await documents.revoke_share(db, ctx, share_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@public_router.get(
    "/share/{token}",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    dependencies=[Depends(rate_limit.limit_by_ip("share", limit=120, window_seconds=3600))],
)
async def open_share(
    token: str,
    db: DbSession,
    viewer: OptionalSession,
    version: Annotated[int, Query(ge=1)] | None = None,
) -> Response:
    """Login-free document link sent to clients; counts each open, except the studio's own team
    checking the link while signed in. Quotations can ask for one sent version by number."""
    viewer_id = viewer.user.id if viewer else None
    return _pdf_response(await documents.open_share(db, token, version, viewer_id), inline=True)


@public_router.get(
    "/share/{token}/info",
    response_model=schemas.ShareInfo,
    dependencies=[Depends(rate_limit.limit_by_ip("share", limit=120, window_seconds=3600))],
)
async def share_info(token: str, db: DbSession) -> schemas.ShareInfo:
    """What a share link shows (the page around a quotation, with its Accept button)."""
    return await documents.share_info(db, token)


@public_router.post(
    "/share/{token}/comments",
    response_model=schemas.ShareInfo,
    dependencies=[Depends(rate_limit.limit_by_ip("share-comment", limit=20, window_seconds=3600))],
)
async def comment_share(token: str, body: schemas.QuoteCommentIn, db: DbSession) -> schemas.ShareInfo:
    """The family asks the studio for changes to the sent quotation."""
    return await documents.comment_share(db, token, body)


@public_router.post(
    "/share/{token}/accept",
    response_model=schemas.ShareInfo,
    dependencies=[Depends(rate_limit.limit_by_ip("share-accept", limit=10, window_seconds=3600))],
)
async def accept_share(token: str, body: schemas.ShareAcceptIn, db: DbSession) -> schemas.ShareInfo:
    """The family accepts the quotation version they see (recorded; not a signature)."""
    return await documents.accept_share(db, token, body.name)


@public_router.post(
    "/share/{token}/payment-reports",
    status_code=204,
    dependencies=[Depends(rate_limit.limit_by_ip("share-payment-report", limit=12, window_seconds=3600))],
)
async def report_payment(token: str, body: schemas.ProofIn, db: DbSession) -> Response:
    await proofs.submit(db, token, body)
    return Response(status_code=204)


@public_router.get(
    "/share/{token}/files/{kind}",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    dependencies=[Depends(rate_limit.limit_by_ip("share", limit=120, window_seconds=3600))],
)
async def tracked_booking_file(
    token: str, kind: Literal["quotation", "booking"], db: DbSession, viewer: OptionalSession
) -> Response:
    """The quotation or booking summary of the booking a family's link follows."""
    doc = await documents.tracked_file(db, token, kind, None, viewer.user.id if viewer else None)
    return _pdf_response(doc, inline=True)


@public_router.get(
    "/share/{token}/files/{kind}/{doc_id}",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    dependencies=[Depends(rate_limit.limit_by_ip("share", limit=120, window_seconds=3600))],
)
async def tracked_file(
    token: str,
    kind: Literal["invoice", "receipt"],
    doc_id: uuid.UUID,
    db: DbSession,
    viewer: OptionalSession,
) -> Response:
    """An issued invoice or a receipt of the booking a family's link follows."""
    doc = await documents.tracked_file(db, token, kind, doc_id, viewer.user.id if viewer else None)
    return _pdf_response(doc, inline=True)


@public_router.get(
    "/share/{token}/cover",
    response_class=Response,
    responses={200: {"content": {"image/jpeg": {}, "image/png": {}}}},
    dependencies=[Depends(rate_limit.limit_by_ip("share", limit=120, window_seconds=3600))],
)
async def share_cover(token: str, db: DbSession) -> Response:
    """The cover photo of the web quote on a quotation link (paid plans)."""
    image = await documents.share_cover(db, token)
    media = "image/png" if image.startswith(PNG_SIGNATURE) else "image/jpeg"
    return Response(image, media_type=media, headers={"Cache-Control": "private, max-age=600"})


@public_router.get(
    "/document-fonts/{name}",
    response_class=FileResponse,
    dependencies=[Depends(rate_limit.ceiling_by_ip("document-fonts", limit=600, window_seconds=600))],
)
async def document_font(name: str) -> FileResponse:
    """A bundled OFL font the web quote uses (the same files the PDFs embed)."""
    path = web_quote.font_path(name)
    if path is None:
        raise NotFoundError("Font not found.")
    return FileResponse(
        path, media_type="font/woff2", headers={"Cache-Control": "public, max-age=31536000, immutable"}
    )


@public_router.post(
    "/share/{token}/review",
    response_model=schemas.ShareInfo,
    dependencies=[Depends(rate_limit.limit_by_ip("share-review", limit=10, window_seconds=3600))],
)
async def family_review(token: str, body: family_reviews.FamilyReviewIn, db: DbSession) -> schemas.ShareInfo:
    """After delivery: the family's review on its booking link. The studio approves it before it
    shows on the studio page."""
    link = await documents._live_link(db, token, lock=True)
    order = await plan.linked_order(db, link)
    if order is None:
        raise NotFoundError("This link doesn't take reviews.", code="not_trackable")
    await family_reviews.submit(db, order, body)
    return await documents.share_info(db, token)


@public_router.post(
    "/share/{token}/paid",
    response_model=schemas.ShareInfo,
    dependencies=[Depends(rate_limit.limit_by_ip("share-paid", limit=12, window_seconds=3600))],
)
async def report_booking_payment(
    token: str, body: schemas.PaymentReportIn, db: DbSession
) -> schemas.ShareInfo:
    """The family's "I've paid" on its booking link. The studio approves it before it counts."""
    await plan.submit_report(db, token, body)
    return await documents.share_info(db, token)


@router.get("/orders/{order_id}/payment-plan", response_model=schemas.PaymentPlanOut)
async def payment_plan(order_id: uuid.UUID, ctx: Billing, db: DbSession) -> schemas.PaymentPlanOut:
    return await plan.get_plan(db, ctx, order_id)


@router.put("/orders/{order_id}/payment-plan", response_model=schemas.PaymentPlanOut)
async def save_payment_plan(
    order_id: uuid.UUID, body: schemas.PaymentPlanIn, ctx: Billing, db: DbSession
) -> schemas.PaymentPlanOut:
    """Replaces the booking's instalments (up to 12)."""
    return await plan.save_plan(db, ctx, order_id, body)


@router.post("/orders/{order_id}/payment-reports/{report_id}", response_model=schemas.PaymentPlanOut)
async def review_booking_payment_report(
    order_id: uuid.UUID,
    report_id: uuid.UUID,
    body: schemas.ReviewPaymentReport,
    ctx: Billing,
    db: DbSession,
) -> schemas.PaymentPlanOut:
    """Approve (records the payment and its receipt, with any corrections) or decline the report."""
    return await plan.review_report(db, ctx, order_id, report_id, body)


@router.post("/orders/{order_id}/payment-reports/{report_id}/read", response_model=Extraction)
async def read_booking_payment_report(
    order_id: uuid.UUID, report_id: uuid.UUID, ctx: Billing, db: DbSession
) -> Extraction:
    """Read with AI: a draft amount, date and UTR from the report's screenshot. Nothing is saved."""
    return await plan.read_report(db, ctx, order_id, report_id)


@router.post("/orders/{order_id}/payment-plan/preset", response_model=schemas.PaymentPlanIn)
async def apply_plan_preset(
    order_id: uuid.UUID, body: schemas.ApplyPresetIn, ctx: Billing, db: DbSession
) -> schemas.PaymentPlanIn:
    """A saved plan worked out for this booking (amounts and dates) for the studio to check and save."""
    return await plan.apply_preset(db, ctx, order_id, body.preset_id)


@router.get("/plan-presets", response_model=list[schemas.PlanPreset])
async def plan_presets(ctx: Billing) -> list[schemas.PlanPreset]:
    return await plan.get_presets(ctx)


@router.put("/plan-presets", response_model=list[schemas.PlanPreset])
async def save_plan_presets(
    body: schemas.PlanPresetsIn, ctx: Billing, db: DbSession
) -> list[schemas.PlanPreset]:
    """Replaces the studio's saved payment plans (up to 10)."""
    return await plan.save_presets(db, ctx, body)


@router.get("/payment-reminder-rule", response_model=schemas.ReminderRuleOut)
async def payment_reminder_rule(ctx: Billing, db: DbSession) -> schemas.ReminderRuleOut:
    return await reminders.get_rule(db, ctx)


@router.put("/payment-reminder-rule", response_model=schemas.ReminderRuleOut)
async def save_payment_reminder_rule(
    body: schemas.ReminderRule, ctx: Billing, db: DbSession
) -> schemas.ReminderRuleOut:
    """When instalment reminders become due, and whether they also go out automatically."""
    return await reminders.save_rule(db, ctx, body)


@router.get("/payment-reminders", response_model=list[schemas.PaymentReminderOut])
async def ready_payment_reminders(ctx: Billing, db: DbSession) -> list[schemas.PaymentReminderOut]:
    """Every instalment reminder ready to send from the studio's own WhatsApp."""
    return await reminders.list_ready(db, ctx)


@router.post("/payment-reminders/{reminder_id}/{action}", status_code=status.HTTP_204_NO_CONTENT)
async def handle_payment_reminder(
    reminder_id: uuid.UUID, action: Literal["sent", "dismiss"], ctx: Billing, db: DbSession
) -> Response:
    """The studio sent the draft from its WhatsApp (`sent`) or chose not to (`dismiss`)."""
    await reminders.mark(db, ctx, reminder_id, action)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/booking-payment-reports/{report_id}/screenshot", response_class=Response)
async def booking_report_screenshot(report_id: uuid.UUID, ctx: Billing, db: DbSession) -> Response:
    return Response(
        await plan.report_image(db, ctx, report_id),
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store"},
    )


@router.get("/invoices/{invoice_id}/payment-reports", response_model=list[schemas.ProofOut])
async def payment_reports(invoice_id: uuid.UUID, ctx: Billing, db: DbSession) -> list[schemas.ProofOut]:
    return await proofs.list_proofs(db, ctx, invoice_id)


@router.post("/invoices/{invoice_id}/payment-reports/{proof_id}", status_code=204)
async def review_payment_report(
    invoice_id: uuid.UUID, proof_id: uuid.UUID, body: schemas.ReviewProof, ctx: Billing, db: DbSession
) -> Response:
    await proofs.review(db, ctx, invoice_id, proof_id, body.decision)
    return Response(status_code=204)


@router.get("/payment-reports/{proof_id}/screenshot", response_class=Response)
async def proof_screenshot(proof_id: uuid.UUID, ctx: Billing, db: DbSession) -> Response:
    return Response(
        await proofs.image(db, ctx, proof_id), media_type="image/jpeg", headers={"Cache-Control": "no-store"}
    )
