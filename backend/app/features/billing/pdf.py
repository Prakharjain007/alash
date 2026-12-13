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
from typing import TYPE_CHECKING, Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.region import format_money, format_rate, region_of
from app.features.billing import gst, upi

if TYPE_CHECKING:
    from app.features.billing.schemas import DocumentDesign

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
    design: Any = None  # a schemas.DocumentDesign: drawn by render/invoice.py instead


@dataclass
class InvoicePaymentData:
    """A payment counted towards the invoice (voided ones are left out by the caller)."""

    paid_on: date
    method: str  # a PaymentMethod value
    amount_paise: int
    receipt_number: str | None = None
    reference: str | None = None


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
    booking_title: str | None = None
    event_dates: list[date] = field(default_factory=list)  # the booking's function dates
    payments: list[InvoicePaymentData] = field(default_factory=list)
    view_url: str | None = None  # the invoice's live share link, when it has one
    today: date | None = None  # the studio's today, for "Overdue"
    draft: bool = False  # a preview of unsaved changes, not an issued invoice


# Status tones on the PDF (the app's success / warning / danger pairs, readable in greyscale
# because every chip also says what it means).
_TONES: dict[str, tuple[colors.Color, colors.Color]] = {
    "success": (colors.HexColor("#3d5a2f"), colors.HexColor("#ecf0e4")),
    "warning": (colors.HexColor("#7f5700"), colors.HexColor("#f8efd9")),
    "danger": (colors.HexColor("#a8281e"), colors.HexColor("#f8e7e3")),
}
_CURRENCY_WORDS = {"INR": "Indian rupees (Rs.)", "USD": "US dollars ($)"}
METHOD_WORDS = {
    "cash": "Cash",
    "upi": "UPI",
    "bank_transfer": "Bank transfer",
    "card": "Card",
    "cheque": "Cheque",
    "other": "Other",
}
CARD_FILL = colors.HexColor("#f6f4f1")  # a quiet warm grey for the parties and payment cards


def _tint(c: colors.Color, amount: float) -> colors.Color:
    """The colour mixed into white: amount 0.08 gives a soft band that still prints light."""
    return colors.Color(*(1 - (1 - v) * amount for v in (c.red, c.green, c.blue)))


def _light(c: colors.Color) -> bool:
    """A light colour (a pale brand colour) can't carry white text or be read as text on white."""
    return bool(0.2126 * c.red + 0.7152 * c.green + 0.0722 * c.blue > 0.6)


def date_span(days: list[date]) -> str:
    """The booking's dates as one short line: "28 Nov 2026", "28-30 Nov 2026" (with an en dash)."""
    unique = sorted(set(days))
    if not unique:
        return ""
    first, last = unique[0], unique[-1]
    if first == last:
        return fmt_date(first)
    dash = chr(0x2013)  # en dash
    if (first.year, first.month) == (last.year, last.month):
        return f"{first:%d}{dash}{fmt_date(last)}"
    if first.year == last.year:
        return f"{first:%d %b} {dash} {fmt_date(last)}"
    return f"{fmt_date(first)} {dash} {fmt_date(last)}"


def invoice_status(d: InvoiceData) -> tuple[str, str]:
    """What the invoice's money looks like now, as words and a tone: paid in full, part paid, due,
    overdue or cancelled."""
    if d.cancelled:
        return "Cancelled", "danger"
    if d.paid_paise >= d.total_paise:
        return "Paid in full", "success"
    if d.due_date and d.today and d.due_date < d.today:
        return "Overdue", "danger"
    return ("Part paid", "warning") if d.paid_paise > 0 else ("Due", "warning")


def _chip(label: str, tone: str) -> Table:
    fg, bg = _TONES[tone]
    text = f"\u2022  {label}"
    chip = Table(
        [[text]],
        colWidths=[stringWidth(text, "Helvetica-Bold", 8.5) + 16],
        hAlign="LEFT",
        cornerRadii=[7, 7, 7, 7],
    )
    chip.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, -1), "Helvetica-Bold", 8.5),
                ("TEXTCOLOR", (0, 0), (-1, -1), fg),
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return chip


@dataclass
class _Ink:
    """The invoice's colours, from the studio's accent."""

    accent: colors.Color  # rules, the total bar
    text: colors.Color  # accent-coloured text (falls back to espresso for a pale accent)
    on_accent: colors.Color  # text on the total bar
    band: colors.Color  # the summary band


