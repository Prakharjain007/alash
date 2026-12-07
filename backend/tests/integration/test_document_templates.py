"""Document templates: presets, palettes with readable text, legacy designs, rendering and the API."""

import pytest

from app.features.billing import pdf, schemas
from app.features.billing.render import design as designs
from app.features.billing.render import quotation
from app.features.billing.render.sample import sample_quote
from tests.conftest import ClientFactory
from tests.helpers import booking_payload, create_client_record, owner_with_studio


def test_presets_are_unique_and_valid() -> None:
    ids = [t.id for t in designs.TEMPLATES]
    assert len(ids) == len(set(ids)) == 30
    assert {t.group for t in designs.TEMPLATES} == {"wedding", "modern", "minimal", "formal"}
    assert {t.design.layout for t in designs.TEMPLATES} == set(schemas.DocLayout.__args__)  # type: ignore[attr-defined]
    assert all(t.design.preset == t.id and t.design.brand for t in designs.TEMPLATES)


@pytest.mark.parametrize("brand", ["#8c1c2b", "#f5d90a", "#ffffff", "#000000", "#2b3f8c", "#9be3c4"])
@pytest.mark.parametrize("scheme", list(designs.SCHEME_LABELS))
def test_every_palette_has_readable_text(brand: str, scheme: str) -> None:
    c = designs.palette(brand, scheme)
    pairs = [
        ("ink", "paper"),
        ("ink", "tint"),
        ("ink_soft", "paper"),
        ("ink_soft", "tint"),
        ("accent", "paper"),
        ("accent_ink", "accent"),
        ("head_ink", "head"),
    ]
    for fg, bg in pairs:
        assert designs.contrast(c[fg], c[bg]) >= 4.5, (brand, scheme, fg, bg)


def test_studio_colours_are_checked_too() -> None:
    d = schemas.DocumentDesign(brand="#713f49", colours={"accent": "#f0f0f0", "paper": "#ffffff"})
    c = designs.resolve_colours(d, "#000000")
    assert designs.contrast(c["accent"], c["paper"]) >= 4.5


def test_legacy_layouts_map_to_the_closest_design() -> None:
    lay = schemas.QuoteLayout(font="serif", style="compact")
    d = designs.legacy_design(lay, "#1f3a5f")
    assert (d.layout, d.heading_font, d.spacing, d.brand) == ("desk", "playfair", "compact", "#1f3a5f")


@pytest.mark.parametrize("template", designs.TEMPLATES, ids=lambda t: t.id)
def test_every_template_prints_the_whole_quote(template: schemas.DocumentTemplate) -> None:
    d = sample_quote(template.design)
    html = quotation.quotation_html(d)
    for text in ("Haldi", "Reception", "Premium albums", "Total", "Live photo screen", "Raw files"):
        assert text in html, (template.id, text)
    assert html.count(d.client_name) >= 1


def test_studio_text_is_escaped() -> None:
    d = sample_quote(schemas.DocumentDesign(layout="crest", script_font="great_vibes"))
    d.client_name = "<script>alert(1)</script>"
    d.bride_name = 'A"><img src=x>'
    html = quotation.quotation_html(d)
    assert "<script>alert" not in html and "<img src=x>" not in html


def test_pdf_renders_and_never_loads_outside_resources() -> None:
    d = sample_quote(designs.TEMPLATES_BY_ID["kesar"].design)
    d.layout.blocks = [pdf.QuoteBlockData(id="x", kind="text", text="url(http://example.com/x.png)")]
    out = quotation.quotation_pdf(d)
    assert out.startswith(b"%PDF-")
    with pytest.raises(ValueError):
        from app.features.billing.render import _fetcher

        _fetcher().fetch("http://example.com/font.woff2")
    with pytest.raises(ValueError):
        _fetcher().fetch("file:///C:/Windows/win.ini")


@pytest.mark.parametrize("layout", ["cover", "crest", "poster"])
def test_cover_photo_reaches_the_page(layout: str) -> None:
    """The cover macro once shadowed the cover photo, so the photo never printed."""
    from app.features.billing.render.sample import sample_cover

    d = sample_quote(schemas.DocumentDesign(layout=layout))  # type: ignore[arg-type]
    assert "data:image" not in quotation.quotation_html(d) and "<Macro" not in quotation.quotation_html(d)
    d.layout.cover_image = sample_cover()
    html = quotation.quotation_html(d)
    assert "data:image/jpeg;base64," in html and "Macro" not in html


