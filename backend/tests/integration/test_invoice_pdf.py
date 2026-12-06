"""The invoice PDF: header, summary band, parties, items, the GST breakdown with a strong total, paid
so far and balance, the payments received, and the live preview of unsaved editor values."""

import base64
import re
import zlib
from datetime import date
from typing import Any

from reportlab.platypus import Paragraph, Table

from app.features.billing import gst, pdf
from app.features.billing.models import TaxMode
from tests.conftest import Api, ClientFactory
from tests.helpers import booking_payload, create_client_record, manual_invoicing, owner_with_studio

# --- the PDF itself (no database) -------------------------------------------------------------

DASH = chr(0x2013)  # en dash


def _texts(flowables: list[Any]) -> list[str]:
    """Every piece of text in the story: paragraphs (markup removed) and plain table cells."""
    out: list[str] = []
    for f in flowables:
        if isinstance(f, Paragraph):
            out.append(re.sub(r"<[^>]+>", "", f.text).replace("&amp;", "&"))
        elif isinstance(f, Table):
            for row in f._cellvalues:  # type: ignore[attr-defined]
                for cell in row:
                    out += _texts(cell if isinstance(cell, list) else [cell])
        elif isinstance(f, str):
            out.append(f)
        elif hasattr(f, "_content"):  # KeepTogether
            out += _texts(f._content)
    return out


def _invoice(
    *,
    intra: bool = True,
    mode: TaxMode = TaxMode.EXCLUSIVE,
    payments: list[pdf.InvoicePaymentData] | None = None,
    country: str = "IN",
    **extra: Any,
) -> pdf.InvoiceData:
    specs = [("Wedding photography", 1, 250_000_00, 18), ("Album, 40 pages", 2, 12_500_00, 12)]
    amounts = [gst.line_amounts(q, p, r, mode) for _, q, p, r in specs]
    t = gst.totals(amounts, intra_state=intra)
    pays = payments if payments is not None else []
    fields: dict[str, Any] = {
        "letterhead": pdf.Letterhead(
            name="Lumen Frames",
            address="12 Lake Road, Bhopal",
            phone="+91 98765 43210",
            email="hello@lumen.test",
            gstin="23ABCDE1234F1Z5" if country == "IN" else None,
            state_code="23",
            bank_details="A/c 000111222333, IFSC HDFC0000001",
            country=country,
            upi_id="lumen@okhdfc" if country == "IN" else None,
        ),
        "number": "INV-0042",
        "issue_date": date(2026, 12, 6),
        "due_date": date(2026, 12, 20),
        "client_name": "Rohan Mehta",
        "client_address": "44 MG Road, Indore",
        "client_phone": "+91 91234 56789",
        "place_of_supply": "23" if intra else "27",
        "tax_mode": mode,
        "lines": [
            pdf.InvoiceLineData(
                d, "998386", q, p, r if mode != TaxMode.NONE else 0, a.taxable_paise, a.tax_paise
            )
            for (d, q, p, r), a in zip(specs, amounts, strict=True)
        ],
        "subtotal_paise": t.subtotal_paise,
        "cgst_paise": t.cgst_paise,
        "sgst_paise": t.sgst_paise,
        "igst_paise": t.igst_paise,
        "total_paise": t.total_paise,
        "paid_paise": sum(p.amount_paise for p in pays),
        "notes": "Thank you.",
        "cancelled": False,
        "version": 1,
        "payments": pays,
        "today": date(2026, 12, 6),
        "booking_title": "Aarav and Diya wedding",
        "event_dates": [date(2026, 11, 28), date(2026, 11, 30)],
    }
    fields.update(extra)
    return pdf.InvoiceData(**fields)


ADVANCE = pdf.InvoicePaymentData(date(2026, 10, 2), "upi", 50_000_00, "RCPT-0003", "UTR 4512")
SECOND = pdf.InvoicePaymentData(date(2026, 11, 20), "bank_transfer", 30_000_00, "RCPT-0009")


def _after(texts: list[str], label: str) -> str:
    """The text that follows a label (a totals row's amount)."""
    return texts[texts.index(label) + 1]