def _ink(hex_colour: str) -> _Ink:
    try:
        accent = colors.HexColor(hex_colour)
    except Exception:  # a bad colour must not stop the document
        accent = INK
    light = _light(accent)
    return _Ink(
        accent=accent,
        text=INK if light else accent,
        on_accent=INK if light else colors.white,
        band=_tint(accent, 0.07),
    )


def _style(name: str, **kw: object) -> ParagraphStyle:
    return ParagraphStyle(name, parent=BODY, **kw)


_LABEL = _style("inv_label", fontSize=8, leading=10, textColor=SOFT)
_VALUE = _style("inv_value", fontName="Helvetica-Bold", fontSize=9, leading=12)


def _invoice_head(d: InvoiceData, ink: _Ink, width: float, title: str) -> list[object]:
    """Logo (or the studio's initial on an accent tile), name and contact; the document's label above
    a large invoice number on the right."""
    lh = d.letterhead
    logo: object | None = _image(lh.logo, 38 * mm, 18 * mm, "LEFT")
    if logo is None:
        initial = (lh.name.strip()[:1] or "S").upper()
        tile = Table([[initial]], colWidths=[13 * mm], rowHeights=[13 * mm], cornerRadii=[4, 4, 4, 4])
        tile.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), ink.accent),
                    ("TEXTCOLOR", (0, 0), (-1, -1), ink.on_accent),
                    ("FONT", (0, 0), (-1, -1), "Helvetica-Bold", 17),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        logo, logo_w = tile, 13 * mm + 4 * mm
    else:
        logo_w = getattr(logo, "drawWidth", 38 * mm) + 4 * mm
    contact = " · ".join(_esc(x) for x in (lh.phone, lh.email) if x)
    name = [Paragraph(_esc(lh.name), _style("inv_name", fontName="Helvetica-Bold", fontSize=15, leading=18))]
    if contact:
        name.append(Paragraph(contact, SMALL))
    right_style = _style("inv_kind", fontName="Helvetica-Bold", fontSize=8.5, leading=11, alignment=TA_RIGHT)
    right: list[object] = [
        Paragraph(f'<font color="{ink.text.hexval().replace("0x", "#")}">{_esc(title)}</font>', right_style),
        Paragraph(
            _esc(d.number),
            _style("inv_no", fontName="Helvetica-Bold", fontSize=20, leading=24, alignment=TA_RIGHT),
        ),
    ]
    if d.version > 1:
        right.append(
            Paragraph(f"Revision {d.version}", ParagraphStyle("rv", parent=SMALL, alignment=TA_RIGHT))
        )
    if d.draft:
        right.append(
            Paragraph(
                "Draft preview, not issued",
                ParagraphStyle("df", parent=SMALL, alignment=TA_RIGHT, textColor=_TONES["danger"][0]),
            )
        )
    right_w = 72 * mm
    head = Table([[logo, name, right]], colWidths=[logo_w, width - logo_w - right_w, right_w])
    head.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (0, 0), 0),
                ("RIGHTPADDING", (-1, 0), (-1, 0), 0),
                ("LINEBELOW", (0, 0), (-1, 0), 1.2, ink.accent),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ]
        )
    )
    return [head, Spacer(1, 5 * mm)]


def _invoice_band(d: InvoiceData, ink: _Ink, width: float) -> list[object]:
    """The summary band: the invoice total in large figures, the dates and the payment status."""
    lay = d.layout
    amount: list[object] = [
        Paragraph("Invoice total", _LABEL),
        Paragraph(
            rupees(d.total_paise), _style("inv_amt", fontName="Helvetica-Bold", fontSize=18, leading=22)
        ),
    ]
    balance = d.total_paise - d.paid_paise
    if lay.show_received and not d.cancelled and 0 < d.paid_paise < d.total_paise:
        amount.append(Paragraph(f"Balance due <b>{rupees(balance)}</b>", SMALL))
    facts: list[tuple[str, str]] = [("Invoice date", fmt_date(d.issue_date))]
    if d.event_dates:
        facts.append(
            ("Event dates" if len(set(d.event_dates)) > 1 else "Event date", date_span(d.event_dates))
        )
    if d.due_date:
        facts.append(("Due by", fmt_date(d.due_date)))
    cells: list[object] = [amount]
    cells += [[Paragraph(k, _LABEL), Paragraph(_esc(v), _VALUE)] for k, v in facts]
    show_status = lay.show_received or d.cancelled
    if show_status:
        cells.append([Paragraph("Status", _LABEL), Spacer(1, 1.5), _chip(*invoice_status(d))])
    first, status_w = width * 0.34, (90.0 if show_status else 0.0)
    plain = len(facts)
    widths = [first] + [(width - first - status_w) / plain] * plain + ([status_w] if show_status else [])
    band = Table([cells], colWidths=widths, cornerRadii=[8, 8, 8, 8])
    band.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), ink.band),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("LEFTPADDING", (0, 0), (0, 0), 14),
                ("LEFTPADDING", (1, 0), (-1, 0), 6),
                ("RIGHTPADDING", (1, 0), (-1, 0), 4),
            ]
        )
    )
    return [band, Spacer(1, 4 * mm)]


