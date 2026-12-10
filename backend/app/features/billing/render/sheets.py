"""Payment receipts and booking sheets on the template renderer, in the studio's invoice look.

Same words and figures as the classic ReportLab versions (pdf.receipt_pdf, pdf.order_pdf); only
the look comes from the design. Studios without an invoice template keep the classic documents.
"""

from __future__ import annotations

from typing import Any

from app.features.billing import pdf, schemas
from app.features.billing.render import html_to_pdf, render
from app.features.billing.render.invoice import letterhead_context


def receipt_context(
    d: pdf.ReceiptData, design: schemas.DocumentDesign, accent: str, page_size: str, margins: str
) -> dict[str, Any]:
    pdf._COUNTRY.set(d.letterhead.country)
    rows = [
        ("Received from", d.client_name),
        *([("Paid by", d.payer_name)] if d.payer_name and d.payer_name != d.client_name else []),
        ("Method", pdf.METHOD_WORDS.get(d.method, d.method.replace("_", " ").capitalize())),
    ]
    if d.reference:
        rows.append(("Reference", d.reference))
    if d.invoice_number:
        rows.append(("Against invoice", d.invoice_number))
    if d.booking_title:
        rows.append(("Booking", d.booking_title))
    return {
        **letterhead_context(d.letterhead, design, accent, page_size, margins),
        "d": d,
        "doc_word": "Void receipt" if d.voided else "Payment receipt",
        "doc_number": d.number,
        "doc_lines": [],
        "doc_alert": "This receipt was voided; the payment does not count." if d.voided else None,
        "amount": pdf.rupees(d.amount_paise),
        "date": pdf.fmt_date(d.paid_on),
        "rows": rows,
    }


def receipt_pdf(
    d: pdf.ReceiptData, design: schemas.DocumentDesign, accent: str, page_size: str, margins: str
) -> bytes:
    return html_to_pdf(render("receipt.html.j2", **receipt_context(d, design, accent, page_size, margins)))


def booking_context(
    d: pdf.OrderData, design: schemas.DocumentDesign, accent: str, page_size: str, margins: str
) -> dict[str, Any]:
    pdf._COUNTRY.set(d.letterhead.country)
    balance = d.total_paise - d.paid_paise
    return {
        **letterhead_context(d.letterhead, design, accent, page_size, margins),
        "d": d,
        "doc_word": "Booking",
        "doc_number": None,
        "doc_lines": [f"Booked on {pdf.fmt_date(d.created_on)}", f"Status: {d.status.capitalize()}"],
        "doc_alert": None,
        "money": [
            ("Package", d.package_name or "-"),
            ("Total", pdf.rupees(d.total_paise)),
            ("Received", pdf.rupees(d.paid_paise)),
        ],
        "balance": pdf.rupees(balance),
    }


def booking_pdf(
    d: pdf.OrderData, design: schemas.DocumentDesign, accent: str, page_size: str, margins: str
) -> bytes:
    return html_to_pdf(render("booking.html.j2", **booking_context(d, design, accent, page_size, margins)))
