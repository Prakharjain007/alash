"""Server-rendered PDFs: tax invoice, payment receipt, booking (order) summary and quotation.

Built with ReportLab's standard fonts, which lack the ₹ glyph, so Indian amounts print as "Rs.",
the usual form on Indian invoices. US pilot studios get dollars and a plain "Tax" instead of GST.
Each *_pdf function sets the studio's country (from its letterhead) for the money formatting below.
"""

from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import date
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.region import format_money, format_rate, region_of
from app.features.billing import gst, upi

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
    upi_id: str | None = None
    links: list[tuple[str, str]] = field(default_factory=list)  # label, url (studio social accounts)
    signature: bytes | None = None  # PNG/JPEG printed above "Authorised signatory" (not an e-sign)
    logo: bytes | None = None  # the studio logo; printed on quotations (their design can hide it)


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


def _header(
    lh: Letterhead, title: str, meta: list[tuple[str, str]], accent: colors.Color | None = None
) -> list[object]:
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
    tone = accent or INK
    right = [
        Paragraph(
            f"<b>{title}</b>", ParagraphStyle("t", parent=RIGHT, fontSize=14, leading=18, textColor=tone)
        )
    ]
    right += [Paragraph(f"{_esc(k)}: <b>{_esc(v)}</b>", RIGHT) for k, v in meta]
    table = Table([[left, right]], colWidths=[105 * mm, 75 * mm])
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 1, tone),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ]
        )
    )
    return [table, Spacer(1, 6 * mm)]


SIGNATURE_BOX = (50 * mm, 20 * mm)  # the image is scaled to fit, keeping its shape


def _signature(lh: Letterhead) -> list[object]:
    """The signature image above an "Authorised signatory" line, at the right; nothing when the
    letterhead has no signature (or the image can't be read)."""
    if not lh.signature:
        return []
    try:
        w, h = ImageReader(BytesIO(lh.signature)).getSize()
    except Exception:  # a broken image must not stop the document
        return []
    if not w or not h:
        return []
    scale = min(SIGNATURE_BOX[0] / w, SIGNATURE_BOX[1] / h)
    image = Image(BytesIO(lh.signature), width=w * scale, height=h * scale, hAlign="RIGHT")
    sign = ParagraphStyle("sign", parent=RIGHT, fontSize=9, leading=12)
    block = Table(
        [
            [image],
            [Paragraph(f"For {_esc(lh.name)}<br/>Authorised signatory", sign)],
        ],
        colWidths=[60 * mm],
        hAlign="RIGHT",
    )
    block.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("LINEABOVE", (0, 1), (0, 1), 0.6, INK),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return [Spacer(1, 8 * mm), block]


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


def _build(
    story: list[object], title: str, pagesize: tuple[float, float] = A4, margin: float = 15 * mm
) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=pagesize,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin,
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
class InvoiceLayoutData:
    accent: str = "#292421"
    page_size: str = "a4"
    margins: str = "normal"
    title_text: str | None = None
    labels: dict[str, str] = field(default_factory=dict)
    show_sac: bool = True
    show_quantity: bool = True
    show_tax_columns: bool = True
    show_received: bool = True
    order: list[str] = field(default_factory=lambda: ["notes", "bank", "upi", "signature"])
    hidden: list[str] = field(default_factory=list)
    footer_text: str | None = None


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
    layout: InvoiceLayoutData = field(default_factory=InvoiceLayoutData)
    client_company: str | None = None
    client_gstin: str | None = None