def _card(rows: list[object], width: float, fill: colors.Color = CARD_FILL) -> Table:
    card = Table([[rows]], colWidths=[width], cornerRadii=[6, 6, 6, 6], hAlign="LEFT")
    card.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), fill),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    return card


def _pair(left: Table, right: Table, width: float, gap: float = 5 * mm) -> Table:
    """Two cards side by side, the same height."""
    row = Table([[left, right]], colWidths=[(width - gap) / 2 + gap, (width - gap) / 2])
    row.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (0, 0), gap),
                ("RIGHTPADDING", (1, 0), (1, 0), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return row


def _invoice_parties(d: InvoiceData, width: float) -> list[object]:
    """Billed by (with the studio's GSTIN and state) and Billed to (with the client's GSTIN and the
    place of supply)."""
    lh = d.letterhead
    head = _style("inv_party", fontName="Helvetica-Bold", fontSize=8, leading=11, textColor=SOFT)
    name = _style("inv_pname", fontName="Helvetica-Bold", fontSize=10.5, leading=14)
    by: list[object] = [Paragraph("Billed by", head), Paragraph(_esc(lh.name), name)]
    if lh.address:
        by.append(Paragraph(_esc(lh.address), BODY))
    if lh.gstin:
        state = gst.STATES.get(lh.state_code or "", "")
        by.append(Paragraph(f"GSTIN <b>{_esc(lh.gstin)}</b>" + (f" · {state}" if state else ""), BODY))
    to: list[object] = [Paragraph("Billed to", head), Paragraph(_esc(d.client_name), name)]
    if d.client_company:
        to.append(Paragraph(_esc(d.client_company), BODY))
    if d.booking_title:
        to.append(Paragraph(f"For {_esc(d.booking_title)}", SMALL))
    if d.client_address:
        to.append(Paragraph(_esc(d.client_address), BODY))
    if d.client_phone:
        to.append(Paragraph(_esc(d.client_phone), BODY))
    if d.client_gstin:
        to.append(Paragraph(f"GSTIN <b>{_esc(d.client_gstin)}</b>", BODY))
    if _gst():
        state = gst.STATES.get(d.place_of_supply, d.place_of_supply)
        to.append(Paragraph(f"Place of supply: {_esc(state)} ({_esc(d.place_of_supply)})", BODY))
    half = (width - 5 * mm) / 2
    return [_pair(_card(by, half), _card(to, half), width), Spacer(1, 5 * mm)]


def _invoice_items(d: InvoiceData, ink: _Ink, width: float) -> list[object]:
    """The line items: a bold description over a grey line with the SAC code and tax rate, then the
    quantity and rate, the taxable value and the tax, as the studio's design shows them."""
    lay = d.layout
    label = {
        "description": "Description",
        "quantity": "Qty",
        "rate": "Rate",
        "taxable": "Taxable",
        "tax": "Tax",
    }
    label.update(lay.labels)
    taxed = d.tax_mode != "none"
    if not taxed and label["taxable"] == "Taxable":
        label["taxable"] = "Amount"

    def describe(li: InvoiceLineData) -> object:
        bits = []
        if _gst() and lay.show_sac and li.sac_code:
            bits.append(f"SAC {_esc(li.sac_code)}")
        if taxed and lay.show_tax_columns:
            bits.append(f"{_tax_word()} {format_rate(li.gst_rate)}%")
        text = f"<b>{_esc(li.description)}</b>"
        if bits:
            text += f"<br/><font size=8 color='#5c524c'>{' · '.join(bits)}</font>"
        return Paragraph(text, _style("inv_desc", leading=13))

    columns: list[tuple[str, float, Callable[[InvoiceLineData], object]]] = [
        (label["description"], 0, describe),
    ]
    if lay.show_quantity:
        columns += [
            (label["quantity"], 13, lambda li: str(li.quantity)),
            (label["rate"], 30, lambda li: rupees(li.unit_price_paise)),
        ]
    columns.append((label["taxable"], 32, lambda li: rupees(li.taxable_paise)))
    if lay.show_tax_columns and taxed:
        columns.append((label["tax"], 28, lambda li: rupees(li.tax_paise)))
    widths = [w * mm for _, w, _ in columns]
    widths[0] = width - sum(widths[1:])
    rows: list[list[object]] = [[h for h, _, _ in columns]]
    rows += [[fn(li) for _, _, fn in columns] for li in d.lines]
    table = Table(rows, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5),
                ("TEXTCOLOR", (0, 0), (-1, 0), SOFT),
                ("FONT", (0, 1), (-1, -1), "Helvetica", 9.5),
                ("TEXTCOLOR", (0, 1), (-1, -1), INK),
                ("LINEBELOW", (0, 0), (-1, 0), 1, ink.accent),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 1), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (0, -1), 0),
                ("RIGHTPADDING", (-1, 0), (-1, -1), 0),
            ]
        )
    )
    return [table, Spacer(1, 5 * mm)]


