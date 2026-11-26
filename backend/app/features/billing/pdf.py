"""Server-rendered PDFs: tax invoice, payment receipt, booking (order) summary and quotation.

Built with ReportLab's standard fonts, which lack the ₹ glyph, so Indian amounts print as "Rs.",
the usual form on Indian invoices. US pilot studios get dollars and a plain "Tax" instead of GST.
Each *_pdf function sets the studio's country (from its letterhead) for the money formatting below.
"""

from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import date
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.region import format_money, format_rate, region_of
from app.features.billing import gst

_COUNTRY: ContextVar[str] = ContextVar("pdf_country", default="IN")

INK = colors.HexColor("#292421")  # Studio Slate Deep Espresso
LINE = colors.HexColor("#dce0e7")
SOFT = colors.HexColor("#545c75")

_styles = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=_styles["Heading1"], textColor=INK, fontSize=18, spaceAfter=2)
BODY = ParagraphStyle("body", parent=_styles["BodyText"], textColor=INK, fontSize=9.5, leading=13)
SMALL = ParagraphStyle("small", parent=BODY, textColor=SOFT, fontSize=8.5, leading=11)
RIGHT = ParagraphStyle("right", parent=BODY, alignment=TA_RIGHT)


def rupees(paise: int) -> str:
    """Money in the studio's currency: "Rs. 2,50,000.00" or "$2,500.00"."""
    return format_money(paise, _COUNTRY.get())


def _gst() -> bool:
    return region_of(_COUNTRY.get()).gst


def _tax_word() -> str:
    return "GST" if _gst() else "Tax"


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
    country: str = "IN"
    links: list[tuple[str, str]] = field(default_factory=list)  # label, url (studio social accounts)


def _readable(url: str) -> str:
    """What a reader can type from a printed page: "instagram.com/yourstudio", or the WhatsApp number."""
    if url.startswith("https://wa.me/"):
        digits = url.removeprefix("https://wa.me/")
        if digits.startswith("91") and len(digits) == 12:
            return f"+91 {digits[2:]}"
        return f"+{digits}"
    text = url.split("://", 1)[-1].removeprefix("www.").rstrip("/")
    return text if len(text) <= 48 else text[:47] + "…"


def _link(label: str, url: str) -> str:
    """A clickable link that still reads on paper: "Instagram instagram.com/yourstudio"."""
    href = _esc(url).replace('"', "&quot;")
    return f'{_esc(label)} <a href="{href}" color="#713f49"><u>{_esc(_readable(url))}</u></a>'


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
    for label, url in lh.links:
        left.append(Paragraph(_link(label, url), SMALL))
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
    gst_rate: float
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
    _COUNTRY.set(d.letterhead.country)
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
    if _gst():
        bill_to += f"<br/>Place of supply: {gst.STATES.get(d.place_of_supply, d.place_of_supply)}"
    story += [Paragraph(bill_to, BODY), Spacer(1, 5 * mm)]
    code_header = "SAC" if _gst() else ""
    rows: list[list[object]] = [
        ["#", "Description", code_header, "Qty", "Rate", _tax_word() + " %", "Taxable", "Tax"]
    ]
    for i, line in enumerate(d.lines, 1):
        rows.append(
            [
                str(i),
                Paragraph(_esc(line.description), BODY),
                line.sac_code or "",
                str(line.quantity),
                rupees(line.unit_price_paise),
                f"{format_rate(line.gst_rate)}%",
                rupees(line.taxable_paise),
                rupees(line.tax_paise),
            ]
        )
    story += [_grid(rows, [8, 62, 15, 10, 24, 12, 26, 23], 3), Spacer(1, 4 * mm)]
    totals: list[tuple[str, int]] = [("Taxable value", d.subtotal_paise)]
    if d.cgst_paise or d.sgst_paise:
        totals += [("CGST", d.cgst_paise), ("SGST", d.sgst_paise)]
    if d.igst_paise:
        totals.append(("IGST" if _gst() else "Tax", d.igst_paise))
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
        story.append(Paragraph(f"Prices include {_tax_word() if _gst() else 'tax'}.", SMALL))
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
    _COUNTRY.set(d.letterhead.country)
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
    _COUNTRY.set(d.letterhead.country)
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


@dataclass
class QuoteProgramData:
    name: str
    when: str  # "28 Nov 2026 to 29 Nov 2026, from 10:00" or ""
    venue: str | None
    services: list[str]  # "1 - Candid Photographer"
    note: str | None


@dataclass
class QuoteData:
    letterhead: Letterhead
    title: str
    client_name: str
    client_phone: str | None
    bride_name: str | None
    groom_name: str | None
    version: int
    issued_on: date
    valid_until: date | None
    intro: str | None
    programs: list[QuoteProgramData]
    deliverables: list[str]
    complimentary: list[str]
    package_paise: int
    discount_paise: int
    discount_percent: float
    chosen_add_ons: list[tuple[str, str | None, int, int]]  # name, unit, price per unit, quantity
    optional_add_ons: list[tuple[str, str | None, int, int]]
    gst_rate: float
    tax_mode: str
    gst_paise: int
    total_paise: int
    notes: list[str]
    payment_terms: list[str]
    terms: list[str]


def _bullets(lines: list[str]) -> Paragraph:
    return Paragraph("<br/>".join(f"&bull; {_esc(x)}" for x in lines), BODY)


def _price(unit: str | None, price: int, qty: int) -> str:
    each = rupees(price) + (f" {unit}" if unit else "")
    return f"{qty} x {each}" if qty > 1 else each