def invoice_pdf(d: InvoiceData) -> bytes:
    _COUNTRY.set(d.letterhead.country)
    lay = d.layout
    accent = colors.HexColor(lay.accent)
    label = {
        "description": "Description",
        "quantity": "Qty",
        "rate": "Rate",
        "taxable": "Taxable",
        "tax": "Tax",
    }
    label.update(lay.labels)
    tax_invoice = bool(d.letterhead.gstin and d.tax_mode != "none")
    title = "TAX INVOICE" if tax_invoice else (lay.title_text or "INVOICE").upper()
    meta = [("Invoice no.", d.number), ("Date", fmt_date(d.issue_date))]
    if d.due_date:
        meta.append(("Due", fmt_date(d.due_date)))
    if d.version > 1:
        meta.append(("Revision", str(d.version)))
    story = _header(d.letterhead, "CANCELLED INVOICE" if d.cancelled else title, meta, accent)
    bill_to = f"<b>Bill to</b><br/>{_esc(d.client_name)}"
    if d.client_company:
        bill_to += f"<br/>{_esc(d.client_company)}"
    if d.client_address:
        bill_to += f"<br/>{_esc(d.client_address)}"
    if d.client_phone:
        bill_to += f"<br/>{_esc(d.client_phone)}"
    if d.client_gstin:
        bill_to += f"<br/>GSTIN: {_esc(d.client_gstin)}"
    if _gst():
        bill_to += f"<br/>Place of supply: {gst.STATES.get(d.place_of_supply, d.place_of_supply)}"
    story += [Paragraph(bill_to, BODY), Spacer(1, 5 * mm)]
    # Columns: (heading, width mm, value per line); optional ones follow the design.
    columns: list[tuple[str, float, Callable[[InvoiceLineData], object]]] = [
        ("#", 8, lambda _: ""),
        (label["description"], 62, lambda li: Paragraph(_esc(li.description), BODY)),
    ]
    if _gst() and lay.show_sac:
        columns.append(("SAC", 15, lambda li: li.sac_code or ""))
    if lay.show_quantity:
        columns += [
            (label["quantity"], 10, lambda li: str(li.quantity)),
            (label["rate"], 24, lambda li: rupees(li.unit_price_paise)),
        ]
    if lay.show_tax_columns:
        columns.append((_tax_word() + " %", 12, lambda li: f"{format_rate(li.gst_rate)}%"))
    columns.append((label["taxable"], 26, lambda li: rupees(li.taxable_paise)))
    if lay.show_tax_columns:
        columns.append((label["tax"], 23, lambda li: rupees(li.tax_paise)))
    fixed = sum(w for i, (_, w, _) in enumerate(columns) if i != 1)
    widths = [w for _, w, _ in columns]
    widths[1] = max(62.0, 180 - fixed)
    rows: list[list[object]] = [[h for h, _, _ in columns]]
    for i, line in enumerate(d.lines, 1):
        cells = [fn(line) for _, _, fn in columns]
        cells[0] = str(i)
        rows.append(cells)
    numeric_from = next((i for i, (h, _, _) in enumerate(columns) if i > 1 and h != "SAC"), len(columns) - 1)
    grid = _grid(rows, widths, numeric_from)
    grid.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.8, accent)]))
    story += [grid, Spacer(1, 4 * mm)]
    totals: list[tuple[str, int]] = [("Taxable value", d.subtotal_paise)]
    if d.cgst_paise or d.sgst_paise:
        totals += [("CGST", d.cgst_paise), ("SGST", d.sgst_paise)]
    if d.igst_paise:
        totals.append(("IGST" if _gst() else "Tax", d.igst_paise))
    totals.append(("Total", d.total_paise))
    total_row = len(totals) - 1
    if lay.show_received:
        totals += [("Received", d.paid_paise), ("Balance due", d.total_paise - d.paid_paise)]
    t = Table([[k, rupees(v)] for k, v in totals], colWidths=[40 * mm, 35 * mm], hAlign="RIGHT")
    t.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                ("FONT", (0, total_row), (-1, total_row), "Helvetica-Bold", 10),
                ("TEXTCOLOR", (0, total_row), (-1, total_row), accent),
                ("LINEABOVE", (0, total_row), (-1, total_row), 0.8, accent),
            ]
        )
    )
    story.append(t)
    if d.tax_mode == "inclusive":
        story.append(Paragraph(f"Prices include {_tax_word() if _gst() else 'tax'}.", SMALL))
    balance = d.total_paise - d.paid_paise
    for section in lay.order:
        if section in lay.hidden:
            continue
        if section == "notes" and d.notes:
            story += [Spacer(1, 5 * mm), Paragraph(f"<b>Notes</b><br/>{_esc(d.notes)}", BODY)]
        elif section == "bank" and d.letterhead.bank_details:
            story += [
                Spacer(1, 5 * mm),
                Paragraph(f"<b>Payment details</b><br/>{_esc(d.letterhead.bank_details)}", BODY),
            ]
        elif (
            section == "upi"
            and d.letterhead.upi_id
            and d.letterhead.country == "IN"
            and balance > 0
            and not d.cancelled
        ):
            uri = upi.pay_uri(d.letterhead.upi_id, d.letterhead.name, balance, f"Invoice {d.number}")
            qr = Image(BytesIO(upi.qr_png(uri)), width=32 * mm, height=32 * mm)
            text = Paragraph(
                f"<b>Scan to pay {rupees(balance)}</b><br/>"
                "Any UPI app: GPay, PhonePe, Paytm or your bank's app."
                f"<br/>Goes straight to {_esc(d.letterhead.name)} ({_esc(d.letterhead.upi_id)}).",
                BODY,
            )
            box = Table([[qr, text]], colWidths=[36 * mm, 100 * mm], hAlign="LEFT")
            box.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
            story += [Spacer(1, 5 * mm), box]
        elif section == "signature":
            story += _signature(d.letterhead)
    footer = lay.footer_text or "This is a computer-generated invoice."
    story += [Spacer(1, 10 * mm), Paragraph(_esc(footer), SMALL)]
    page = LETTER if lay.page_size == "letter" else A4
    return _build(story, f"Invoice {d.number}", pagesize=page, margin=_MARGINS.get(lay.margins, 15) * mm)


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
    story += [t, *_signature(d.letterhead)]
    story += [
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
    story += _signature(d.letterhead)
    return _build(story, d.title)


@dataclass
class QuoteProgramData:
    name: str
    when: str  # "28 Nov 2026 to 29 Nov 2026, from 10:00" or ""
    venue: str | None
    services: list[str]  # "1 - Candid Photographer"
    note: str | None
    price: str | None = None  # per-function pricing: the amount, or "Included"


QUOTE_HEADINGS: dict[str, str] = {
    "programs": "Programs covered",
    "deliverables": "Deliverables",
    "complimentary": "Complimentary",
    "price": "Quotation",
    "add_ons": "Add-ons",
    "notes": "Notes",
    "payment_terms": "Payment policy",
    "terms": "Terms and conditions",
}


@dataclass
class QuoteBlockData:
    """One of the studio's own blocks; `image` holds the image bytes for an image block."""

    id: str
    kind: str  # heading | text | divider | spacer | image
    text: str | None = None
    image: bytes | None = None
    align: str = "left"
    size: str = "normal"


@dataclass
class QuoteLayoutData:
    """The studio's print and design choices (schemas.QuoteLayout)."""

    order: list[str] = field(default_factory=lambda: list(QUOTE_HEADINGS))
    hidden: list[str] = field(default_factory=list)
    headings: dict[str, str] = field(default_factory=dict)
    blocks: list[QuoteBlockData] = field(default_factory=list)
    program_columns: int = 2
    show_program_details: bool = True
    show_line_prices: bool = True
    show_discount: bool = True
    style: str = "classic"
    closing_note: str | None = None
    accent: str = "#292421"  # resolved hex colour
    font: str = "sans"
    page_size: str = "a4"
    margins: str = "normal"
    logo: str = "left"
    title_text: str | None = None
    show_contact: bool = True
    show_links: bool = True
    show_bank: bool = True
    show_signature: bool = True
    show_footer: bool = True


@dataclass
class QuoteData:
    letterhead: Letterhead
    title: str
    number: str | None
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
    layout: QuoteLayoutData = field(default_factory=QuoteLayoutData)
    pricing: str = "package"


_FONTS = {
    "sans": ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique"),
    "serif": ("Times-Roman", "Times-Bold", "Times-Italic"),
}
_MARGINS = {"narrow": 10, "normal": 15, "wide": 22}
_ALIGN = {"left": 0, "center": 1, "right": 2}


@dataclass
class _Look:
    """Paragraph styles and colours for one quotation's design."""

    body: ParagraphStyle
    small: ParagraphStyle
    heading: ParagraphStyle
    accent: colors.Color
    bold: str
    regular: str
    gap: float
    width: float  # usable page width in points


def _look(lay: QuoteLayoutData) -> _Look:
    regular, bold, _ = _FONTS.get(lay.font, _FONTS["sans"])
    compact = lay.style == "compact"
    try:
        accent = colors.HexColor(lay.accent)
    except Exception:  # a bad colour must not stop the document
        accent = INK
    body = ParagraphStyle("qbody", parent=BODY, fontName=regular, fontSize=9 if compact else 9.5)
    small = ParagraphStyle("qsmall", parent=SMALL, fontName=regular)
    heading = ParagraphStyle(
        "qhead",
        parent=body,
        fontName=bold,
        textColor=accent,
        fontSize=10.5 if compact else 11.5,
        leading=13 if compact else 15,
        spaceBefore=2 if compact else 4,
        spaceAfter=2 if compact else 3,
    )
    page = LETTER if lay.page_size == "letter" else A4
    margin = _MARGINS.get(lay.margins, 15) * mm
    return _Look(
        body, small, heading, accent, bold, regular, (2.5 if compact else 4) * mm, page[0] - 2 * margin
    )


def _bullets(lines: list[str], style: ParagraphStyle = BODY) -> Paragraph:
    return Paragraph("<br/>".join(f"&bull; {_esc(x)}" for x in lines), style)


def _price(unit: str | None, price: int, qty: int) -> str:
    each = rupees(price) + (f" {unit}" if unit else "")
    return f"{qty} x {each}" if qty > 1 else each


def _add_on(name: str, unit: str | None, price: int, qty: int) -> str:
    line = f"{name}: {_price(unit, price, qty)}"
    return f"{line} = {rupees(price * qty)}" if qty > 1 else line


def _image(data: bytes | None, max_w: float, max_h: float, align: str) -> Image | None:
    """An image scaled to fit the box, keeping its shape; None when it can't be read."""
    if not data:
        return None
    try:
        w, h = ImageReader(BytesIO(data)).getSize()
    except Exception:  # an unreadable image is left out, never breaks the document
        return None
    if not w or not h:
        return None
    scale = min(max_w / w, max_h / h, 1.0 if w > max_w / 4 else max_w / w)
    return Image(BytesIO(data), width=w * scale, height=h * scale, hAlign=align.upper())


def _quote_header(d: QuoteData, look: _Look, meta: list[tuple[str, str]]) -> list[object]:
    lay, lh = d.layout, d.letterhead
    name_style = ParagraphStyle("qn", parent=H1, fontName=look.bold, textColor=look.accent)
    lines: list[object] = []
    if lay.show_contact:
        contact = " | ".join(x for x in (lh.phone, lh.email) if x)
        if lh.address:
            lines.append(Paragraph(_esc(lh.address), look.small))
        if contact:
            lines.append(Paragraph(_esc(contact), look.small))
        if lh.gstin:
            lines.append(
                Paragraph(f"GSTIN {lh.gstin} ({gst.STATES.get(lh.state_code or '', '')})", look.small)
            )
    if lay.show_links:
        lines += [Paragraph(_link(label, url), look.small) for label, url in lh.links]
    title = (lay.title_text or "QUOTATION").upper()
    meta_lines = [
        Paragraph(f"{_esc(k)}: <b>{_esc(v)}</b>", ParagraphStyle("qm", parent=look.body, alignment=2))
        for k, v in meta
    ]
    title_p = Paragraph(
        f"<b>{_esc(title)}</b>",
        ParagraphStyle(
            "qt", parent=look.body, fontName=look.bold, fontSize=14, leading=18, textColor=look.accent
        ),
    )
    logo = (
        _image(lh.logo, 40 * mm, 20 * mm, "CENTER" if lay.logo == "center" else "LEFT")
        if lay.logo != "none"
        else None
    )
    rule = ("LINEBELOW", (0, -1), (-1, -1), 1, look.accent)
    if lay.logo == "center":
        centred = ParagraphStyle("qc", parent=look.small, alignment=1)
        stack: list[object] = [logo] if logo else []
        stack.append(Paragraph(_esc(lh.name), ParagraphStyle("qnc", parent=name_style, alignment=1)))
        stack += [Paragraph(p.text, centred) for p in lines if isinstance(p, Paragraph)]
        top = Table([[stack]], colWidths=[look.width])
        top.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER")]))
        row = Table(
            [
                [
                    Paragraph(
                        f"<b>{_esc(title)}</b>", ParagraphStyle("qtl", parent=title_p.style, alignment=0)
                    ),
                    meta_lines,
                ]
            ],
            colWidths=[look.width * 0.5, look.width * 0.5],
        )
        row.setStyle(
            TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), rule, ("BOTTOMPADDING", (0, 0), (-1, -1), 8)])
        )
        return [top, Spacer(1, 2 * mm), row, Spacer(1, 6 * mm)]
    left: list[object] = [logo] if logo else []
    left += [Paragraph(_esc(lh.name), name_style), *lines]
    right = [
        Paragraph(f"<b>{_esc(title)}</b>", ParagraphStyle("qtr", parent=title_p.style, alignment=2)),
        *meta_lines,
    ]
    table = Table([[left, right]], colWidths=[look.width * 0.58, look.width * 0.42])
    table.setStyle(
        TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), rule, ("BOTTOMPADDING", (0, 0), (-1, 0), 8)])
    )
    return [table, Spacer(1, 6 * mm)]