def invoice_money_rows(d: InvoiceData) -> list[tuple[str, int]]:
    """The tax breakdown above the total, exactly as stored: CGST + SGST within the studio's state,
    IGST across states, one plain tax outside India."""
    taxed = bool(d.cgst_paise or d.sgst_paise or d.igst_paise)
    rows: list[tuple[str, int]] = [
        ("Taxable value" if taxed or d.tax_mode != "none" else "Subtotal", d.subtotal_paise)
    ]
    if d.cgst_paise or d.sgst_paise:
        rows += [("CGST", d.cgst_paise), ("SGST", d.sgst_paise)]
    if d.igst_paise:
        rows.append(("IGST" if _gst() else "Tax", d.igst_paise))
    return rows


def _invoice_totals(d: InvoiceData, ink: _Ink, width: float) -> Table:
    lay = d.layout
    rows: list[list[object]] = [[k, rupees(v)] for k, v in invoice_money_rows(d)]
    total_at = len(rows)
    rows.append(["Total", rupees(d.total_paise)])
    style: list[tuple[object, ...]] = [
        ("FONT", (0, 0), (-1, -1), "Helvetica", 9.5),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("BACKGROUND", (0, total_at), (-1, total_at), ink.accent),
        ("TEXTCOLOR", (0, total_at), (-1, total_at), ink.on_accent),
        ("FONT", (0, total_at), (-1, total_at), "Helvetica-Bold", 11.5),
        ("TOPPADDING", (0, total_at), (-1, total_at), 7),
        ("BOTTOMPADDING", (0, total_at), (-1, total_at), 8),
    ]
    if lay.show_received and not d.cancelled:
        paid_at = len(rows)
        rows.append(["Paid so far", rupees(d.paid_paise)])
        rows.append(["Balance due", rupees(max(0, d.total_paise - d.paid_paise))])
        style += [
            ("TEXTCOLOR", (0, paid_at), (-1, paid_at), _TONES["success"][0]),
            ("TOPPADDING", (0, paid_at), (-1, paid_at), 7),
            ("FONT", (0, paid_at + 1), (-1, paid_at + 1), "Helvetica-Bold", 10.5),
            ("LINEBELOW", (0, paid_at + 1), (-1, paid_at + 1), 0.6, LINE),
        ]
    table = Table(rows, colWidths=[width * 0.5, width * 0.5], hAlign="RIGHT")
    table.setStyle(TableStyle(style))
    return table