def _add_on(name: str, unit: str | None, price: int, qty: int) -> str:
    line = f"{name}: {_price(unit, price, qty)}"
    return f"{line} = {rupees(price * qty)}" if qty > 1 else line


def quotation_pdf(d: QuoteData) -> bytes:
    """A studio package quotation: who it's for, the programs covered with what's included, the
    deliverables, one price for the event, add-ons, notes, payment terms and terms."""
    _COUNTRY.set(d.letterhead.country)
    meta = [("Date", fmt_date(d.issued_on))]
    if d.version > 1:
        meta.append(("Revision", str(d.version)))
    if d.valid_until:
        meta.append(("Valid until", fmt_date(d.valid_until)))
    story = _header(d.letterhead, "QUOTATION", meta)
    heading = ParagraphStyle("qh", parent=BODY, fontSize=11.5, leading=15, spaceBefore=4, spaceAfter=3)
    story.append(
        Paragraph(f"<b>{_esc(d.title)}</b>", ParagraphStyle("qt", parent=BODY, fontSize=13, leading=17))
    )
    who = [
        f"Prepared for <b>{_esc(d.client_name)}</b>" + (f", {_esc(d.client_phone)}" if d.client_phone else "")
    ]
    couple = [x for x in ((d.bride_name, "Bride"), (d.groom_name, "Groom")) if x[0]]
    if couple:
        who.append(" &nbsp; ".join(f"{label}: <b>{_esc(name)}</b>" for name, label in couple))
    story += [Paragraph("<br/>".join(who), BODY), Spacer(1, 4 * mm)]
    if d.intro:
        story += [Paragraph(_esc(d.intro), BODY), Spacer(1, 4 * mm)]

    if d.programs:
        story.append(Paragraph("<b>Programs covered</b>", heading))
        cells = []
        for prog in d.programs:
            lines = [f"<b>{_esc(prog.name)}</b>"]
            details = ", ".join(x for x in (prog.when, prog.venue) if x)
            if details:
                lines.append(f"<font size=8.5 color='#5c524c'>{_esc(details)}</font>")
            lines += [_esc(x) for x in prog.services]
            if prog.note:
                lines.append(f"<i>{_esc(prog.note)}</i>")
            cells.append(Paragraph("<br/>".join(lines), BODY))
        rows = [cells[i : i + 2] + [""] * (2 - len(cells[i : i + 2])) for i in range(0, len(cells), 2)]
        grid = Table(rows, colWidths=[90 * mm, 90 * mm])
        grid.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story += [grid, Spacer(1, 4 * mm)]

    if d.deliverables:
        story += [Paragraph("<b>Deliverables</b>", heading), _bullets(d.deliverables), Spacer(1, 4 * mm)]
    if d.complimentary:
        story += [Paragraph("<b>Complimentary</b>", heading), _bullets(d.complimentary), Spacer(1, 4 * mm)]

    story.append(Paragraph("<b>Quotation</b>", heading))
    money: list[tuple[str, int]] = [("Package price", d.package_paise)]
    if d.discount_paise:
        pct = f"{d.discount_percent:g}%"
        money.append((f"Discount ({pct})", -d.discount_paise))
    for name, unit, price, qty in d.chosen_add_ons:
        detail = _price(unit, price, qty) if qty > 1 or unit else ""
        money.append((f"Add-on: {name}" + (f" ({detail})" if detail else ""), price * qty))
    if d.tax_mode == "exclusive" and d.gst_rate:
        money.append((f"{_tax_word()} {format_rate(d.gst_rate)}%", d.gst_paise))
    money.append(("Total", d.total_paise))
    t = Table([[k, rupees(v)] for k, v in money], colWidths=[125 * mm, 40 * mm], hAlign="LEFT")
    t.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                ("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 12),
                ("LINEABOVE", (0, -1), (-1, -1), 0.8, INK),
                ("TOPPADDING", (0, -1), (-1, -1), 5),
            ]
        )
    )
    story.append(t)
    if d.tax_mode == "inclusive" and d.gst_rate:
        story.append(
            Paragraph(
                f"The price includes {_tax_word()} at {format_rate(d.gst_rate)}% ({rupees(d.gst_paise)}).",
                SMALL,
            )
        )
    elif d.tax_mode == "none" or not d.gst_rate:
        story.append(Paragraph(f"No {_tax_word()} is charged on this quotation.", SMALL))
    if d.optional_add_ons:
        story += [
            Spacer(1, 4 * mm),
            Paragraph(
                "<b>Add-ons</b> <font size=8.5 color='#5c524c'>(not included in the price above)</font>",
                heading,
            ),
            _bullets([_add_on(*a) for a in d.optional_add_ons]),
        ]
    if d.notes:
        story += [Spacer(1, 4 * mm), Paragraph("<b>Notes</b>", heading), _bullets(d.notes)]
    if d.payment_terms:
        story += [Spacer(1, 4 * mm), Paragraph("<b>Payment policy</b>", heading), _bullets(d.payment_terms)]
    if d.terms:
        story += [Spacer(1, 4 * mm), Paragraph("<b>Terms and conditions</b>", heading), _bullets(d.terms)]
    if d.letterhead.bank_details:
        story += [
            Spacer(1, 5 * mm),
            Paragraph(f"<b>Payment details</b><br/>{_esc(d.letterhead.bank_details)}", BODY),
        ]
    footer = "This is a quotation, not a tax invoice."
    if d.valid_until:
        footer += f" Valid until {fmt_date(d.valid_until)}."
    story += [Spacer(1, 10 * mm), Paragraph(footer, SMALL)]
    return _build(story, d.title)
