"""The invoice document on the template renderer: InvoiceData + the studio's design → HTML → PDF.

Same figures and wording as the classic invoice (pdf.invoice_story): the GST breakdown exactly as
stored, paid so far and balance due, payments received, UPI and bank details, notes and signature in
the studio's order. Only the look comes from the design (fonts, colours, layout, tables, total).
"""

from __future__ import annotations

import base64
from typing import Any

from app.core.region import format_rate, region_of
from app.features.billing import gst, pdf, schemas, upi
from app.features.billing.render import html_to_pdf, image_uri, render
from app.features.billing.render.quotation import look

_TONE = {"success": "ok", "warning": "warn", "danger": "bad"}


def _qr(uri: str) -> str:
    return f"data:image/png;base64,{base64.b64encode(upi.qr_png(uri)).decode()}"


def contact_lines(lh: pdf.Letterhead) -> list[str]:
    """The studio's address, phone and email, and GSTIN, as the header prints them."""
    contact: list[str] = []
    if lh.address:
        contact.append(lh.address)
    line = " · ".join(x for x in (lh.phone, lh.email) if x)
    if line:
        contact.append(line)
    if lh.gstin:
        state = gst.STATES.get(lh.state_code or "", "")
        contact.append(f"GSTIN {lh.gstin}" + (f" ({state})" if state else ""))
    return contact


def letterhead_context(
    lh: pdf.Letterhead, design: schemas.DocumentDesign, accent: str, page_size: str, margins: str
) -> dict[str, Any]:
    """What every templated working document shares: the look, letterhead and footer links."""
    accent = accent if accent.startswith("#") else "#292421"
    styles = look(design, accent, page_size, margins)
    # A working document is a practical page: the design's airier spacing is capped.
    styles["gap_mm"] = min(styles["gap_mm"], 4.5)
    return {
        **styles,
        "lh": lh,
        "contact": contact_lines(lh),
        "links": [(label, pdf._readable(url), url) for label, url in lh.links],
        "logo": image_uri(lh.logo),
        "logo_pos": "left",
        "signature": image_uri(lh.signature),
    }


def context(d: pdf.InvoiceData, design: schemas.DocumentDesign) -> dict[str, Any]:
    pdf._COUNTRY.set(d.letterhead.country)
    lay, lh = d.layout, d.letterhead
    gst_on = pdf._gst()
    taxed = d.tax_mode != "none"
    tax_invoice = bool(lh.gstin and taxed)
    title = "Tax invoice" if tax_invoice else (lay.title_text or "Invoice")
    if d.cancelled:
        title = "Cancelled invoice"
    balance = d.total_paise - d.paid_paise
    visible = [s for s in lay.order if s not in lay.hidden]
    show_upi = "upi" in visible and bool(lh.upi_id) and lh.country == "IN" and balance > 0 and not d.cancelled
    show_bank = "bank" in visible and bool(lh.bank_details)

    labels = {
        "description": "Description",
        "quantity": "Qty",
        "rate": "Rate",
        "taxable": "Taxable",
        "tax": "Tax",
    }
    labels.update(lay.labels)
    if not taxed and labels["taxable"] == "Taxable":
        labels["taxable"] = "Amount"
    show_tax = lay.show_tax_columns and taxed
    lines = []
    for li in d.lines:
        bits = []
        if gst_on and lay.show_sac and li.sac_code:
            bits.append(f"SAC {li.sac_code}")
        if show_tax:
            bits.append(f"{pdf._tax_word()} {format_rate(li.gst_rate)}%")
        lines.append(
            {
                "description": li.description,
                "detail": " · ".join(bits),
                "quantity": li.quantity,
                "rate": pdf.rupees(li.unit_price_paise),
                "taxable": pdf.rupees(li.taxable_paise),
                "tax": pdf.rupees(li.tax_paise),
            }
        )

    meta = [("Invoice no.", d.number), ("Invoice date", pdf.fmt_date(d.issue_date))]
    if d.due_date:
        meta.append(("Due by", pdf.fmt_date(d.due_date)))
    if d.version > 1:
        meta.append(("Revision", str(d.version)))
    dates = pdf.date_span(d.event_dates) if d.event_dates else ""

    pay_by = (["scan the UPI QR"] if show_upi else []) + (["use the bank details"] if show_bank else [])
    if d.cancelled:
        closing = "This invoice has been cancelled; nothing is due on it."
    elif balance <= 0:
        closing = "This invoice is paid in full."
    elif pay_by:
        closing = f"To pay {lh.name}, {' or '.join(pay_by)} below, quoting {d.number}."
    else:
        closing = f"Please quote {d.number} when you pay {lh.name}."

    status, tone = pdf.invoice_status(d)
    upi_card = None
    if show_upi:
        assert lh.upi_id
        uri = upi.pay_uri(lh.upi_id, lh.name, balance, f"Invoice {d.number}")
        upi_card = {"qr": _qr(uri), "amount": pdf.rupees(balance), "id": lh.upi_id}
    words = {"INR": "Indian rupees (Rs.)", "USD": "US dollars ($)"}.get(region_of(lh.country).currency)

    return {
        **letterhead_context(lh, design, lay.accent, lay.page_size, lay.margins),
        "d": d,
        "doc_word": title,
        "doc_number": d.number,
        "doc_lines": [f"Revision {d.version}"] if d.version > 1 else [],
        "doc_alert": "Draft preview, not issued" if d.draft else None,
        "meta": meta,
        "dates": dates,
        "date_label": "Event dates" if len(set(d.event_dates)) > 1 else "Event date",
        "place": (
            f"{gst.STATES.get(d.place_of_supply, d.place_of_supply)} ({d.place_of_supply})"
            if gst_on
            else None
        ),
        "labels": labels,
        "show_qty": lay.show_quantity,
        "show_tax": show_tax,
        "lines": lines,
        "money": [(k, pdf.rupees(v)) for k, v in pdf.invoice_money_rows(d)],
        "total": pdf.rupees(d.total_paise),
        "received": lay.show_received and not d.cancelled,
        "paid": pdf.rupees(d.paid_paise),
        "balance": pdf.rupees(max(0, balance)),
        "status": status,
        "tone": _TONE[tone],
        "show_status": lay.show_received or d.cancelled,
        "closing": closing,
        "inclusive": f"Prices include {pdf._tax_word() if gst_on else 'tax'}."
        if d.tax_mode == "inclusive"
        else None,
        "currency_words": words,
        "payments": [
            {
                "date": pdf.fmt_date(p.paid_on),
                "receipt": p.receipt_number or "",
                "method": pdf.METHOD_WORDS.get(p.method, p.method.replace("_", " ").capitalize()),
                "reference": p.reference or "",
                "amount": pdf.rupees(p.amount_paise),
            }
            for p in sorted(d.payments, key=lambda p: p.paid_on)
        ]
        if lay.show_received
        else [],
        "sections": visible,
        "show_upi": show_upi,
        "show_bank": show_bank,
        "upi": upi_card,
        "footer": lay.footer_text or "This is a computer-generated invoice.",
    }


def invoice_html(d: pdf.InvoiceData, design: schemas.DocumentDesign) -> str:
    return render("invoice.html.j2", **context(d, design))


def invoice_pdf(d: pdf.InvoiceData, design: schemas.DocumentDesign) -> bytes:
    return html_to_pdf(invoice_html(d, design))