def _quote_programs(d: QuoteData, look: _Look) -> list[object]:
    lay = d.layout
    cells = []
    for prog in d.programs:
        lines = [f"<b>{_esc(prog.name)}</b>"]
        details = ", ".join(x for x in (prog.when, prog.venue) if x)
        if details and lay.show_program_details:
            lines.append(f"<font size=8.5 color='#5c524c'>{_esc(details)}</font>")
        lines += [_esc(x) for x in prog.services]
        if prog.note:
            lines.append(f"<i>{_esc(prog.note)}</i>")
        if prog.price and lay.show_line_prices:
            lines.append(f"<b>{_esc(prog.price)}</b>")
        cells.append(Paragraph("<br/>".join(lines), look.body))
    cols = 2 if lay.program_columns == 2 else 1
    rows = [
        cells[i : i + cols] + [""] * (cols - len(cells[i : i + cols])) for i in range(0, len(cells), cols)
    ]
    grid = Table(rows, colWidths=[look.width / cols] * cols)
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
    return [grid]


def _quote_price(d: QuoteData, look: _Look | None = None) -> list[object]:
    look = look or _look(d.layout)
    lay = d.layout
    chosen = d.chosen_add_ons
    package = d.package_paise
    if not lay.show_line_prices:
        # Chosen add-ons fold into the package figure; their names are listed under it.
        package += sum(price * qty for _, _, price, qty in chosen)
    money: list[tuple[str, int]] = []
    label = "Functions total" if d.pricing == "per_function" else "Package price"
    if lay.show_discount:
        money.append((label, package))
        if d.discount_paise:
            money.append((f"Discount ({d.discount_percent:g}%)", -d.discount_paise))
    else:
        money.append((label, package - d.discount_paise))
    if lay.show_line_prices:
        for name, unit, price, qty in chosen:
            detail = _price(unit, price, qty) if qty > 1 or unit else ""
            money.append((f"Add-on: {name}" + (f" ({detail})" if detail else ""), price * qty))
    if d.tax_mode == "exclusive" and d.gst_rate:
        money.append((f"{_tax_word()} {format_rate(d.gst_rate)}%", d.gst_paise))
    money.append(("Total", d.total_paise))
    amount_w = 40 * mm
    t = Table(
        [[k, rupees(v)] for k, v in money],
        colWidths=[min(125 * mm, look.width - amount_w), amount_w],
        hAlign="LEFT",
    )
    t.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONT", (0, 0), (-1, -2), look.regular, 9.5),
                ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                ("FONT", (0, -1), (-1, -1), look.bold, 12),
                ("TEXTCOLOR", (0, -1), (-1, -1), look.accent),
                ("LINEABOVE", (0, -1), (-1, -1), 0.8, look.accent),
                ("TOPPADDING", (0, -1), (-1, -1), 5),
            ]
        )
    )
    out: list[object] = [t]
    if chosen and not lay.show_line_prices:
        out.append(Paragraph("Includes: " + _esc(", ".join(name for name, *_ in chosen)) + ".", look.small))
    if d.tax_mode == "inclusive" and d.gst_rate:
        out.append(
            Paragraph(
                f"The price includes {_tax_word()} at {format_rate(d.gst_rate)}% ({rupees(d.gst_paise)}).",
                look.small,
            )
        )
    elif d.tax_mode == "none" or not d.gst_rate:
        out.append(Paragraph(f"No {_tax_word()} is charged on this quotation.", look.small))
    return out


