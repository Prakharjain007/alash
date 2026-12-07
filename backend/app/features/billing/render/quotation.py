"""The quotation document: QuoteData + a design → HTML → PDF."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.core.region import format_rate
from app.features.billing import gst, pdf, schemas
from app.features.billing.render import FONTS_DIR, font_url, html_to_pdf, image_uri, render
from app.features.billing.render import design as designs

_MARGINS = {"narrow": 10, "normal": 15, "wide": 22}
_BASE_PT = {"small": 8.6, "regular": 9.4, "large": 10.3}
_GAP_MM = {"compact": 4.0, "regular": 6.5, "airy": 9.5}
_RADIUS_MM = {"square": 0.0, "soft": 1.6, "round": 3.6}


@dataclass
class MoneyRow:
    label: str
    amount: str
    total: bool = False
    negative: bool = False


@dataclass
class Section:
    key: str
    title: str
    suffix: str = ""
    items: list[str] = field(default_factory=list)


def money_rows(d: pdf.QuoteData) -> tuple[list[MoneyRow], list[str]]:
    """The price block's rows (the last is the total) and the notes printed under it."""
    lay = d.layout
    chosen = d.chosen_add_ons
    package = d.package_paise
    if not lay.show_line_prices:
        # Chosen add-ons fold into the package figure; their names are listed under it.
        package += sum(price * qty for _, _, price, qty in chosen)
    rows: list[MoneyRow] = []
    label = "Functions total" if d.pricing == "per_function" else "Package price"
    if lay.show_discount:
        rows.append(MoneyRow(label, pdf.rupees(package)))
        if d.discount_paise:
            rows.append(
                MoneyRow(f"Discount ({d.discount_percent:g}%)", pdf.rupees(-d.discount_paise), negative=True)
            )
    else:
        rows.append(MoneyRow(label, pdf.rupees(package - d.discount_paise)))
    if lay.show_line_prices:
        for name, unit, price, qty in chosen:
            detail = pdf._price(unit, price, qty) if qty > 1 or unit else ""
            rows.append(
                MoneyRow(f"Add-on: {name}" + (f" ({detail})" if detail else ""), pdf.rupees(price * qty))
            )
    tax = pdf._tax_word()
    if d.tax_mode == "exclusive" and d.gst_rate:
        rows.append(MoneyRow(f"{tax} {format_rate(d.gst_rate)}%", pdf.rupees(d.gst_paise)))
    rows.append(MoneyRow("Total", pdf.rupees(d.total_paise), total=True))
    notes: list[str] = []
    if chosen and not lay.show_line_prices:
        notes.append("Includes: " + ", ".join(name for name, *_ in chosen) + ".")
    if d.tax_mode == "inclusive" and d.gst_rate:
        notes.append(f"The price includes {tax} at {format_rate(d.gst_rate)}% ({pdf.rupees(d.gst_paise)}).")
    elif d.tax_mode == "none" or not d.gst_rate:
        notes.append(f"No {tax} is charged on this quotation.")
    return rows, notes


def sections(d: pdf.QuoteData) -> dict[str, Section]:
    """Each section with something to show (the price block always shows)."""
    lay = d.layout

    def title(key: str) -> str:
        return lay.headings.get(key) or pdf.QUOTE_HEADINGS[key]

    found: dict[str, Section] = {}
    if d.programs:
        found["programs"] = Section("programs", title("programs"))
    for key, items in (
        ("deliverables", d.deliverables),
        ("complimentary", d.complimentary),
        ("notes", d.notes),
        ("payment_terms", d.payment_terms),
        ("terms", d.terms),
    ):
        if items:
            found[key] = Section(key, title(key), items=list(items))
    found["price"] = Section("price", title("price"))
    optional = (
        [pdf._add_on(*a) for a in d.optional_add_ons]
        if lay.show_line_prices
        else [name for name, *_ in d.optional_add_ons]
    )
    if optional:
        found["add_ons"] = Section(
            "add_ons",
            title("add_ons"),
            suffix="Not included in the price above"
            + ("" if lay.show_line_prices else "; prices on request"),
            items=optional,
        )
    return found


def _initials(*names: str | None) -> str:
    letters = [n.strip()[0].upper() for n in names if n and n.strip()]
    return " & ".join(letters[:2])


def _font_faces(ids: list[str]) -> list[dict[str, Any]]:
    """@font-face rules for the fonts in use: each weight as two families (latin, then latin-ext for
    ₹ and accented letters), so Pango falls back glyph by glyph."""
    faces: list[dict[str, Any]] = []
    for fid in dict.fromkeys(ids):
        f = designs.FONTS[fid]
        weights = sorted({f.heading_weight, f.regular, f.bold})
        for sub, suffix in (("latin", ""), ("latin-ext", "-x")):
            for w in weights:
                faces.append(
                    {
                        "family": f"dd-{fid}{suffix}",
                        "weight": w,
                        "style": "normal",
                        "url": font_url(f"{f.family}-{sub}-{w}-normal.woff2"),
                    }
                )
            if f.italic:
                faces.append(
                    {
                        "family": f"dd-{fid}{suffix}",
                        "weight": f.italic,
                        "style": "italic",
                        "url": font_url(f"{f.family}-{sub}-{f.italic}-italic.woff2"),
                    }
                )
    # Only files we ship (a few fonts have no latin-ext file).
    return [x for x in faces if (FONTS_DIR / x["url"].rsplit("/", 1)[1]).exists()]


