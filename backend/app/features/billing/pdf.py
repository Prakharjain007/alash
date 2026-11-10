"""Server-rendered PDFs: tax invoice, payment receipt and booking (order) summary.

Built with ReportLab's standard fonts, which lack the ₹ glyph, so amounts print as "Rs.",
the usual form on Indian invoices.
"""

from dataclasses import dataclass
from datetime import date
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.features.billing import gst

INK = colors.HexColor("#292421")  # Alash Deep Espresso
LINE = colors.HexColor("#dce0e7")
SOFT = colors.HexColor("#545c75")

_styles = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=_styles["Heading1"], textColor=INK, fontSize=18, spaceAfter=2)
BODY = ParagraphStyle("body", parent=_styles["BodyText"], textColor=INK, fontSize=9.5, leading=13)
SMALL = ParagraphStyle("small", parent=BODY, textColor=SOFT, fontSize=8.5, leading=11)
RIGHT = ParagraphStyle("right", parent=BODY, alignment=TA_RIGHT)


def rupees(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    whole, frac = divmod(abs(paise), 100)
    digits = str(whole)
    if len(digits) > 3:  # Indian grouping: 2,50,000
        head, tail = digits[:-3], digits[-3:]
        groups: list[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join([*groups, tail])
    return f"{sign}Rs. {digits}.{frac:02d}"


def fmt_date(d: date | None) -> str:
    return d.strftime("%d %b %Y") if d else ""


def _esc(text: str | None) -> str:
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")


@dataclass
class Letterhead:
    name: str
    address: str | None
    phone: str | None
    email: str | None
    gstin: str | None
    state_code: str | None
    bank_details: str | None


def _header(lh: Letterhead, title: str, meta: list[tuple[str, str]]) -> list[object]:
    contact = " | ".join(x for x in (lh.phone, lh.email) if x)
    left = [Paragraph(_esc(lh.name), H1)]
    if lh.address:
        left.append(Paragraph(_esc(lh.address), SMALL))
    if contact:
        left.append(Paragraph(_esc(contact), SMALL))
    if lh.gstin:
        state = gst.STATES.get(lh.state_code or "", "")
        left.append(Paragraph(f"GSTIN {lh.gstin} ({state})", SMALL))
    right = [Paragraph(f"<b>{title}</b>", ParagraphStyle("t", parent=RIGHT, fontSize=14, leading=18))]
    right += [Paragraph(f"{_esc(k)}: <b>{_esc(v)}</b>", RIGHT) for k, v in meta]
    table = Table([[left, right]], colWidths=[105 * mm, 75 * mm])
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 1, INK),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ]
        )
    )
    return [table, Spacer(1, 6 * mm)]


def _grid(rows: list[list[object]], widths: list[float], numeric_from: int) -> Table:
    table = Table(rows, colWidths=[w * mm for w in widths], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9),
                ("FONT", (0, 1), (-1, -1), "Helvetica", 9),
                ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE),
                ("ALIGN", (numeric_from, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table


def _build(story: list[object], title: str) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=title,
        author="Studio",
    )
    doc.build(story)
    return buffer.getvalue()


@dataclass
class InvoiceLineData:
    description: str
    sac_code: str | None
    quantity: int
    unit_price_paise: int
    gst_rate: int
    taxable_paise: int
    tax_paise: int


@dataclass
class InvoiceData:
    letterhead: Letterhead
    number: str
    issue_date: date
    due_date: date | None
    client_name: str
    client_address: str | None
    client_phone: str | None
    place_of_supply: str
    tax_mode: str
    lines: list[InvoiceLineData]
    subtotal_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int
    paid_paise: int
    notes: str | None
    cancelled: bool
    version: int


def invoice_pdf(d: InvoiceData) -> bytes:
    title = "TAX INVOICE" if d.letterhead.gstin and d.tax_mode != "none" else "INVOICE"
    meta = [("Invoice no.", d.number), ("Date", fmt_date(d.issue_date))]
    if d.due_date:
        meta.append(("Due", fmt_date(d.due_date)))
    if d.version > 1:
        meta.append(("Revision", str(d.version)))
    story = _header(d.letterhead, "CANCELLED INVOICE" if d.cancelled else title, meta)
    bill_to = f"<b>Bill to</b><br/>{_esc(d.client_name)}"
    if d.client_address:
        bill_to += f"<br/>{_esc(d.client_address)}"
    if d.client_phone:
        bill_to += f"<br/>{_esc(d.client_phone)}"
    bill_to += f"<br/>Place of supply: {gst.STATES.get(d.place_of_supply, d.place_of_supply)}"
    story += [Paragraph(bill_to, BODY), Spacer(1, 5 * mm)]
    rows: list[list[object]] = [["#", "Description", "SAC", "Qty", "Rate", "GST", "Taxable", "Tax"]]
    for i, line in enumerate(d.lines, 1):
        rows.append(
            [
                str(i),
                Paragraph(_esc(line.description), BODY),
                line.sac_code or "",
                str(line.quantity),
                rupees(line.unit_price_paise),
                f"{line.gst_rate}%",
                rupees(line.taxable_paise),
                rupees(line.tax_paise),
            ]
        )
    story += [_grid(rows, [8, 62, 15, 10, 24, 12, 26, 23], 3), Spacer(1, 4 * mm)]
    totals: list[tuple[str, int]] = [("Taxable value", d.subtotal_paise)]
    if d.cgst_paise or d.sgst_paise:
        totals += [("CGST", d.cgst_paise), ("SGST", d.sgst_paise)]
    if d.igst_paise:
        totals.append(("IGST", d.igst_paise))
    totals += [
        ("Total", d.total_paise),
        ("Received", d.paid_paise),
        ("Balance due", d.total_paise - d.paid_paise),
    ]
    t = Table([[k, rupees(v)] for k, v in totals], colWidths=[40 * mm, 35 * mm], hAlign="RIGHT")
    t.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                ("FONT", (0, len(totals) - 3), (-1, len(totals) - 3), "Helvetica-Bold", 10),
                ("LINEABOVE", (0, len(totals) - 3), (-1, len(totals) - 3), 0.8, INK),
            ]
        )
    )
    story.append(t)
    if d.tax_mode == "inclusive":
        story.append(Paragraph("Prices include GST.", SMALL))
    if d.notes:
        story += [Spacer(1, 5 * mm), Paragraph(f"<b>Notes</b><br/>{_esc(d.notes)}", BODY)]
    if d.letterhead.bank_details:
        story += [
            Spacer(1, 5 * mm),
            Paragraph(f"<b>Payment details</b><br/>{_esc(d.letterhead.bank_details)}", BODY),
        ]
    story += [Spacer(1, 10 * mm), Paragraph("This is a computer-generated invoice.", SMALL)]
    return _build(story, f"Invoice {d.number}")


