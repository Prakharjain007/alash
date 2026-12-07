"""Query and booked flows with the quotation maker: tentative dates, drafts that follow the booking,
sent versions that are frozen and flagged when the booking changes, uploads (PDF/JPG), marking a
query booked (clash check, advance, agreed version) and quotation lines on the invoice."""

from typing import Any

from tests.conftest import Api, ClientFactory
from tests.helpers import booking_payload, create_client_record, create_crew, owner_with_studio


async def _query(owner: Api, crew_id: str | None = None) -> dict[str, Any]:
    client_id = await create_client_record(owner)
    payload = booking_payload(client_id, status="quoted", advance_paise=0)
    if crew_id:
        payload["functions"][0]["crew_ids"] = [crew_id]
    created = await owner.post("/api/v1/bookings", json=payload)
    assert created.status_code == 201, created.text
    return dict(created.json())


async def _upload(owner: Api, data: bytes, content_type: str) -> str:
    ticket = (
        await owner.post(
            "/api/v1/billing/quotations/upload", json={"size_bytes": len(data), "content_type": content_type}
        )
    ).json()
    put = await owner.put(
        ticket["upload_url"].replace("http://testserver", ""), content=data, headers=ticket["headers"]
    )
    assert put.status_code == 204
    return str(ticket["key"])