def _quote_sections(d: QuoteData, look: _Look | None = None) -> dict[str, tuple[list[object], str]]:
    """Each section's body and a heading suffix, for those with something to show."""
    look = look or _look(d.layout)
    lay = d.layout
    optional = (
        [_add_on(*a) for a in d.optional_add_ons]
        if lay.show_line_prices
        else [name for name, *_ in d.optional_add_ons]
    )
    found: dict[str, tuple[list[object], str]] = {}
    if d.programs:
        found["programs"] = (_quote_programs(d, look), "")
    if d.deliverables:
        found["deliverables"] = ([_bullets(d.deliverables, look.body)], "")
    if d.complimentary:
        found["complimentary"] = ([_bullets(d.complimentary, look.body)], "")
    found["price"] = (_quote_price(d, look), "")
    if optional:
        found["add_ons"] = (
            [_bullets(optional, look.body)],
            " <font size=8.5 color='#5c524c'>(not included in the price above"
            + ("" if lay.show_line_prices else "; prices on request")
            + ")</font>",
        )
    if d.notes:
        found["notes"] = ([_bullets(d.notes, look.body)], "")
    if d.payment_terms:
        found["payment_terms"] = ([_bullets(d.payment_terms, look.body)], "")
    if d.terms:
        found["terms"] = ([_bullets(d.terms, look.body)], "")
    return found