def _stack(fid: str, generic: str) -> str:
    return f"dd-{fid}, dd-{fid}-x, dd-inter, dd-inter-x, {generic}"


def look(dsg: schemas.DocumentDesign, accent: str, page_size: str, margins: str) -> dict[str, Any]:
    """The design's colours, fonts and measures, as the shared page styles read them."""
    head_f, body_f = designs.FONTS[dsg.heading_font], designs.FONTS[dsg.body_font]
    script = designs.FONTS.get(dsg.script_font) if dsg.script_font != "none" else None
    fonts: list[str] = [dsg.heading_font, dsg.body_font, "inter"] + ([dsg.script_font] if script else [])
    return {
        "design": dsg,
        "c": designs.resolve_colours(dsg, accent),
        "faces": _font_faces(fonts),
        "heading_stack": _stack(dsg.heading_font, "serif" if head_f.kind == "serif" else "sans-serif"),
        "body_stack": _stack(dsg.body_font, "serif" if body_f.kind == "serif" else "sans-serif"),
        "script_stack": _stack(dsg.script_font, "cursive") if script else None,
        "heading_weight": head_f.heading_weight,
        "body_weight": body_f.regular,
        "bold_weight": body_f.bold,
        "base_pt": _BASE_PT[dsg.scale],
        "gap_mm": _GAP_MM[dsg.spacing],
        "radius_mm": _RADIUS_MM[dsg.corners],
        "page": "letter" if page_size == "letter" else "A4",
        # A full-page cover is a hair shorter than the page, so rounding never spills a blank page.
        "page_h_mm": 279 if page_size == "letter" else 296.5,
        "margin_mm": _MARGINS.get(margins, 15),
    }


def design_of(d: pdf.QuoteData) -> schemas.DocumentDesign:
    lay = d.layout
    if lay.design is not None:
        return lay.design
    return designs.legacy_design(
        schemas.QuoteLayout(font=lay.font, style=lay.style),
        lay.accent,
    )


def context(d: pdf.QuoteData) -> dict[str, Any]:
    """Everything the quotation template prints, worked out here so the template stays simple."""
    pdf._COUNTRY.set(d.letterhead.country)
    lay, lh = d.layout, d.letterhead
    dsg = design_of(d)

    meta = [("Quotation no.", d.number)] if d.number else []
    meta.append(("Date", pdf.fmt_date(d.issued_on)))
    if d.version > 1:
        meta.append(("Revision", str(d.version)))
    if d.valid_until:
        meta.append(("Valid until", pdf.fmt_date(d.valid_until)))

    contact: list[str] = []
    if lay.show_contact:
        if lh.address:
            contact.append(lh.address)
        line = " · ".join(x for x in (lh.phone, lh.email) if x)
        if line:
            contact.append(line)
        if lh.gstin:
            contact.append(f"GSTIN {lh.gstin} ({gst.STATES.get(lh.state_code or '', '')})")
    links = [(label, pdf._readable(url), url) for label, url in lh.links] if lay.show_links else []

    couple = " & ".join(n for n in (d.bride_name, d.groom_name) if n)
    found = sections(d)
    blocks = {f"block:{b.id}": b for b in lay.blocks}
    flow: list[dict[str, Any]] = []
    for key in dict.fromkeys([*lay.order, *pdf.QUOTE_HEADINGS, *blocks]):
        if key in blocks:
            b = blocks[key]
            flow.append(
                {
                    "block": b,
                    "image": image_uri(b.image) if b.kind == "image" else None,
                }
            )
        elif key in found and (key not in lay.hidden or key == "price"):
            flow.append({"section": found[key]})

    rows, money_notes = money_rows(d)
    footer = ""
    if lay.show_footer:
        footer = "This is a quotation, not a tax invoice."
        if d.valid_until:
            footer += f" Valid until {pdf.fmt_date(d.valid_until)}."
    return {
        **look(dsg, lay.accent, lay.page_size, lay.margins),
        "d": d,
        "lay": lay,
        "title_word": lay.title_text or "Quotation",
        "meta": meta,
        "contact": contact,
        "links": links,
        "logo": image_uri(lh.logo) if lay.logo != "none" else None,
        "logo_pos": lay.logo,
        "signature": image_uri(lh.signature) if lay.show_signature else None,
        "cover": image_uri(lay.cover_image),
        "couple": couple,
        "monogram": _initials(d.bride_name, d.groom_name) or _initials(lh.name),
        "dates": pdf.date_span(d.event_dates) if d.event_dates else "",
        "functions": len(d.programs),
        "greeting": dsg.greeting or f"Dear {d.client_name},",
        "flow": flow,
        "money": rows,
        "money_notes": money_notes,
        "total": rows[-1].amount,
        "footer": footer,
    }


def quotation_html(d: pdf.QuoteData) -> str:
    return render("quotation.html.j2", **context(d))


def quotation_pdf(d: pdf.QuoteData) -> bytes:
    return html_to_pdf(quotation_html(d))