def _invoice_closing(d: InvoiceData, ink: _Ink, width: float, pay_by: list[str]) -> list[object]:
    """Bottom left: a thank-you, how to pay and the online link. Bottom right: the totals."""
    lh = d.letterhead
    balance = d.total_paise - d.paid_paise
    left: list[object] = [
        Paragraph(
            f'<font color="{ink.text.hexval().replace("0x", "#")}">Thank you for your booking!</font>',
            _style("inv_thanks", fontName="Helvetica-Bold", fontSize=11.5, leading=15),
        )
    ]
    if d.cancelled:
        left.append(Paragraph("This invoice has been cancelled; nothing is due on it.", BODY))
    elif balance <= 0:
        left.append(Paragraph("This invoice is paid in full.", BODY))
    elif pay_by:
        how = " or ".join(pay_by)
        left.append(Paragraph(f"To pay {_esc(lh.name)}, {how} below, quoting <b>{_esc(d.number)}</b>.", BODY))
    else:
        left.append(Paragraph(f"Please quote <b>{_esc(d.number)}</b> when you pay {_esc(lh.name)}.", BODY))
    if d.view_url:
        href = _esc(d.view_url).replace('"', "&quot;")
        left.append(
            Paragraph(
                f'View it online: <a href="{href}" color="{ink.text.hexval().replace("0x", "#")}">'
                f"<u>{_esc(_readable(d.view_url))}</u></a>",
                BODY,
            )
        )
    if d.tax_mode == "inclusive":
        left.append(Paragraph(f"Prices include {_tax_word() if _gst() else 'tax'}.", SMALL))
    right_w = width * 0.45
    right: list[object] = [_invoice_totals(d, ink, right_w)]
    words = _CURRENCY_WORDS.get(region_of(_COUNTRY.get()).currency)
    if words:
        right.append(
            Paragraph(
                f"All amounts in {words}",
                ParagraphStyle("cur", parent=SMALL, alignment=TA_RIGHT, fontSize=7.5),
            )
        )
    row = Table([[left, right]], colWidths=[width - right_w, right_w])
    row.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (0, 0), 0),
                ("RIGHTPADDING", (0, 0), (0, 0), 10 * mm),
                ("LEFTPADDING", (1, 0), (1, 0), 0),
                ("RIGHTPADDING", (1, 0), (1, 0), 0),
            ]
        )
    )
    return [KeepTogether([row]), Spacer(1, 5 * mm)]


def _section_title(text: str) -> Paragraph:
    return Paragraph(
        text, _style("inv_sec", fontName="Helvetica-Bold", fontSize=10.5, leading=14, spaceAfter=3)
    )


def _invoice_payments(d: InvoiceData, ink: _Ink, width: float) -> list[object]:
    """Payments received: date, receipt, method and reference, amount (the payment plan lives on
    the booking's tracking link)."""
    if not d.payments or not d.layout.show_received:
        return []
    rows: list[list[object]] = [["Date", "Receipt", "Method", "Reference", "Amount"]]
    for p in sorted(d.payments, key=lambda p: p.paid_on):
        rows.append(
            [
                fmt_date(p.paid_on),
                p.receipt_number or "",
                METHOD_WORDS.get(p.method, p.method.replace("_", " ").capitalize()),
                Paragraph(_esc(p.reference), _style("inv_ref", fontSize=9, leading=11)),
                rupees(p.amount_paise),
            ]
        )
    widths = [26 * mm, 28 * mm, 28 * mm, 0.0, 32 * mm]
    widths[3] = width - sum(widths)
    table = Table(rows, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5),
                ("TEXTCOLOR", (0, 0), (-1, 0), SOFT),
                ("FONT", (0, 1), (-1, -1), "Helvetica", 9),
                ("TEXTCOLOR", (0, 1), (-1, -1), INK),
                ("TEXTCOLOR", (-1, 1), (-1, -1), _TONES["success"][0]),
                ("LINEBELOW", (0, 0), (-1, 0), 1, ink.accent),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE),
                ("ALIGN", (-1, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 1), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (0, -1), 0),
                ("RIGHTPADDING", (-1, 0), (-1, -1), 0),
            ]
        )
    )
    return [KeepTogether([_section_title("Payments received"), table]), Spacer(1, 6 * mm)]