@pytest.mark.parametrize("template", designs.TEMPLATES, ids=lambda t: t.id)
def test_every_template_renders_a_quote_and_a_long_invoice_offline(
    template: schemas.DocumentTemplate, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.features.billing import render
    from app.features.billing.render.sample import sample_invoice

    fetched: list[str] = []
    local_only = render._fetcher

    def spying() -> object:
        f = local_only()
        real = f.fetch

        def fetch(url: str, headers: object = None) -> object:
            fetched.append(url)
            return real(url, headers)

        f.fetch = fetch
        return f

    monkeypatch.setattr(render, "_fetcher", spying)
    assert quotation.quotation_pdf(sample_quote(template.design, cover=True)).startswith(b"%PDF-")
    long = sample_invoice(template.design, lines=24)
    assert pdf.invoice_pdf(long).startswith(b"%PDF-")
    assert all(not u.startswith(("http:", "https:")) for u in fetched), fetched


def test_letter_size_cover_fits_one_page() -> None:
    import pypdfium2 as pdfium

    for tid in ("chitra", "kesar"):
        d = sample_quote(designs.TEMPLATES_BY_ID[tid].design, cover=True)
        a4 = pdfium.PdfDocument(quotation.quotation_pdf(d))
        d.layout.page_size = "letter"
        letter = pdfium.PdfDocument(quotation.quotation_pdf(d))
        # the cover fills the first page exactly, so the letter copy never gains a blank page
        assert len(letter) <= len(a4) + 1, tid
        assert letter[1].get_textpage().get_text_range().strip(), tid  # page 2 is not blank


async def test_templates_and_palettes_api(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    templates = await owner.get("/api/v1/billing/document-templates")
    assert templates.status_code == 200 and len(templates.json()) == len(designs.TEMPLATES)
    palettes = await owner.post("/api/v1/billing/document-palettes", json={"brand": "#2b3f8c"})
    assert palettes.status_code == 200
    assert [p["scheme"] for p in palettes.json()] == list(designs.SCHEME_LABELS)
    bad = await owner.post("/api/v1/billing/document-palettes", json={"brand": "blue"})
    assert bad.status_code == 422


async def test_a_quotation_saves_and_prints_its_template(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner, "Template Family")
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": booking["id"]})).json()
    content = q["content"]
    content["layout"]["design"] = designs.TEMPLATES_BY_ID["monsoon"].design.model_dump(mode="json")
    saved = await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    assert saved.status_code == 200, saved.text
    assert saved.json()["content"]["layout"]["design"]["layout"] == "band"
    pdf_file = await owner.get(f"/api/v1/billing/quotations/{q['id']}/versions/1/file")
    assert pdf_file.status_code == 200 and pdf_file.content.startswith(b"%PDF-")

    # A cover photo that isn't this studio's quotation image is refused.
    content["layout"]["design"]["cover_image_key"] = "studios/someone-else/quote-images/x.png"
    bad = await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_upload"


# --- invoices on the template renderer ---------------------------------------------------------


@pytest.mark.parametrize("layout", list(schemas.DocLayout.__args__))  # type: ignore[attr-defined]
def test_templated_invoice_prints_every_figure(layout: str) -> None:
    from app.features.billing.render import invoice as templated
    from tests.integration.test_invoice_pdf import ADVANCE, _invoice

    d = _invoice(payments=[ADVANCE])
    d.layout.design = schemas.DocumentDesign(layout=layout, brand="#2b3f8c")  # type: ignore[arg-type]
    html = templated.invoice_html(d, d.layout.design)
    for text in (
        "Tax invoice",
        "INV-0042",
        "Lumen Frames",
        "Rohan Mehta",
        "Wedding photography",
        "SAC 998386",
        "CGST",
        "SGST",
        "Paid so far",
        "Balance due",
        "RCPT-0003",
        "Pay by UPI",
        "Pay by bank transfer",
        "Place of supply",
        "Thank you.",
    ):
        assert text in html, (layout, text)
    assert html.count(pdf.rupees(d.total_paise)) >= 2


def test_templated_invoice_is_a_pdf_and_classic_stays_default() -> None:
    import pypdfium2

    from tests.integration.test_invoice_pdf import _invoice

    classic = pdf.invoice_pdf(_invoice())
    assert classic.startswith(b"%PDF-") and b"ReportLab" in classic
    d = _invoice(cancelled=True, layout=pdf.InvoiceLayoutData(design=designs.TEMPLATES[0].design))
    out = pdf.invoice_pdf(d)
    assert out.startswith(b"%PDF-") and b"ReportLab" not in out
    text = pypdfium2.PdfDocument(out)[0].get_textpage().get_text_range()
    assert "Cancelled invoice" in text and "Pay by UPI" not in text


async def test_invoice_design_saves_a_template(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    current = (await owner.get("/api/v1/billing/invoices/design")).json()
    current["layout"]["design"] = designs.TEMPLATES[3].design.model_dump(mode="json")
    saved = await owner.put("/api/v1/billing/invoices/design", json=current)
    assert saved.status_code == 200, saved.text
    assert saved.json()["layout"]["design"]["preset"] == designs.TEMPLATES[3].id


# --- the portfolio-style web quote (paid plans) --------------------------------------------------


async def test_web_quote_shows_only_on_plans_that_include_it(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.config import get_settings
    from tests.integration.test_quotations import _query

    owner = await owner_with_studio(make_client)
    query = await _query(owner)
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": query["id"]})).json()
    content = q["content"]
    for prog in content["programs"]:
        prog["services"] = [{"count": 1, "name": "Candid Photographer"}]
    content["deliverables"] = [{"count": 1, "name": "Highlights film"}]
    content["add_ons"] = [{"name": "Photobook", "price_paise": 40_000, "unit": "per sheet"}]
    content["layout"]["design"] = designs.TEMPLATES_BY_ID["sindoor"].design.model_dump(mode="json")
    saved = await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    assert saved.status_code == 200, saved.text
    share = await owner.post(
        "/api/v1/billing/shares", json={"document_type": "quotation", "document_id": q["id"]}
    )
    assert share.status_code in (200, 201), share.text
    token = share.json()["url"].rsplit("/", 1)[1]
    anon = await make_client()

    monkeypatch.setattr(get_settings(), "web_quote_plans", [])
    assert (await anon.get(f"/api/v1/share/{token}/info")).json()["web_quote"] is None
    assert (await anon.get(f"/api/v1/share/{token}/cover")).status_code == 404

    monkeypatch.setattr(get_settings(), "web_quote_plans", ["*"])
    web = (await anon.get(f"/api/v1/share/{token}/info")).json()["web_quote"]
    assert web["layout"] == "crest" and web["couple"] == "Priya & Arjun"
    assert [p["name"] for p in web["programs"]] == [f["name"] for f in query["functions"]]
    items = [i for s in web["flow"] for i in s["items"]]
    assert any("Highlights film" in i for i in items)
    assert any(i.startswith("Photobook") and "₹400 " in i for i in items)
    assert web["total"].startswith("₹") and not web["total"].endswith(".00")
    assert web["money"][-1]["total"] and web["fonts"]
    assert web["cover_url"] is None
    font = web["fonts"][0]["url"].split("/api/v1", 1)[1]
    got = await anon.get(f"/api/v1{font}")
    assert got.status_code == 200 and got.headers["content-type"] == "font/woff2"
    assert (await anon.get("/api/v1/document-fonts/..%2f..%2fconfig.py")).status_code == 404


# --- each invoice keeps its look; receipts and booking sheets follow it ---------------------------


def _text(content: bytes) -> str:
    import pypdfium2

    doc = pypdfium2.PdfDocument(content)
    return "\n".join(doc[i].get_textpage().get_text_range() for i in range(len(doc)))


def _classic(content: bytes) -> bool:
    assert content.startswith(b"%PDF-")
    return b"ReportLab" in content


async def test_invoices_keep_the_look_they_were_issued_with(make_client: ClientFactory) -> None:
    from tests.integration.test_invoice_pdf import _gst_studio

    owner = await owner_with_studio(make_client)
    client_id = await _gst_studio(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    advance = (
        await owner.get("/api/v1/billing/payments", params={"client_id": client_id, "unlinked": True})
    ).json()["items"][0]
    body = {
        "client_id": client_id,
        "order_id": booking["id"],
        "issue_date": "2026-11-10",
        "lines": [{"description": "Wedding photography", "unit_price_paise": 20000000, "gst_rate": 18}],
    }
    first = (await owner.post("/api/v1/billing/invoices", json=body)).json()

    # The studio picks a template after the first invoice went out.
    design = (await owner.get("/api/v1/billing/invoices/design")).json()
    design["layout"]["design"] = designs.TEMPLATES_BY_ID["monsoon"].design.model_dump(mode="json")
    assert (await owner.put("/api/v1/billing/invoices/design", json=design)).status_code == 200

    pdf_of = lambda inv: owner.get(f"/api/v1/billing/invoices/{inv['id']}/pdf")  # noqa: E731
    assert _classic((await pdf_of(first)).content)
    second = (await owner.post("/api/v1/billing/invoices", json=body)).json()
    assert not _classic((await pdf_of(second)).content)

    # A revision keeps the invoice's own look.
    revised = await owner.put(f"/api/v1/billing/invoices/{first['id']}", json=body)
    assert revised.status_code == 200 and revised.json()["version"] == 2
    assert _classic((await pdf_of(first)).content)

    # A receipt follows its invoice's look; one not against an invoice, the studio's current look.
    on_first = (
        await owner.post(
            "/api/v1/billing/payments",
            json={
                "invoice_id": first["id"],
                "amount_paise": 1000000,
                "method": "upi",
                "paid_on": "2026-11-11",
            },
        )
    ).json()
    receipt = lambda p: owner.get(f"/api/v1/billing/payments/{p['id']}/receipt")  # noqa: E731
    assert _classic((await receipt(on_first)).content)
    templated = (await receipt(advance)).content
    assert not _classic(templated)
    text = _text(templated)
    assert "payment receipt" in text.lower() and advance["receipt_number"] in text and "Rs. 50,000.00" in text

    sheet = await owner.get(f"/api/v1/billing/orders/{booking['id']}/pdf")
    assert sheet.status_code == 200 and not _classic(sheet.content)
    text = _text(sheet.content)
    for words in ("Priya & Arjun wedding", "Haldi", "Taj Palace", "Contacts on the day", "Balance"):
        assert words in text, words


@pytest.mark.parametrize("template", designs.TEMPLATES, ids=lambda t: t.id)
def test_templated_receipt_and_sheet_render_in_every_template(template: schemas.DocumentTemplate) -> None:
    from datetime import date

    from app.features.billing.render import sheets
    from tests.integration.test_invoice_pdf import _invoice

    lh = _invoice().letterhead
    receipt = pdf.ReceiptData(
        letterhead=lh,
        number="RCPT-0007",
        paid_on=date(2026, 11, 11),
        client_name="Priya Sharma",
        amount_paise=5_000_000,
        method="bank_transfer",
        reference="UTR12345",
        invoice_number="INV-0003",
        booking_title="Priya & Arjun wedding",
        notes=None,
        voided=True,
    )
    text = _text(sheets.receipt_pdf(receipt, template.design, "#713f49", "a4", "normal")).lower()
    for words in ("void receipt", "rcpt-0007", "utr12345", "inv-0003", "voided"):
        assert words in text, (template.id, words)
    sheet = pdf.OrderData(
        letterhead=lh,
        title="Priya & Arjun wedding",
        client_name="Priya Sharma",
        client_phone="+91 98111 11111",
        package_name="Gold",
        total_paise=25_000_000,
        paid_paise=5_000_000,
        status="confirmed",
        functions=[pdf.OrderFunctionData("Haldi", "10 Dec 2026 10:00 AM", "Sharma residence", "Aman Candid")],
        contacts=["Rahul Sharma (Bride's brother): +919811111111"],
        notes="Bring the drone.",
        created_on=date(2026, 11, 1),
    )
    text = _text(sheets.booking_pdf(sheet, template.design, "#713f49", "a4", "normal")).lower()
    for words in ("priya & arjun wedding", "haldi", "aman candid", "rahul sharma", "rs. 2,00,000.00"):
        assert words in text, (template.id, words)
