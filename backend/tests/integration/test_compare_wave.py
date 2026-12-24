"""Client contacts, client summary and Excel import; the quotation's print layout and starting a
quotation from another one."""

import io
from datetime import date
from typing import Any

from openpyxl import Workbook, load_workbook

from app.features.billing import pdf
from app.features.billing.render import quotation
from tests.conftest import ClientFactory
from tests.helpers import booking_payload, create_client_record, owner_with_studio


def _xlsx(rows: list[list[Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    for row in rows:
        ws.append(row)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


async def test_client_family_contacts(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    created = await owner.post(
        "/api/v1/clients",
        json={
            "full_name": "Priya Sharma",
            "phone": "9812345678",
            "source": "Instagram",
            "contacts": [{"name": "Rakesh Sharma", "phone": "9811111111", "relation": "Bride's father"}],
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["contacts"] == [
        {"name": "Rakesh Sharma", "phone": "+919811111111", "relation": "Bride's father"}
    ]
    assert body["source"] == "Instagram"
    cleared = await owner.patch(f"/api/v1/clients/{body['id']}", json={"contacts": None})
    assert cleared.json()["contacts"] == []
    too_many = await owner.patch(
        f"/api/v1/clients/{body['id']}", json={"contacts": [{"name": f"P{i}"} for i in range(5)]}
    )
    assert too_many.status_code == 422


async def test_client_summary_counts(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    booked = await create_client_record(owner, "Booked Family")
    query = await create_client_record(owner, "Query Family")
    await create_client_record(owner, "Lead Family")
    assert (await owner.post("/api/v1/bookings", json=booking_payload(booked))).status_code == 201
    q = booking_payload(query, status="quoted", advance_paise=0)
    q["acknowledge_clashes"] = True  # same dates as the first booking: a warning, not a block
    assert (await owner.post("/api/v1/bookings", json=q)).status_code == 201
    summary = (await owner.get("/api/v1/clients/summary")).json()
    assert summary == {"total": 3, "booked": 1, "queries": 1, "no_bookings": 1}


async def test_import_clients_from_excel(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await create_client_record(owner, "Already Here")  # mobile 9812345678
    template = await owner.get("/api/v1/clients/import-template.xlsx")
    assert template.status_code == 200
    header = [c.value for c in load_workbook(io.BytesIO(template.content)).active[1]]  # type: ignore[index]
    assert header[:2] == ["Name", "Mobile"]
    # The example sits on its own sheet: an unfilled template adds nobody, a filled one adds only its rows.
    empty = await owner.post("/api/v1/clients/import", files={"file": ("t.xlsx", template.content, "x")})
    assert empty.json() == {"added": 0, "duplicates": 0, "problems": []}
    book = load_workbook(io.BytesIO(template.content))
    book["Clients"].append(["Meera Rao", "9855555555", "", "Pune", "12 MG Road, Pune", "Referral"])
    filled = io.BytesIO()
    book.save(filled)
    sent = await owner.post("/api/v1/clients/import", files={"file": ("t.xlsx", filled.getvalue(), "x")})
    assert sent.json() == {"added": 1, "duplicates": 0, "problems": []}

    data = _xlsx(
        [
            ["Name", "Mobile", "Email", "City"],
            ["Anita Verma", 9822222222, "anita@example.com", "Delhi"],
            ["Duplicate", "9812345678", "", ""],
            ["", "", "", ""],
            ["Bad Email", "9833333333", "not-an-email", ""],
            ["No Mobile", "", "", "Pune"],
        ]
    )
    response = await owner.post(
        "/api/v1/clients/import",
        files={
            "file": (
                "clients.xlsx",
                data,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert response.status_code == 200, response.text
    out = response.json()
    assert out["added"] == 2 and out["duplicates"] == 1
    assert [p["row"] for p in out["problems"]] == [5]
    names = {c["full_name"] for c in (await owner.get("/api/v1/clients")).json()["items"]}
    assert {"Anita Verma", "No Mobile"} <= names and "Bad Email" not in names

    no_name = await owner.post(
        "/api/v1/clients/import", files={"file": ("x.xlsx", _xlsx([["Mobile"], ["9844444444"]]), "x")}
    )
    assert no_name.status_code == 422 and no_name.json()["error"]["code"] == "import_no_name_column"
    junk = await owner.post("/api/v1/clients/import", files={"file": ("x.xlsx", b"not excel", "x")})
    assert junk.status_code == 422 and junk.json()["error"]["code"] == "import_unreadable"


async def test_quotation_layout_and_copy_from(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    first_client = await create_client_record(owner, "First Family")
    first = (await owner.post("/api/v1/bookings", json=booking_payload(first_client))).json()
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": first["id"]})).json()
    content = q["content"]
    assert content["layout"]["order"][0] == "programs" and content["layout"]["show_line_prices"] is True
    content["programs"][0]["services"] = [{"count": 2, "name": "Candid Photographer"}]
    content["deliverables"] = [{"count": 1, "name": "Album"}]
    content["add_ons"] = [{"name": "Drone", "price_paise": 1_500_000, "included": True}]
    content["layout"] = {
        "order": ["price", "programs"],  # the rest are added in their default order
        "hidden": ["complimentary"],
        "headings": {"programs": "What we cover"},
        "program_columns": 1,
        "show_line_prices": False,
        "show_discount": False,
        "style": "compact",
        "closing_note": "Thank you!",
    }
    saved = await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    assert saved.status_code == 200, saved.text
    layout = saved.json()["content"]["layout"]
    assert layout["order"][:3] == ["price", "programs", "deliverables"] and len(layout["order"]) == 8
    file = await owner.get(f"/api/v1/billing/quotations/{q['id']}/versions/1/file")
    assert file.status_code == 200 and file.content.startswith(b"%PDF-")

    # A second booking starts from the first quotation: items, price, add-ons and layout copied.
    second_client = await create_client_record(owner, "Second Family")
    payload = booking_payload(second_client)
    payload["functions"][0]["event_date"] = "2027-01-20"
    payload["acknowledge_clashes"] = True
    second = (await owner.post("/api/v1/bookings", json=payload)).json()
    copied = await owner.post(
        "/api/v1/billing/quotations/build", json={"order_id": second["id"], "copy_from": q["id"]}
    )
    assert copied.status_code == 201, copied.text
    c = copied.json()["content"]
    assert c["layout"]["headings"] == {"programs": "What we cover"}
    assert c["add_ons"][0]["name"] == "Drone"
    source_name = content["programs"][0]["name"]
    copied_prog = next(p for p in c["programs"] if p["name"] == source_name)
    first_fn = payload["functions"][0]
    if first_fn["name"] == source_name:
        assert copied_prog["event_date"] == "2027-01-20"  # this booking's date, not the first one's
    # What's included is copied by program name.
    assert copied_prog["services"] == [{"count": 2, "name": "Candid Photographer"}]

    # Another studio's quotation can't be copied.
    other = await owner_with_studio(make_client, "b@example.com", "Studio B")
    other_client = await create_client_record(other, "Their Family")
    theirs = (await other.post("/api/v1/bookings", json=booking_payload(other_client))).json()
    stolen = await other.post(
        "/api/v1/billing/quotations/build", json={"order_id": theirs["id"], "copy_from": q["id"]}
    )
    assert stolen.status_code == 404


def _quote(layout: pdf.QuoteLayoutData) -> pdf.QuoteData:
    letterhead = pdf.Letterhead(
        name="Studio", address=None, phone=None, email=None, gstin=None, state_code=None, bank_details=None
    )
    return pdf.QuoteData(
        letterhead=letterhead,
        title="Quote",
        number="QT-0001",
        client_name="Priya",
        client_phone=None,
        bride_name=None,
        groom_name=None,
        version=1,
        issued_on=date(2026, 11, 30),
        valid_until=None,
        intro=None,
        programs=[
            pdf.QuoteProgramData(name="Wedding", when="15 Dec 2026", venue="Jaipur", services=[], note=None)
        ],
        deliverables=["1 - Album"],
        complimentary=["1 - Mini album"],
        package_paise=10_000_000,
        discount_paise=1_000_000,
        discount_percent=10,
        chosen_add_ons=[("Drone", None, 1_500_000, 1)],
        optional_add_ons=[("LED wall", None, 2_000_000, 1)],
        gst_rate=18,
        tax_mode="exclusive",
        gst_paise=1_890_000,
        total_paise=12_390_000,
        notes=[],
        payment_terms=[],
        terms=[],
        layout=layout,
    )


def test_quote_price_lines_follow_the_layout() -> None:
    def labels(layout: pdf.QuoteLayoutData) -> list[str]:
        return [row.label for row in quotation.money_rows(_quote(layout))[0]]

    assert labels(pdf.QuoteLayoutData()) == [
        "Package price",
        "Discount (10%)",
        "Add-on: Drone",
        "GST 18%",
        "Total",
    ]
    # Prices off: the chosen add-on folds into the package; discount off: one net figure.
    rows, notes = quotation.money_rows(
        _quote(pdf.QuoteLayoutData(show_line_prices=False, show_discount=False))
    )
    assert [r.label for r in rows] == ["Package price", "GST 18%", "Total"]
    assert rows[0].amount == pdf.rupees(10_000_000 + 1_500_000 - 1_000_000)
    assert notes == ["Includes: Drone."]
    sections = quotation.sections(_quote(pdf.QuoteLayoutData(show_line_prices=False)))
    assert sections["add_ons"].items == ["LED wall"]
    assert pdf.quotation_pdf(_quote(pdf.QuoteLayoutData(hidden=["price", "deliverables"]))).startswith(
        b"%PDF-"
    )


# A 1x1 PNG, to print as a logo or an image block.
TINY_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f"
    "15c4890000000d49444154789c6338c1c0f01f00042401c806a1c4780000"
    "000049454e44ae426082"
)


async def test_quotation_designer_saves_and_prints(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner, "Design Family")
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": booking["id"]})).json()
    content = q["content"]
    ticket = await owner.post(
        "/api/v1/billing/quotations/images/upload", json={"content_type": "image/png", "size_bytes": 100}
    )
    assert ticket.status_code == 200, ticket.text
    key = ticket.json()["key"]
    put = await owner.put(
        ticket.json()["upload_url"].replace("http://testserver", ""),
        content=TINY_PNG,
        headers=ticket.json()["headers"],
    )
    assert put.status_code == 204
    content["layout"] = {
        "accent": "brand",
        "font": "serif",
        "page_size": "letter",
        "margins": "wide",
        "logo": "center",
        "title_text": "Proposal",
        "show_contact": False,
        "show_footer": False,
        "blocks": [
            {"id": "intro1", "kind": "heading", "text": "Our story", "align": "center", "size": "large"},
            {"id": "pic1", "kind": "image", "image_key": key, "size": "small"},
            {"id": "line1", "kind": "divider"},
        ],
        "order": ["block:intro1", "block:pic1", "programs", "block:line1", "price", "block:gone"],
    }
    saved = await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    assert saved.status_code == 200, saved.text
    layout = saved.json()["content"]["layout"]
    assert layout["order"][:5] == ["block:intro1", "block:pic1", "programs", "block:line1", "price"]
    assert "block:gone" not in layout["order"] and len(layout["order"]) == 11
    pdf_file = await owner.get(f"/api/v1/billing/quotations/{q['id']}/versions/1/file")
    assert pdf_file.status_code == 200 and pdf_file.content.startswith(b"%PDF-")

    # An image that isn't this studio's quotation image is refused.
    content["layout"]["blocks"][1]["image_key"] = "studios/someone-else/quote-images/x.png"
    bad = await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_upload"
    # Two blocks with one id are refused.
    content["layout"]["blocks"] = [{"id": "a", "kind": "divider"}, {"id": "a", "kind": "spacer"}]
    dup = await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    assert dup.status_code == 422


def test_designer_blocks_and_header_render() -> None:
    lay = pdf.QuoteLayoutData(
        accent="#1f3a5f",
        font="serif",
        logo="center",
        title_text="Estimate",
        page_size="letter",
        margins="narrow",
        blocks=[
            pdf.QuoteBlockData(id="h", kind="heading", text="Hello", align="center"),
            pdf.QuoteBlockData(id="t", kind="text", text="A paragraph", size="large"),
            pdf.QuoteBlockData(id="i", kind="image", image=TINY_PNG),
            pdf.QuoteBlockData(id="bad", kind="image", image=b"not an image"),
            pdf.QuoteBlockData(id="e", kind="text", text=None),
        ],
        order=["block:h", "programs", "block:t", "block:i", "block:bad", "block:e"],
    )
    d = _quote(lay)
    d.letterhead.logo = TINY_PNG
    html = quotation.quotation_html(d)
    assert "Hello" in html and "A paragraph" in html and "Estimate" in html
    assert html.count('src="data:image/png') == 2  # the logo and the readable image block only
    out = pdf.quotation_pdf(d)
    assert out.startswith(b"%PDF-")
    import pypdfium2

    width, _ = pypdfium2.PdfDocument(out)[0].get_size()
    assert round(width) == 612  # US Letter is 612 points wide
