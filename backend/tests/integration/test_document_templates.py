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
    assert len(ids) == len(set(ids)) == 24
    assert {t.group for t in designs.TEMPLATES} == {"wedding", "modern", "minimal", "formal"}
    assert {t.design.layout for t in designs.TEMPLATES} == set(schemas.DocLayout.__args__)  # type: ignore[attr-defined]
    assert all(t.design.preset == t.id and t.design.brand for t in designs.TEMPLATES)


@pytest.mark.parametrize("brand", ["#8c1c2b", "#f5d90a", "#ffffff", "#000000", "#2b3f8c", "#9be3c4"])
@pytest.mark.parametrize("scheme", list(designs.SCHEME_LABELS))
def test_every_palette_has_readable_text(brand: str, scheme: str) -> None:
    c = designs.palette(brand, scheme)
    pairs = [
        ("ink", "paper"), ("ink", "tint"), ("ink_soft", "paper"), ("ink_soft", "tint"),
        ("accent", "paper"), ("accent_ink", "accent"), ("head_ink", "head"),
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


async def test_templates_and_palettes_api(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    templates = await owner.get("/api/v1/billing/document-templates")
    assert templates.status_code == 200 and len(templates.json()) == 24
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