def _quote_block(block: QuoteBlockData, look: _Look) -> list[object]:
    """One of the studio's own blocks, or nothing when it's empty."""
    align = _ALIGN.get(block.align, 0)
    if block.kind == "divider":
        line = Table([[""]], colWidths=[look.width])
        line.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.8, look.accent)]))
        return [line, Spacer(1, 2 * mm)]
    if block.kind == "spacer":
        return [Spacer(1, {"small": 4, "normal": 8, "large": 16}.get(block.size, 8) * mm)]
    if block.kind == "image":
        height = {"small": 25, "normal": 45, "large": 80}.get(block.size, 45) * mm
        img = _image(block.image, look.width, height, block.align.upper())
        return [img, Spacer(1, 2 * mm)] if img else []
    if not block.text:
        return []
    if block.kind == "heading":
        size: float = {"small": 11, "normal": 14, "large": 18}.get(block.size, 14)
        style = ParagraphStyle(
            f"qbh{block.id}", parent=look.heading, fontSize=size, leading=size * 1.3, alignment=align
        )
        return [Paragraph(f"<b>{_esc(block.text)}</b>", style)]
    text_size: float = {"small": 8.5, "normal": 9.5, "large": 11}.get(block.size, 9.5)
    style = ParagraphStyle(
        f"qbt{block.id}", parent=look.body, fontSize=text_size, leading=text_size * 1.4, alignment=align
    )
    return [Paragraph(_esc(block.text), style)]


