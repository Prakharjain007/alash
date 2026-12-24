"""The portfolio-style web quote: the sent quotation drawn as a themed page on the family's link.

It is a paid feature (owner decision 2026-12-06): which plans include it comes from configuration
(the plan's `web_quote` entitlement, and on Basic the `web_quotes_per_year` limit), never from
hardcoded prices. The words and figures are the
same as the PDF's (both read `documents._quote_data`); the look is the quotation's DocumentDesign.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.region import region_of
from app.features.billing import pdf, schemas
from app.features.billing.models import Quotation, QuotationVersion, QuoteKind
from app.features.billing.render import FONTS_DIR
from app.features.billing.render import quotation as rendered

FONT_FILE = re.compile(r"^[a-z0-9-]+\.woff2$")


async def allowed(db: AsyncSession, studio_id: uuid.UUID, q: Quotation) -> bool:
    """Whether this quotation's link shows the web quote: the plan includes it (set in /admin) and
    either has no yearly limit or this quotation was counted when it was sent."""
    from app.features.subscriptions import entitlements

    if not await entitlements.has(db, studio_id, entitlements.Feature.WEB_QUOTE):
        return False
    if q.web_quote_at is not None:
        return True
    return await entitlements.allowance(db, studio_id, entitlements.Limit.WEB_QUOTES_PER_YEAR) is None


async def claim(db: AsyncSession, q: Quotation) -> None:
    """On sending a made-in-app version: counts the quotation as one of the year's web quotes while
    the plan has room. Past the limit the quotation still goes out; its link shows the PDF, and the
    studio sees the limit meter with the upgrade prompt."""
    from app.features.subscriptions import entitlements

    if q.web_quote_at is not None or not await entitlements.has(
        db, q.studio_id, entitlements.Feature.WEB_QUOTE
    ):
        return
    limit = entitlements.Limit.WEB_QUOTES_PER_YEAR
    allowed = await entitlements.allowance(db, q.studio_id, limit)
    if allowed is not None and await entitlements.yearly_used(db, q.studio_id, limit) >= allowed:
        return
    q.web_quote_at = datetime.now(UTC)


def font_path(name: str) -> str | None:
    """A bundled document font by file name, or None (only plain names of files we ship)."""
    if not FONT_FILE.match(name):
        return None
    path = FONTS_DIR / name
    return str(path) if path.is_file() else None


def _money(text: str, country: str) -> str:
    """PDF money ("Rs. 2,50,000.00") as the web shows it ("₹2,50,000")."""
    region = region_of(country)
    return re.sub(r"(\d)\.00\b", r"\1", text.replace(region.pdf_prefix, region.symbol))


def _cover_url(token: str) -> str:
    return f"{get_settings().frontend_url}/api/v1/share/{token}/cover"


async def build(
    db: AsyncSession, studio_id: uuid.UUID, version: QuotationVersion, token: str
) -> schemas.WebQuote | None:
    """The web quote of a sent, made-in-app version; None for uploaded quotations."""
    from app.features.billing.documents import _quote_data

    if version.kind != QuoteKind.BUILT:
        return None
    d = await _quote_data(db, studio_id, version)
    country = d.letterhead.country
    pdf._COUNTRY.set(country)
    lay = d.layout
    dsg = rendered.design_of(d)
    styles = rendered.look(dsg, lay.accent, lay.page_size, lay.margins)
    api = f"{get_settings().frontend_url}/api/v1/document-fonts/"
    fonts = [
        schemas.WebFont(
            family=f["family"], weight=f["weight"], style=f["style"], url=api + f["url"].rsplit("/", 1)[1]
        )
        for f in styles["faces"]
    ]

    found = rendered.sections(d)
    flow: list[schemas.WebSection] = []
    blocks = {f"block:{b.id}": b for b in lay.blocks}
    for key in dict.fromkeys([*lay.order, *pdf.QUOTE_HEADINGS, *blocks]):
        if key in blocks:
            b = blocks[key]
            if b.kind in ("heading", "text") and b.text:
                flow.append(
                    schemas.WebSection(key="heading" if b.kind == "heading" else "text", title=b.text)
                )
        elif key in found and (key not in lay.hidden or key == "price"):
            sec = found[key]
            items = sec.items
            if key == "add_ons":
                items = [_money(x, country) for x in items]
            flow.append(schemas.WebSection(key=sec.key, title=sec.title, suffix=sec.suffix, items=items))

    rows, notes = rendered.money_rows(d)
    couple = " & ".join(n for n in (d.bride_name, d.groom_name) if n) or None
    return schemas.WebQuote(
        layout=dsg.layout,
        scheme=dsg.scheme,
        colours=styles["c"],
        fonts=fonts,
        heading_family=styles["heading_stack"],
        body_family=styles["body_stack"],
        script_family=styles["script_stack"],
        capitals=dsg.heading_case == "capitals",
        studio_name=d.letterhead.name,
        title=d.title,
        couple=couple,
        dates=pdf.date_span(d.event_dates) if d.event_dates else "",
        client_name=d.client_name,
        greeting=dsg.greeting if dsg.layout == "letter" else None,
        intro=d.intro,
        valid_until=d.valid_until,
        cover_url=_cover_url(token) if lay.cover_image else None,
        programs=[
            schemas.WebProgram(
                name=p.name,
                when=p.when if lay.show_program_details else None,
                venue=p.venue if lay.show_program_details else None,
                services=list(p.services),
                note=p.note,
                price=_money(p.price, country) if p.price and lay.show_line_prices else None,
            )
            for p in d.programs
        ],
        flow=flow,
        money=[
            schemas.WebMoney(
                label=r.label, amount=_money(r.amount, country), total=r.total, negative=r.negative
            )
            for r in rows
        ],
        money_notes=[_money(n, country) for n in notes],
        total=_money(rows[-1].amount, country),
    )


async def cover(db: AsyncSession, studio_id: uuid.UUID, version: QuotationVersion) -> bytes | None:
    """The cover photo the web quote shows (the one its PDF prints)."""
    from app.features.billing.documents import _quote_data

    if version.kind != QuoteKind.BUILT:
        return None
    return (await _quote_data(db, studio_id, version)).layout.cover_image