def _upi_card(d: InvoiceData, balance: int, width: float) -> Table:
    lh = d.letterhead
    assert lh.upi_id
    uri = upi.pay_uri(lh.upi_id, lh.name, balance, f"Invoice {d.number}")
    qr = Image(BytesIO(upi.qr_png(uri)), width=28 * mm, height=28 * mm)
    text = Paragraph(
        f"<b>Scan to pay {rupees(balance)}</b><br/>"
        "Any UPI app: GPay, PhonePe, Paytm or your bank's app."
        f"<br/>Goes straight to {_esc(lh.name)} ({_esc(lh.upi_id)}).",
        _style("inv_upi", fontSize=9, leading=12),
    )
    inner = Table([[qr, text]], colWidths=[31 * mm, width - 31 * mm - 24])
    inner.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return _card(
        [
            Paragraph("Pay by UPI", _style("inv_ch", fontName="Helvetica-Bold", fontSize=9.5, leading=13)),
            inner,
        ],
        width,
    )


def _bank_card(d: InvoiceData, width: float) -> Table:
    return _card(
        [
            Paragraph(
                "Pay by bank transfer", _style("inv_bh", fontName="Helvetica-Bold", fontSize=9.5, leading=13)
            ),
            Paragraph(_esc(d.letterhead.bank_details), _style("inv_bank", fontSize=9, leading=12.5)),
        ],
        width,
    )


def invoice_pdf(d: InvoiceData) -> bytes:
    """A clean, print-safe invoice: header with the logo and a large number, a summary band (total,
    dates, status), Billed by / Billed to, the items, the GST breakdown with a strong total, paid so
    far and balance due, the payments received, how to pay (UPI QR, bank) and the studio's notes.
    Colour follows the studio's accent; every status is also written out, so greyscale prints read."""
    if d.layout.design is not None:
        from app.features.billing.render import invoice as templated

        return templated.invoice_pdf(d, d.layout.design)
    _COUNTRY.set(d.letterhead.country)
    story, _ = invoice_story(d)
    lay = d.layout
    page = LETTER if lay.page_size == "letter" else A4
    return _build(story, f"Invoice {d.number}", pagesize=page, margin=_MARGINS.get(lay.margins, 15) * mm)


def invoice_story(d: InvoiceData) -> tuple[list[object], float]:
    """The invoice's flowables and the usable width (tests read the text from these)."""
    _COUNTRY.set(d.letterhead.country)
    lay = d.layout
    ink = _ink(lay.accent)
    page = LETTER if lay.page_size == "letter" else A4
    width = page[0] - 2 * _MARGINS.get(lay.margins, 15) * mm
    lh = d.letterhead
    tax_invoice = bool(lh.gstin and d.tax_mode != "none")
    title = "TAX INVOICE" if tax_invoice else (lay.title_text or "INVOICE").upper()
    if d.cancelled:
        title = "CANCELLED INVOICE"
    balance = d.total_paise - d.paid_paise
    visible = [s for s in lay.order if s not in lay.hidden]
    show_upi = "upi" in visible and bool(lh.upi_id) and lh.country == "IN" and balance > 0 and not d.cancelled
    show_bank = "bank" in visible and bool(lh.bank_details)
    pay_by = (["scan the UPI QR"] if show_upi else []) + (["use the bank details"] if show_bank else [])

    story: list[object] = _invoice_head(d, ink, width, title)
    story += _invoice_band(d, ink, width)
    story += _invoice_parties(d, width)
    story += _invoice_items(d, ink, width)
    story += _invoice_closing(d, ink, width, pay_by)
    story += _invoice_payments(d, ink, width)

    half = (width - 5 * mm) / 2
    i = 0
    while i < len(visible):
        section = visible[i]
        nxt = visible[i + 1] if i + 1 < len(visible) else None
        if {section, nxt} == {"bank", "upi"} and show_bank and show_upi:
            cards = {"bank": _bank_card(d, half), "upi": _upi_card(d, balance, half)}
            story += [KeepTogether([_pair(cards[section], cards[nxt or "upi"], width)]), Spacer(1, 5 * mm)]
            i += 2
            continue
        if section == "notes" and d.notes:
            story += [
                KeepTogether([_section_title("Notes"), Paragraph(_esc(d.notes), BODY)]),
                Spacer(1, 5 * mm),
            ]
        elif section == "bank" and show_bank:
            story += [_bank_card(d, half), Spacer(1, 5 * mm)]
        elif section == "upi" and show_upi:
            story += [_upi_card(d, balance, half * 1.3), Spacer(1, 5 * mm)]
        elif section == "signature":
            story += _signature(lh)
        i += 1

    footer: list[str] = [_esc(lay.footer_text or "This is a computer-generated invoice.")]
    if lh.links:
        footer.append(" · ".join(_link(label, url) for label, url in lh.links))
    story += [Spacer(1, 8 * mm), _rule(width), Paragraph("<br/>".join(footer), SMALL)]
    return story, width