def quotation_pdf(d: QuoteData) -> bytes:
    """A studio package quotation: who it's for, the programs covered with what's included, the
    deliverables, one price for the event, add-ons, notes, payment terms and terms, plus the studio's
    own blocks. The studio picks the design, order, headings and what shows (QuoteLayoutData). The
    price section always prints."""
    _COUNTRY.set(d.letterhead.country)
    lay = d.layout
    look = _look(lay)
    gap = Spacer(1, look.gap)
    meta = [("Quotation no.", d.number)] if d.number else []
    meta.append(("Date", fmt_date(d.issued_on)))
    if d.version > 1:
        meta.append(("Revision", str(d.version)))
    if d.valid_until:
        meta.append(("Valid until", fmt_date(d.valid_until)))
    story = _quote_header(d, look, meta)
    story.append(
        Paragraph(
            f"<b>{_esc(d.title)}</b>",
            ParagraphStyle("qtitle", parent=look.body, fontName=look.bold, fontSize=13, leading=17),
        )
    )
    who = [
        f"Prepared for <b>{_esc(d.client_name)}</b>" + (f", {_esc(d.client_phone)}" if d.client_phone else "")
    ]
    couple = [x for x in ((d.bride_name, "Bride"), (d.groom_name, "Groom")) if x[0]]
    if couple:
        who.append(" &nbsp; ".join(f"{label}: <b>{_esc(name)}</b>" for name, label in couple))
    story += [Paragraph("<br/>".join(who), look.body), gap]
    if d.intro:
        story += [Paragraph(_esc(d.intro), look.body), gap]

    sections = _quote_sections(d, look)
    blocks = {f"block:{b.id}": b for b in lay.blocks}
    for key in dict.fromkeys([*lay.order, *QUOTE_HEADINGS, *blocks]):
        if key in blocks:
            story += _quote_block(blocks[key], look)
            continue
        if key not in sections or (key in lay.hidden and key != "price"):
            continue
        body, suffix = sections[key]
        title = lay.headings.get(key) or QUOTE_HEADINGS[key]
        story += [Paragraph(f"{_esc(title)}{suffix}", look.heading), *body, gap]

    if d.letterhead.bank_details and lay.show_bank:
        story.append(Paragraph(f"<b>Payment details</b><br/>{_esc(d.letterhead.bank_details)}", look.body))
    if lay.closing_note:
        story += [gap, Paragraph(_esc(lay.closing_note), look.body)]
    if lay.show_signature:
        story += _signature(d.letterhead)
    if lay.show_footer:
        footer = "This is a quotation, not a tax invoice."
        if d.valid_until:
            footer += f" Valid until {fmt_date(d.valid_until)}."
        story += [Spacer(1, (6 if lay.style == "compact" else 10) * mm), Paragraph(footer, look.small)]
    page = LETTER if lay.page_size == "letter" else A4
    return _build(story, d.title, pagesize=page, margin=_MARGINS.get(lay.margins, 15) * mm)