async def test_query_dates_are_tentative(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    crew = await create_crew(owner)
    query = await _query(owner, crew)
    assert query["status"] == "quoted"
    # A real booking on the same date with the same photographer: told, but not blocked.
    client_id = await create_client_record(owner, "Kavya Rao")
    payload = booking_payload(client_id, title="Kavya & Dev wedding")
    payload["functions"][0]["crew_ids"] = [crew]
    booked = await owner.post("/api/v1/bookings", json=payload)
    assert booked.status_code == 201, booked.text
    clashes = booked.json()["warnings"]
    assert clashes and all(c["tentative"] for c in clashes)
    assert any(c["type"] == "crew" for c in clashes)
    entries = (
        await owner.get("/api/v1/calendar", params={"start": "2026-12-01", "end": "2026-12-31"})
    ).json()
    tentative = {e["order_title"] for e in entries if e["tentative"]}
    assert tentative == {query["title"]}

    # Declined queries free their dates.
    await owner.patch(f"/api/v1/bookings/{query['id']}", json={"status": "declined"})
    entries = (
        await owner.get("/api/v1/calendar", params={"start": "2026-12-01", "end": "2026-12-31"})
    ).json()
    assert all(e["order_id"] != query["id"] for e in entries)


async def test_quotation_maker_drafts_revisions_and_booking(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    crew = await create_crew(owner)
    query = await _query(owner, crew)
    order_id = query["id"]

    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": order_id})).json()
    assert q["editable"] and q["current_version"] == 1
    content = q["content"]
    # Pre-filled from the booking: its functions, its total as the package price, the couple.
    assert [p["name"] for p in content["programs"]] == [f["name"] for f in query["functions"]]
    assert content["package_price_paise"] == query["total_amount_paise"]
    assert (content["bride_name"], content["groom_name"]) == ("Priya", "Arjun")
    # Building again opens the same draft instead of starting another quotation.
    again = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": order_id})).json()
    assert again["id"] == q["id"] and again["current_version"] == 1

    # An incomplete draft can't be sent.
    early = await owner.post(
        "/api/v1/billing/shares", json={"document_type": "quotation", "document_id": q["id"]}
    )
    assert early.status_code == 422 and early.json()["error"]["code"] == "quotation_incomplete"

    for prog in content["programs"]:
        prog["services"] = [
            {"count": 1, "name": "Traditional Photographer"},
            {"count": 1, "name": "Candid Photographer"},
        ]
    content["programs"][0]["note"] = "Coverage till Vidaai"
    content["deliverables"] = [
        {"count": 1, "name": "Full program highlights (about 8 min)"},
        {"count": 4, "name": "Instagram reels"},
    ]
    content["add_ons"] = [
        {"name": "Pre-wedding shoot (photos and video)", "price_paise": 2_500_000, "included": True},
        {"name": "Photobook", "price_paise": 40_000, "unit": "per sheet"},
    ]
    content["notes"] = ["Travel, stay and food for the team are arranged by the host."]
    content["complimentary"] = [{"count": 1, "name": "Mini album"}]
    content.update(discount_mode="percent", discount_percent=10, gst_rate=18, tax_mode="exclusive")
    # Payment policy and terms live on the business profile, not in the maker.
    profile = await owner.post(
        "/api/v1/billing/profiles",
        json={
            "name": "Kesar Studio",
            "is_default": True,
            "quote_payment_terms": "- Booking time: 25%\nBefore the wedding: 50%\n\nOn delivery: 25%",
            "quote_terms": "No refunds.",
        },
    )
    assert profile.status_code == 201, profile.text
    saved = await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    assert saved.status_code == 200, saved.text
    # ₹2,50,000 - 10% + ₹25,000 add-on = ₹2,50,000, + 18% GST = ₹2,95,000.
    assert saved.json()["totals"] == {
        "package_paise": 25_000_000,
        "discount_paise": 2_500_000,
        "add_ons_paise": 2_500_000,
        "taxable_paise": 25_000_000,
        "gst_paise": 4_500_000,
        "total_paise": 29_500_000,
    }
    # Typing an amount instead works out the percentage.
    as_amount = {**saved.json()["content"], "discount_mode": "amount", "discount_paise": 3_000_000}
    amount = (
        await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": as_amount})
    ).json()
    assert amount["content"]["discount_percent"] == 12
    too_much = {**as_amount, "discount_paise": 30_000_000}
    assert (
        await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": too_much})
    ).status_code == 422
    content = {**saved.json()["content"]}
    await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})

    # A draft follows the booking: moving a function updates it, nothing is flagged.
    first = query["functions"][0]
    await owner.patch(
        f"/api/v1/bookings/{order_id}/functions/{first['id']}",
        json={"event_date": "2026-12-09", "acknowledge_clashes": True},
    )
    live = (await owner.get(f"/api/v1/billing/quotations/{q['id']}")).json()
    assert live["content"]["programs"][0]["event_date"] == "2026-12-09"
    assert live["content"]["programs"][0]["note"] == "Coverage till Vidaai"
    assert live["out_of_date"] == []
    pdf = await owner.get(f"/api/v1/billing/quotations/{q['id']}/versions/1/file")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")

    # Sharing sends it: the version is frozen, edits need a revision.
    share = (
        await owner.post(
            "/api/v1/billing/shares", json={"document_type": "quotation", "document_id": q["id"]}
        )
    ).json()
    sent = (await owner.get(f"/api/v1/billing/quotations/{q['id']}")).json()
    assert sent["editable"] is False and sent["versions"][0]["sent_at"]
    # The sent version keeps the policy it went out with, even if the profile changes later.
    assert sent["content"]["payment_terms"] == [
        "Booking time: 25%",
        "Before the wedding: 50%",
        "On delivery: 25%",
    ]
    assert (
        sent["content"]["terms"] == "No refunds."
        and sent["content"]["complimentary"][0]["name"] == "Mini album"
    )
    await owner.put(
        f"/api/v1/billing/profiles/{profile.json()['id']}",
        json={"name": "Kesar Studio", "is_default": True, "quote_terms": "Changed later."},
    )
    assert (await owner.get(f"/api/v1/billing/quotations/{q['id']}")).json()["content"][
        "terms"
    ] == "No refunds."
    locked = await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    assert locked.status_code == 409 and locked.json()["error"]["code"] == "quotation_sent"
    anon = await make_client()
    opened = await anon.get(share["pdf_url"].replace("http://testserver", ""))
    assert opened.status_code == 200 and opened.content.startswith(b"%PDF-")

    # The booking changes after sending: the studio is told what changed.
    await owner.patch(
        f"/api/v1/bookings/{order_id}/functions/{first['id']}",
        json={"event_date": "2026-12-08", "venue": "Lake Palace", "acknowledge_clashes": True},
    )
    stale = (await owner.get(f"/api/v1/billing/quotations/{q['id']}")).json()
    assert any("moved to 08 Dec 2026" in c for c in stale["out_of_date"])
    assert any("venue changed" in c for c in stale["out_of_date"])

    # A revision carries the prices over and picks up the new booking details.
    v2 = (await owner.post(f"/api/v1/billing/quotations/{q['id']}/revise", json={"note": "New date"})).json()
    assert v2["current_version"] == 2 and v2["editable"] and v2["out_of_date"] == []
    assert v2["content"]["programs"][0]["venue"] == "Lake Palace"
    assert v2["totals"]["total_paise"] == 29_500_000
    await owner.post(f"/api/v1/billing/quotations/{q['id']}/sent")

    # Marking booked: the confirmed booking on the same day needs a confirmation.
    other_client = await create_client_record(owner, "Kavya Rao")
    other = booking_payload(other_client, title="Kavya & Dev wedding")
    other["functions"][0]["event_date"] = "2026-12-08"
    other["functions"][0]["crew_ids"] = [crew]
    assert (
        await owner.post("/api/v1/bookings", json={**other, "acknowledge_clashes": True})
    ).status_code == 201
    clash = await owner.post(f"/api/v1/bookings/{order_id}/confirm", json={"advance_paise": 2_000_000})
    assert clash.status_code == 409 and clash.json()["error"]["code"] == "booking_clash"
    confirmed = await owner.post(
        f"/api/v1/bookings/{order_id}/confirm",
        json={"advance_paise": 2_000_000, "advance_method": "upi", "acknowledge_clashes": True},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "confirmed"
    again_confirm = await owner.post(f"/api/v1/bookings/{order_id}/confirm", json={})
    assert again_confirm.status_code == 409
    agreed = (await owner.get(f"/api/v1/billing/quotations/{q['id']}")).json()
    assert agreed["accepted_version"] == 2
    payments = (await owner.get("/api/v1/billing/payments", params={"order_id": order_id})).json()
    items = payments["items"] if isinstance(payments, dict) else payments
    assert sum(p["amount_paise"] for p in items) == 2_000_000

    # The agreed quote becomes invoice lines: the package after discount, and the chosen add-on.
    lines = (await owner.get(f"/api/v1/billing/quotations/{q['id']}/invoice-lines")).json()
    assert lines["tax_mode"] == "exclusive"
    assert [li["unit_price_paise"] for li in lines["lines"]] == [22_500_000, 2_500_000]
    assert lines["lines"][1]["description"] == "Pre-wedding shoot (photos and video)"
    assert all(li["gst_rate"] == 18 for li in lines["lines"])


async def test_uploads_pdf_and_images_join_the_booking_quotation(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    query = await _query(owner)
    client_id = query["client"]["id"]
    bad = await owner.post(
        "/api/v1/billing/quotations",
        json={
            "client_id": client_id,
            "order_id": query["id"],
            "title": "Quote",
            "key": await _upload(owner, b"GIF89a not allowed", "image/jpeg"),
        },
    )
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_quote_file"
    first = (
        await owner.post(
            "/api/v1/billing/quotations",
            json={
                "client_id": client_id,
                "order_id": query["id"],
                "title": "Quote",
                "key": await _upload(owner, b"%PDF-1.7 designed in Canva", "application/pdf"),
            },
        )
    ).json()
    # A second upload for the same booking is the next version, not a second quotation.
    photo = (
        await owner.post(
            "/api/v1/billing/quotations",
            json={
                "client_id": client_id,
                "order_id": query["id"],
                "title": "Quote",
                "key": await _upload(owner, b"\xff\xd8\xff\xe0 jpeg bytes", "image/jpeg"),
                "note": "Photo of the printed quote",
            },
        )
    ).json()
    assert photo["id"] == first["id"] and photo["current_version"] == 2
    assert [v["kind"] for v in photo["versions"]] == ["jpeg", "pdf"]
    # Switching to the maker adds a made-in-app draft as version 3.
    built = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": query["id"]})).json()
    assert built["id"] == first["id"] and built["current_version"] == 3 and built["editable"]
    no_items = await owner.get(f"/api/v1/billing/quotations/{first['id']}/invoice-lines")
    assert no_items.status_code == 200  # the made-in-app version has the package item
    listed = (await owner.get("/api/v1/billing/quotations", params={"order_id": query["id"]})).json()
    assert len(listed) == 1


def test_drafts_from_the_first_maker_still_open() -> None:
    from app.features.billing.documents import _content_of
    from app.features.billing.models import QuotationVersion, QuoteKind

    old = QuotationVersion(
        kind=QuoteKind.BUILT,
        content={
            "title": "Quotation",
            "sections": [
                {
                    "title": "Haldi",
                    "items": [
                        {"description": "Candid photography", "quantity": 2, "unit_price_paise": 3_000_000}
                    ],
                },
                {
                    "title": "Package",
                    "items": [{"description": "Album", "quantity": 1, "unit_price_paise": 4_000_000}],
                },
            ],
            "discount_paise": 1_000_000,
            "gst_rate": 18,
            "tax_mode": "exclusive",
        },
    )
    content = _content_of(old)
    assert content is not None
    assert content.package_price_paise == 10_000_000 and content.discount_paise == 1_000_000
    assert content.programs[0].services[0].count == 2


def test_add_on_price_times_quantity() -> None:
    from app.features.billing import pdf
    from app.features.billing.schemas import QuoteAddOn

    sheets = QuoteAddOn(name="Extra album sheets", price_paise=40_000, unit="per sheet", quantity=10)
    assert sheets.amount_paise == 400_000
    assert pdf._add_on(sheets.name, sheets.unit, sheets.price_paise, sheets.quantity) == (
        "Extra album sheets: 10 x Rs. 400.00 per sheet = Rs. 4,000.00"
    )


def test_discount_rounds_half_up_like_the_maker() -> None:
    """Percent discounts round halves up (the maker's JavaScript does the same), and an amount turns
    into a percentage rounded half up to two places."""
    from app.features.billing.schemas import QuoteContent, hundredths

    assert hundredths(12.345) == 1235 and hundredths(0.125) == 13 and hundredths(5.88) == 588
    # 2.5% of Rs. 1.00 is 2.5 paise: half up gives 3 (round-half-even would give 2)
    c = QuoteContent(title="Wedding", package_price_paise=100, discount_mode="percent", discount_percent=2.5)
    assert c.discount_paise == 3
    c = QuoteContent(title="Wedding", package_price_paise=42_500_000, discount_paise=2_500_000)
    assert c.discount_percent == 5.88
    c = QuoteContent(title="Wedding", package_price_paise=800, discount_paise=1)  # 0.125%
    assert c.discount_percent == 0.13


def test_quote_totals_for_each_tax_mode() -> None:
    from app.features.billing.documents import quote_totals
    from app.features.billing.models import TaxMode
    from app.features.billing.schemas import QuoteAddOn, QuoteContent

    base = {
        "title": "Wedding",
        "package_price_paise": 10_000_000,
        "discount_paise": 1_000_000,
        "add_ons": [
            QuoteAddOn(name="Album", price_paise=50_000, quantity=3, included=True),
            QuoteAddOn(name="Drone", price_paise=900_000, included=False),
        ],
    }
    ex = quote_totals(QuoteContent(**base, gst_rate=18, tax_mode=TaxMode.EXCLUSIVE))  # type: ignore[arg-type]
    assert (ex.add_ons_paise, ex.taxable_paise, ex.gst_paise, ex.total_paise) == (
        150_000,
        9_150_000,
        1_647_000,
        10_797_000,
    )
    inc = quote_totals(QuoteContent(**base, gst_rate=18, tax_mode=TaxMode.INCLUSIVE))  # type: ignore[arg-type]
    assert inc.total_paise == 9_150_000 and inc.taxable_paise + inc.gst_paise == inc.total_paise
    assert inc.taxable_paise == 7_754_237  # 9,150,000 / 1.18, rounded half up
    none = quote_totals(QuoteContent(**base, gst_rate=0, tax_mode=TaxMode.NONE))  # type: ignore[arg-type]
    assert (none.gst_paise, none.total_paise) == (0, 9_150_000)


def test_per_function_price_is_the_sum_and_caps_the_discount() -> None:
    import pytest
    from pydantic import ValidationError

    from app.features.billing.schemas import QuoteContent

    progs = [
        {"name": "Haldi", "services": [{"name": "Candid", "count": 1}], "price_paise": 3_000_000},
        {"name": "Wedding", "services": [{"name": "Candid", "count": 2}], "price_paise": 7_000_000},
    ]
    c = QuoteContent(title="Wedding", pricing="per_function", programs=progs, package_price_paise=1)  # type: ignore[arg-type]
    assert c.package_price_paise == 10_000_000
    with pytest.raises(ValidationError):
        QuoteContent(title="Wedding", pricing="per_function", programs=progs[:1], discount_paise=5_000_000)  # type: ignore[arg-type]


async def test_draft_saved_as_its_own_version(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    query = await _query(owner)
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": query["id"]})).json()
    content = {**q["content"], "package_price_paise": 20_000_000}
    await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})

    kept = (
        await owner.post(
            f"/api/v1/billing/quotations/{q['id']}/revise",
            json={"keep_draft": True, "note": "Before the discount"},
        )
    ).json()
    assert kept["current_version"] == 2 and kept["editable"]
    assert kept["content"]["package_price_paise"] == 20_000_000
    first = next(v for v in kept["versions"] if v["version"] == 1)
    assert first["note"] == "Before the discount" and first["sent_at"] is None

    # Only the newest draft is edited; version 1 stays as it was.
    await owner.put(
        f"/api/v1/billing/quotations/{q['id']}/draft",
        json={"content": {**kept["content"], "discount_paise": 1_000_000}},
    )
    pdf = await owner.get(f"/api/v1/billing/quotations/{q['id']}/versions/1/file")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