def test_intra_state_invoice_shows_cgst_sgst_total_paid_balance_and_payments() -> None:
    d = _invoice(payments=[ADVANCE, SECOND])
    texts = _texts(pdf.invoice_story(d)[0])
    # Rs. 2,50,000 + 2 x 12,500 = 2,75,000 taxable; 18% of 2,50,000 + 12% of 25,000 = 48,000 tax.
    assert d.subtotal_paise == 275_000_00 and d.cgst_paise == d.sgst_paise == 24_000_00
    assert d.total_paise == 323_000_00
    assert "TAX INVOICE" in texts and "INV-0042" in texts
    assert _after(texts, "Taxable value") == "Rs. 2,75,000.00"
    assert _after(texts, "CGST") == "Rs. 24,000.00" and _after(texts, "SGST") == "Rs. 24,000.00"
    assert "IGST" not in texts
    assert _after(texts, "Total") == "Rs. 3,23,000.00"
    assert _after(texts, "Paid so far") == "Rs. 80,000.00"
    assert _after(texts, "Balance due") == "Rs. 2,43,000.00"
    assert "Rs. 3,23,000.00" in texts  # the summary band's large figure
    assert any("Part paid" in t for t in texts)
    assert "Event dates" in texts and f"28{DASH}30 Nov 2026" in texts
    # Payments received: date, receipt, method, reference, amount; never an instalment schedule.
    assert "Payments received" in texts
    assert texts[texts.index("02 Oct 2026") : texts.index("02 Oct 2026") + 5] == [
        "02 Oct 2026",
        "RCPT-0003",
        "UPI",
        "UTR 4512",
        "Rs. 50,000.00",
    ]
    assert "Bank transfer" in texts and not any("instalment" in t.lower() for t in texts)
    # Billed by / Billed to keep the GST details.
    assert "Billed by" in texts and "Billed to" in texts
    assert any("23ABCDE1234F1Z5" in t for t in texts)
    assert "Place of supply: Madhya Pradesh (23)" in texts
    assert any("SAC 998386" in t and "GST 18%" in t for t in texts)
    assert "All amounts in Indian rupees (Rs.)" in texts
    assert pdf.invoice_pdf(d).startswith(b"%PDF-")


def test_inter_state_inclusive_invoice_shows_igst_and_the_clients_gstin() -> None:
    d = _invoice(intra=False, mode=TaxMode.INCLUSIVE, client_gstin="27AAAPL1234C1ZV")
    texts = _texts(pdf.invoice_story(d)[0])
    assert d.total_paise == 275_000_00 and d.igst_paise and not d.cgst_paise
    assert _after(texts, "IGST") == pdf.rupees(d.igst_paise)
    assert "CGST" not in texts and _after(texts, "Total") == "Rs. 2,75,000.00"
    assert any("27AAAPL1234C1ZV" in t for t in texts)
    assert "Place of supply: Maharashtra (27)" in texts
    assert "Prices include GST." in texts
    assert any("Due" in t for t in texts) and "Payments received" not in texts


def test_no_gst_invoice_has_no_tax_rows_or_column() -> None:
    d = _invoice(mode=TaxMode.NONE, letterhead=pdf.Letterhead("Lumen", None, None, None, None, None, None))
    texts = _texts(pdf.invoice_story(d)[0])
    assert "INVOICE" in texts and "TAX INVOICE" not in texts
    assert "Subtotal" in texts and "Amount" in texts and "Tax" not in texts
    assert not {"CGST", "SGST", "IGST"} & set(texts)
    assert _after(texts, "Total") == "Rs. 2,75,000.00"


def test_status_words_cover_paid_overdue_and_cancelled() -> None:
    paid = _invoice(payments=[pdf.InvoicePaymentData(date(2026, 12, 1), "cash", 323_000_00)])
    assert pdf.invoice_status(paid) == ("Paid in full", "success")
    assert any("paid in full" in t for t in _texts(pdf.invoice_story(paid)[0]))
    late = _invoice(today=date(2026, 12, 21))
    assert pdf.invoice_status(late) == ("Overdue", "danger")
    assert pdf.invoice_status(_invoice(payments=[ADVANCE])) == ("Part paid", "warning")
    cancelled = _invoice(cancelled=True, payments=[ADVANCE])
    texts = _texts(pdf.invoice_story(cancelled)[0])
    assert "CANCELLED INVOICE" in texts and any("Cancelled" in t for t in texts)
    assert "Paid so far" not in texts and "Balance due" not in texts


def test_us_invoice_prints_dollars_and_a_plain_tax() -> None:
    d = _invoice(intra=False, country="US", place_of_supply="00")
    texts = _texts(pdf.invoice_story(d)[0])
    assert "Tax" in texts and "IGST" not in texts and "Place of supply" not in " ".join(texts)
    assert _after(texts, "Total") == "$323,000.00" and "All amounts in US dollars ($)" in texts


def test_design_choices_and_pale_accents_still_render() -> None:
    lay = pdf.InvoiceLayoutData(
        accent="#f3ece1", page_size="letter", show_quantity=False, show_received=False, hidden=["upi"]
    )
    d = _invoice(layout=lay, payments=[ADVANCE], draft=True)
    texts = _texts(pdf.invoice_story(d)[0])
    assert "Qty" not in texts and "Paid so far" not in texts and "Payments received" not in texts
    assert "Draft preview, not issued" in texts
    assert pdf.invoice_pdf(d).startswith(b"%PDF-")