def _rule(width: float) -> Table:
    line = Table([[""]], colWidths=[width], rowHeights=[4])
    line.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, -1), 0.4, LINE)]))
    return line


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
    payer_name: str | None = None


def receipt_pdf(d: ReceiptData) -> bytes:
    _COUNTRY.set(d.letterhead.country)
    story = _header(
        d.letterhead,
        "VOID RECEIPT" if d.voided else "PAYMENT RECEIPT",
        [("Receipt no.", d.number), ("Date", fmt_date(d.paid_on))],
    )
    rows = [
        ["Received from", d.client_name],
        *([["Paid by", d.payer_name]] if d.payer_name and d.payer_name != d.client_name else []),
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
class CreditNoteData:
    letterhead: Letterhead
    number: str
    issue_date: date
    invoice_number: str
    invoice_date: date
    client_name: str
    client_gstin: str | None
    client_address: str | None
    place_of_supply: str | None
    reason: str
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int
    refund_paise: int
    refund_method: str | None
    refund_on: date | None


def credit_note_pdf(d: CreditNoteData) -> bytes:
    """A GST credit note: which invoice it lowers, why, and the tax it reverses."""
    _COUNTRY.set(d.letterhead.country)
    story = _header(
        d.letterhead,
        "CREDIT NOTE",
        [("Credit note no.", d.number), ("Date", fmt_date(d.issue_date))],
    )
    rows: list[list[str]] = [
        ["Issued to", d.client_name],
        *([["Client GSTIN", d.client_gstin]] if d.client_gstin else []),
        *([["Address", d.client_address]] if d.client_address else []),
        *([["Place of supply", d.place_of_supply]] if d.place_of_supply else []),
        ["Against invoice", f"{d.invoice_number}, dated {fmt_date(d.invoice_date)}"],
        ["Reason", d.reason],
        ["Taxable value", rupees(d.taxable_paise)],
    ]
    if _gst():
        if d.igst_paise:
            rows.append(["IGST", rupees(d.igst_paise)])
        else:
            rows += [["CGST", rupees(d.cgst_paise)], ["SGST", rupees(d.sgst_paise)]]
    elif d.igst_paise or d.cgst_paise:
        rows.append([_tax_word(), rupees(d.igst_paise + d.cgst_paise + d.sgst_paise)])
    rows.append(["Total credit", rupees(d.total_paise)])
    if d.refund_paise:
        how = (d.refund_method or "").replace("_", " ")
        rows.append(["Refunded", f"{rupees(d.refund_paise)}, {how} on {fmt_date(d.refund_on)}"])
    t = Table(
        [[r[0], Paragraph(_esc(r[1]), BODY)] for r in rows],
        colWidths=[45 * mm, 120 * mm],
    )
    t.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 10),
                ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story += [t, *_signature(d.letterhead)]
    story += [
        Spacer(1, 10 * mm),
        Paragraph("This credit note lowers the invoice above by the total credit shown.", SMALL),
    ]
    return _build(story, f"Credit note {d.number}")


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
    design: DocumentDesign | None = None  # the template look; None draws the older accent/font look
    cover_image: bytes | None = None  # the cover photo for the cover and crest layouts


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
    event_dates: list[date] = field(default_factory=list)  # the functions' dates, for covers


_MARGINS = {"narrow": 10, "normal": 15, "wide": 22}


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


def _price(unit: str | None, price: int, qty: int) -> str:
    each = rupees(price) + (f" {unit}" if unit else "")
    return f"{qty} x {each}" if qty > 1 else each


def _add_on(name: str, unit: str | None, price: int, qty: int) -> str:
    line = f"{name}: {_price(unit, price, qty)}"
    return f"{line} = {rupees(price * qty)}" if qty > 1 else line


def quotation_pdf(d: QuoteData) -> bytes:
    """A studio package quotation in the studio's chosen design (render/quotation.py, ADR 0016)."""
    from app.features.billing.render.quotation import quotation_pdf as render_quotation

    return render_quotation(d)