@dataclass
class ReceiptData:
    letterhead: Letterhead
    number: str
    paid_on: date
    client_name: str
    amount_paise: int
    method: str
    reference: str | None
    invoice_number: str | None
    booking_title: str | None
    notes: str | None
    voided: bool


def receipt_pdf(d: ReceiptData) -> bytes:
    story = _header(
        d.letterhead,
        "VOID RECEIPT" if d.voided else "PAYMENT RECEIPT",
        [("Receipt no.", d.number), ("Date", fmt_date(d.paid_on))],
    )
    rows = [
        ["Received from", d.client_name],
        ["Amount", rupees(d.amount_paise)],
        ["Method", d.method.replace("_", " ").capitalize()],
    ]
    if d.reference:
        rows.append(["Reference", d.reference])
    if d.invoice_number:
        rows.append(["Against invoice", d.invoice_number])
    if d.booking_title:
        rows.append(["Booking", d.booking_title])
    if d.notes:
        rows.append(["Notes", d.notes])
    t = Table(rows, colWidths=[45 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 10),
                ("FONT", (1, 0), (1, -1), "Helvetica", 10),
                ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story += [
        t,
        Spacer(1, 10 * mm),
        Paragraph("Thank you. This is a computer-generated receipt.", SMALL),
    ]
    return _build(story, f"Receipt {d.number}")


@dataclass
class OrderFunctionData:
    name: str
    when: str
    venue: str | None
    crew: str


@dataclass
class OrderData:
    letterhead: Letterhead
    title: str
    client_name: str
    client_phone: str | None
    package_name: str | None
    total_paise: int
    paid_paise: int
    status: str
    functions: list[OrderFunctionData]
    contacts: list[str]
    notes: str | None
    created_on: date


def order_pdf(d: OrderData) -> bytes:
    story = _header(
        d.letterhead,
        "BOOKING",
        [("Booked on", fmt_date(d.created_on)), ("Status", d.status.capitalize())],
    )
    story += [
        Paragraph(f"<b>{_esc(d.title)}</b>", ParagraphStyle("b", parent=BODY, fontSize=12, leading=16)),
        Paragraph(_esc(" | ".join(x for x in (d.client_name, d.client_phone) if x)), BODY),
        Spacer(1, 4 * mm),
    ]
    rows: list[list[object]] = [["Function", "When", "Venue", "Crew"]]
    for f in d.functions:
        rows.append([f.name, f.when, Paragraph(_esc(f.venue), BODY), Paragraph(_esc(f.crew), BODY)])
    story += [_grid(rows, [35, 40, 55, 50], 99), Spacer(1, 5 * mm)]
    if d.contacts:
        story.append(
            Paragraph("<b>Contacts on the day</b><br/>" + "<br/>".join(_esc(c) for c in d.contacts), BODY)
        )
        story.append(Spacer(1, 4 * mm))
    money = [
        ["Package", d.package_name or "-"],
        ["Total", rupees(d.total_paise)],
        ["Received", rupees(d.paid_paise)],
        ["Balance", rupees(d.total_paise - d.paid_paise)],
    ]
    t = Table(money, colWidths=[40 * mm, 45 * mm])
    t.setStyle(
        TableStyle(
            [
                ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONT", (0, 3), (-1, 3), "Helvetica-Bold", 10),
                ("LINEABOVE", (0, 3), (-1, 3), 0.8, INK),
            ]
        )
    )
    story.append(t)
    if d.notes:
        story += [Spacer(1, 5 * mm), Paragraph(f"<b>Notes</b><br/>{_esc(d.notes)}", BODY)]
    return _build(story, d.title)