def test_date_span() -> None:
    assert pdf.date_span([]) == ""
    assert pdf.date_span([date(2026, 11, 28)]) == "28 Nov 2026"
    assert pdf.date_span([date(2026, 11, 30), date(2026, 12, 2)]) == f"30 Nov {DASH} 02 Dec 2026"
    assert pdf.date_span([date(2026, 12, 31), date(2027, 1, 1)]) == f"31 Dec 2026 {DASH} 01 Jan 2027"


# --- through the API -------------------------------------------------------------------------


def _pdf_text(content: bytes) -> bytes:
    """The PDF's page content, decompressed, so printed words can be searched."""
    out = b""
    for stream in re.findall(rb"stream\r?\n(.*?)\s*endstream", content, re.S):
        data = stream.strip()
        if data.endswith(b"~>"):  # ReportLab's ASCII85 wrapper around the compressed stream
            data = base64.a85decode(data, adobe=True)
        try:
            out += zlib.decompress(data)
        except zlib.error:
            out += data
    return out


async def _gst_studio(owner: Api) -> str:
    await manual_invoicing(owner)
    profile = (await owner.get("/api/v1/billing/profiles")).json()[0]
    body = {
        **{k: profile[k] for k in ("name", "invoice_prefix", "receipt_prefix")},
        "state_code": "23",
        "gstin": "23AAAAA0000A1Z5",
        "is_default": True,
    }
    assert (await owner.put(f"/api/v1/billing/profiles/{profile['id']}", json=body)).status_code == 200
    return await create_client_record(owner)


async def test_invoice_pdf_and_live_preview(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await _gst_studio(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    advance = (
        await owner.get("/api/v1/billing/payments", params={"client_id": client_id, "unlinked": True})
    ).json()["items"]
    assert len(advance) == 1
    draft = {
        "client_id": client_id,
        "order_id": booking["id"],
        "issue_date": "2026-11-10",
        "apply_payment_ids": [advance[0]["id"]],
        "lines": [{"description": "Wedding photography", "unit_price_paise": 20000000, "gst_rate": 18}],
    }

    # The preview of a new invoice: worked out like saving, nothing saved, no number used up.
    preview = await owner.post("/api/v1/billing/invoices/preview", json=draft)
    assert preview.status_code == 200, preview.text
    assert preview.headers["content-type"] == "application/pdf"
    text = _pdf_text(preview.content)
    for words in (b"INV-0001", b"Draft preview, not issued", b"Rs. 2,36,000.00", b"Rs. 18,000.00"):
        assert words in text, words
    assert b"Payments received" in text and b"Rs. 50,000.00" in text and b"Rs. 1,86,000.00" in text
    assert b"Priya & Arjun wedding" in text or b"Priya &amp; Arjun wedding" in text
    assert (await owner.get("/api/v1/billing/invoices")).json()["total"] == 0

    created = await owner.post("/api/v1/billing/invoices", json=draft)
    assert created.status_code == 201 and created.json()["number"] == "INV-0001"
    inv = created.json()

    # The issued invoice: summary band, GST lines, paid so far and balance, payments, event dates.
    text = _pdf_text((await owner.get(f"/api/v1/billing/invoices/{inv['id']}/pdf")).content)
    for words in (
        b"TAX INVOICE",
        b"INV-0001",
        b"CGST",
        b"SGST",
        b"Paid so far",
        b"Balance due",
        b"Rs. 1,86,000.00",
        b"Part paid",
        b"Event dates",
        b"Payments received",
    ):
        assert words in text, words
    assert b"Draft preview" not in text and b"View it online" not in text

    # Once shared, the PDF carries its view-online link.
    share = await owner.post(
        "/api/v1/billing/shares", json={"document_type": "invoice", "document_id": inv["id"]}
    )
    assert share.status_code in (200, 201), share.text
    text = _pdf_text((await owner.get(f"/api/v1/billing/invoices/{inv['id']}/pdf")).content)
    assert b"View it online" in text

    # A revision's preview keeps the number and shows the next version; another state means IGST.
    revised = await owner.post(
        "/api/v1/billing/invoices/preview",
        params={"invoice_id": inv["id"]},
        json={**draft, "place_of_supply": "27", "apply_payment_ids": []},
    )
    assert revised.status_code == 200, revised.text
    text = _pdf_text(revised.content)
    assert b"INV-0001" in text and b"Revision 2" in text and b"IGST" in text and b"CGST" not in text
    assert (await owner.get(f"/api/v1/billing/invoices/{inv['id']}")).json()["version"] == 1

    # The preview checks what saving checks.
    bad = await owner.post(
        "/api/v1/billing/invoices/preview", json={**draft, "lines": [{**draft["lines"][0], "gst_rate": 7}]}
    )
    assert bad.status_code == 422
