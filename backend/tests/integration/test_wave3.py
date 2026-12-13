"""The price list (cost and usual price), the reports hub, message templates and the public studio
profile with its enquiry form."""

from tests.conftest import ClientFactory
from tests.helpers import add_member, owner_with_studio


async def test_price_list_costs_are_for_money_people_only(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    created = await owner.post(
        "/api/v1/services",
        json={
            "name": "Candid photographer",
            "kind": "service",
            "cost_paise": 400_000,
            "price_paise": 800_000,
        },
    )
    assert created.status_code == 201, created.text
    item = created.json()
    assert item["cost_paise"] == 400_000
    dup = await owner.post("/api/v1/services", json={"name": "candid PHOTOGRAPHER"})
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "service_exists"

    # A photographer can't read the price list; sales sees names but its costs only with money access.
    photographer, _ = await add_member(owner, make_client, "p@example.com", "photographer", "Pia")
    assert (await photographer.get("/api/v1/services")).status_code == 403
    sales, sales_id = await add_member(owner, make_client, "s@example.com", "sales", "Sam")
    assert (await sales.get("/api/v1/services")).json()[0]["cost_paise"] == 400_000
    await owner.put(
        f"/api/v1/team/members/{sales_id}/access",
        json={"capabilities": ["bookings.read_all", "bookings.write"]},
    )
    hidden = (await sales.get("/api/v1/services")).json()[0]
    assert hidden["cost_paise"] is None and hidden["price_paise"] is None
    assert (await sales.post("/api/v1/services", json={"name": "Drone"})).status_code == 403

    # Edit, remove, and add the same name again (brought back, not duplicated).
    edited = await owner.put(
        f"/api/v1/services/{item['id']}", json={"name": "Candid photographer", "cost_paise": 450_000}
    )
    assert edited.json()["cost_paise"] == 450_000
    assert (await owner.delete(f"/api/v1/services/{item['id']}")).status_code == 204
    assert (await owner.get("/api/v1/services")).json() == []
    back = await owner.post("/api/v1/services", json={"name": "Candid photographer", "cost_paise": 1})
    assert back.status_code == 201 and back.json()["id"] == item["id"]

    other = await owner_with_studio(make_client, "b@example.com", "Studio B")
    assert (await other.get("/api/v1/services")).json() == []
    assert (await other.delete(f"/api/v1/services/{item['id']}")).status_code == 404


async def test_reports_hub(make_client: ClientFactory) -> None:
    from tests.helpers import booking_payload, create_client_record, create_crew

    owner = await owner_with_studio(make_client)
    crew_id = await create_crew(owner)
    client_id = await create_client_record(owner)
    payload = booking_payload(client_id)
    payload["functions"][0]["crew_ids"] = [crew_id]
    booking = await owner.post("/api/v1/bookings", json=payload)
    assert booking.status_code == 201, booking.text
    first_date = min(f["event_date"] for f in payload["functions"] if f.get("event_date"))
    period = {"start": first_date[:7] + "-01", "end": "2027-12-31"}

    monthly = (await owner.get("/api/v1/reports/monthly", params=period)).json()
    assert sum(r["bookings"] for r in monthly["rows"]) == 1
    assert sum(r["booked_paise"] for r in monthly["rows"]) == 25_000_000
    assert monthly["rows"][0]["month"] == first_date[:7]  # empty months before are skipped

    dues = (await owner.get("/api/v1/reports/dues")).json()
    assert len(dues["rows"]) == 1
    row = dues["rows"][0]
    assert row["charged_paise"] == 25_000_000
    assert row["balance_paise"] == row["charged_paise"] - row["received_paise"]

    crew = (await owner.get("/api/v1/reports/crew", params=period)).json()
    assert crew["rows"][0]["crew_member_id"] == crew_id and crew["rows"][0]["functions"] == 1
    assert crew["rows"][0]["owed_paise"] == crew["rows"][0]["earned_paise"] - crew["rows"][0]["paid_paise"]

    bookings = (await owner.get("/api/v1/reports/bookings", params=period)).json()
    assert [b["order_id"] for b in bookings["rows"]] == [booking.json()["id"]]

    for name in ("monthly", "dues", "crew", "bookings"):
        x = await owner.get(f"/api/v1/reports/{name}.xlsx", params=period)
        assert x.status_code == 200 and x.content[:2] == b"PK", name
    bad = await owner.get("/api/v1/reports/monthly", params={"start": "2027-02-01", "end": "2027-01-01"})
    assert bad.status_code == 422

    # Reports need money access, and stay per studio.
    photographer, _ = await add_member(owner, make_client, "p@example.com", "photographer", "Pia")
    assert (await photographer.get("/api/v1/reports/dues")).status_code == 403
    other = await owner_with_studio(make_client, "b@example.com", "Studio B")
    assert (await other.get("/api/v1/reports/dues")).json()["rows"] == []


async def test_message_templates(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    assert (await owner.get("/api/v1/studios/current")).json()["message_templates"] == {}
    saved = await owner.patch(
        "/api/v1/studios/current",
        json={"message_templates": {"gallery_view": "  Photos: {link}  "}},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["message_templates"] == {"gallery_view": "Photos: {link}"}
    # Unknown keys and empty wording are refused; leaving the field out keeps it.
    bad = await owner.patch("/api/v1/studios/current", json={"message_templates": {"other": "x"}})
    assert bad.status_code == 422
    empty = await owner.patch("/api/v1/studios/current", json={"message_templates": {"gallery_view": " "}})
    assert empty.status_code == 422
    kept = await owner.patch("/api/v1/studios/current", json={"city": "Pune"})
    assert kept.json()["message_templates"] == {"gallery_view": "Photos: {link}"}
    reset = await owner.patch("/api/v1/studios/current", json={"message_templates": {}})
    assert reset.json()["message_templates"] == {}


async def test_public_studio_page_and_enquiry_funnel(make_client: ClientFactory) -> None:
    from datetime import date, timedelta

    from tests.helpers import booking_payload, create_client_record
    from tests.integration.test_compare_wave import TINY_PNG

    owner = await owner_with_studio(make_client)
    page = (await owner.get("/api/v1/profile")).json()
    assert page["slug"] == "lens-light-studio" and page["published"] is False
    public = await make_client()
    assert (await public.get("/api/v1/p/lens-light-studio")).status_code == 404  # unpublished

    service = (await owner.post("/api/v1/services", json={"name": "Candid", "price_paise": 900_000})).json()
    ticket = (
        await owner.post(
            "/api/v1/profile/photos/upload", json={"content_type": "image/png", "size_bytes": 100}
        )
    ).json()
    put = await owner.put(
        ticket["upload_url"].replace("http://testserver", ""), content=TINY_PNG, headers=ticket["headers"]
    )
    assert put.status_code == 204
    body = {
        "slug": "lens-light",
        "published": True,
        "headline": "Candid weddings",
        "service_ids": [service["id"]],
        "show_prices": False,
        "daily_capacity": 1,
        "photos": [{"key": ticket["key"], "caption": "Haldi"}],
        "reviews": [{"name": "Priya", "text": "Lovely work", "rating": 5}],
    }
    saved = await owner.put("/api/v1/profile", json=body)
    assert saved.status_code == 200, saved.text
    assert saved.json()["url"].endswith("/p/lens-light")
    foreign = await owner.put(
        "/api/v1/profile", json={**body, "photos": [{"key": "studios/x/profile/a.png"}]}
    )
    assert foreign.status_code == 422

    # A booked date shows as busy; prices stay hidden unless the studio shows them.
    busy_day = date.today() + timedelta(days=40)
    client_id = await create_client_record(owner)
    payload = booking_payload(client_id)
    payload["functions"] = [{"name": "Wedding", "event_date": busy_day.isoformat()}]
    assert (await owner.post("/api/v1/bookings", json=payload)).status_code == 201
    shown = (await public.get("/api/v1/p/LENS-LIGHT")).json()
    assert shown["busy_dates"] == [busy_day.isoformat()]
    assert shown["services"] == [
        {"id": service["id"], "name": "Candid", "kind": "service", "price_paise": None, "unit": None}
    ]
    assert len(shown["photos"]) == 1 and shown["reviews"][0]["name"] == "Priya"

    # Funnel: opens and starts per channel, then enquiries; a full date and no consent are refused.
    for kind in ("open", "open", "start"):
        r = await public.post("/api/v1/p/lens-light/track", json={"via": "instagram", "kind": kind})
        assert r.status_code == 204
    enquiry = {"name": "Meera", "phone": "+919822222222", "via": "instagram", "consent": True}
    full = await public.post(
        "/api/v1/p/lens-light/enquire", json={**enquiry, "event_date": busy_day.isoformat()}
    )
    assert full.status_code == 409 and full.json()["error"]["code"] == "date_booked"
    no_consent = await public.post("/api/v1/p/lens-light/enquire", json={**enquiry, "consent": False})
    assert no_consent.status_code == 422
    ok = await public.post(
        "/api/v1/p/lens-light/enquire",
        json={**enquiry, "service": "Candid", "event_date": (busy_day + timedelta(days=1)).isoformat()},
    )
    assert ok.status_code == 202, ok.text
    lead = (await owner.get("/api/v1/leads")).json()[0]
    assert (lead["source"], lead["source_ref"], lead["service"]) == ("profile", "instagram", "Candid")
    assert (await owner.post(f"/api/v1/leads/{lead['id']}/convert")).status_code == 200

    qr = await owner.get("/api/v1/profile/qr.svg")
    assert qr.status_code == 200 and qr.content.startswith(b"<?xml")
    funnel = (await owner.get("/api/v1/profile/funnel")).json()["rows"]
    assert funnel == [
        {"via": "instagram", "opens": 2, "starts": 1, "enquiries": 1, "clients": 1, "quoted": 0, "booked": 0}
    ]

    # Slugs are unique across studios; a hidden page is gone again.
    other = await owner_with_studio(make_client, "b@example.com", "Studio B")
    taken = await other.put("/api/v1/profile", json={"slug": "lens-light"})
    assert taken.status_code == 409 and taken.json()["error"]["code"] == "slug_taken"
    assert (await owner.put("/api/v1/profile", json={**body, "published": False})).status_code == 200
    assert (await public.get("/api/v1/p/lens-light")).status_code == 404


async def test_quotation_priced_per_function(make_client: ClientFactory) -> None:
    from tests.helpers import booking_payload, create_client_record

    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": booking["id"]})).json()
    content = q["content"]
    content["pricing"] = "per_function"
    content["programs"][0].update(price_paise=6_000_000, services=[{"count": 1, "name": "Candid"}])
    content["programs"][1].update(included=True, services=[{"count": 1, "name": "Candid"}])
    content["package_price_paise"] = 1  # ignored: the functions decide it
    saved = await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["content"]["package_price_paise"] == 6_000_000
    file = await owner.get(f"/api/v1/billing/quotations/{q['id']}/versions/1/file")
    assert file.status_code == 200 and file.content.startswith(b"%PDF-")

    from app.features.billing import documents, schemas

    lines = documents.content_lines(schemas.QuoteContent.model_validate(body["content"]))
    assert [(line.description.split(" (")[0], line.unit_price_paise) for line in lines] == [
        (content["programs"][0]["name"], 6_000_000)
    ]


async def test_studio_default_quotation_design(make_client: ClientFactory) -> None:
    from tests.helpers import booking_payload, create_client_record

    owner = await owner_with_studio(make_client)
    assert (await owner.get("/api/v1/billing/quotations/default-layout")).json() == {"layout": None}
    saved = await owner.put(
        "/api/v1/billing/quotations/default-layout",
        json={"layout": {"show_line_prices": False, "accent": "brand", "title_text": "Proposal"}},
    )
    assert saved.status_code == 200, saved.text
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": booking["id"]})).json()
    assert q["content"]["layout"]["show_line_prices"] is False
    assert q["content"]["layout"]["title_text"] == "Proposal"
    reset = await owner.put("/api/v1/billing/quotations/default-layout", json={"layout": None})
    assert reset.json() == {"layout": None}


async def test_suppliers_and_monthly_gst_report(make_client: ClientFactory) -> None:
    from datetime import UTC, datetime

    from app.database.session import session_factory
    from app.features.reports.gst_report import monthly_reminders
    from tests.helpers import create_client_record, last_message, manual_invoicing

    owner = await owner_with_studio(make_client)
    await manual_invoicing(owner)
    profile = (await owner.get("/api/v1/billing/profiles")).json()[0]
    body = {
        **{k: profile[k] for k in ("name", "invoice_prefix", "receipt_prefix")},
        "state_code": "23",
        "gstin": "23AAAAA0000A1Z5",
        "is_default": True,
    }
    assert (await owner.put(f"/api/v1/billing/profiles/{profile['id']}", json=body)).status_code == 200
    family = await create_client_record(owner)
    firm = (
        await owner.post(
            "/api/v1/clients",
            json={"full_name": "Acme Events", "phone": "9812345670", "gstin": "27AAAAA0000A1Z5"},
        )
    ).json()["id"]
    line = {"description": "Photography", "unit_price_paise": 10_000_000, "gst_rate": 18}
    for client_id, pos in ((family, None), (firm, "27")):
        payload = {"client_id": client_id, "issue_date": "2026-11-10", "lines": [line]}
        if pos:
            payload["place_of_supply"] = pos
        assert (await owner.post("/api/v1/billing/invoices", json=payload)).status_code == 201

    # A supplier with a GSTIN: their bill's GST is input tax credit.
    bad = await owner.post("/api/v1/billing/suppliers", json={"name": "Printer", "gstin": "123"})
    assert bad.status_code == 422
    sup = await owner.post(
        "/api/v1/billing/suppliers",
        json={"name": "Album Printer", "category": "Albums", "gstin": "23AAAAA0000A1Z5"},
    )
    assert sup.status_code == 201, sup.text
    sid = sup.json()["id"]
    exp = await owner.post(
        "/api/v1/billing/expenses",
        json={
            "category": "printing",
            "amount_paise": 1_180_000,
            "gst_paise": 180_000,
            "spent_on": "2026-11-12",
            "supplier_id": sid,
            "bill_number": "AP-77",
        },
    )
    assert exp.status_code == 201, exp.text
    assert exp.json()["supplier_name"] == "Album Printer" and exp.json()["gst_paise"] == 180_000
    over = await owner.post(
        "/api/v1/billing/expenses",
        json={"category": "printing", "amount_paise": 100, "gst_paise": 200, "spent_on": "2026-11-12"},
    )
    assert over.status_code == 422
    listed = (await owner.get("/api/v1/billing/suppliers")).json()
    assert listed[0]["bills"] == 1 and listed[0]["lifetime_paise"] == 1_180_000

    report = (await owner.get("/api/v1/reports/gst", params={"month": "2026-11"})).json()
    kinds = {(r["kind"], r["state_code"]) for r in report["output"]}
    assert kinds == {("B2C", "23"), ("B2B", "27")}
    assert report["output_tax_paise"] == 3_600_000
    assert report["input_tax_paise"] == 180_000 and report["net_paise"] == 3_420_000
    x = await owner.get("/api/v1/reports/gst.xlsx", params={"month": "2026-11"})
    assert x.status_code == 200 and x.content[:2] == b"PK"

    # Auditor hand-off by email; the reminder on the 5th, once.
    assert (await owner.post("/api/v1/reports/gst/send", params={"month": "2026-11"})).status_code == 422
    await owner.put("/api/v1/reports/gst/auditor", json={"auditor_email": "ca@example.com"})
    assert (await owner.post("/api/v1/reports/gst/send", params={"month": "2026-11"})).status_code == 202
    assert "Net GST: Rs. 34,200.00" in last_message("ca@example.com").body
    async with session_factory()() as db:
        assert await monthly_reminders(db, datetime(2026, 12, 5, 6, tzinfo=UTC)) == 1
    async with session_factory()() as db:
        assert await monthly_reminders(db, datetime(2026, 12, 5, 7, tzinfo=UTC)) == 0

    archived = await owner.delete(f"/api/v1/billing/suppliers/{sid}")
    assert archived.status_code == 204 and (await owner.get("/api/v1/billing/suppliers")).json() == []


async def test_invoice_design(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    design = (await owner.get("/api/v1/billing/invoices/design")).json()["layout"]
    assert design["order"] == ["notes", "bank", "upi", "signature"]
    sample = await owner.post("/api/v1/billing/invoices/design/preview", json={"layout": design})
    assert sample.status_code == 200 and sample.content.startswith(b"%PDF-"), sample.text
    custom = {
        **design,
        "accent": "navy",
        "title_text": "Bill",
        "labels": {**design["labels"], "description": "Service"},
        "show_quantity": False,
        "show_received": False,
        "order": ["signature", "notes"],
        "hidden": ["upi"],
        "footer_text": "Thank you for choosing us",
    }
    saved = await owner.put("/api/v1/billing/invoices/design", json={"layout": custom})
    assert saved.status_code == 200, saved.text
    assert saved.json()["layout"]["order"] == ["signature", "notes", "bank", "upi"]
    preview = await owner.post("/api/v1/billing/invoices/design/preview", json={"layout": custom})
    assert preview.status_code == 200 and preview.content.startswith(b"%PDF-")


async def test_dispatch_dates_and_courier_label(make_client: ClientFactory) -> None:
    from tests.helpers import booking_payload, create_client_record

    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    patched = await owner.patch(
        f"/api/v1/bookings/{booking['id']}",
        json={"dispatch_on": "2027-01-05", "deliver_by": "2027-01-09", "dispatch_note": "Album + 2 frames"},
    )
    assert patched.status_code == 200, patched.text
    assert (patched.json()["dispatch_on"], patched.json()["deliver_by"]) == ("2027-01-05", "2027-01-09")
    for size in ("4x6", "4x4", "a6", "a5", "a4"):
        pdf = await owner.get(f"/api/v1/bookings/{booking['id']}/label.pdf", params={"size": size})
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-"), size
    custom = await owner.get(
        f"/api/v1/bookings/{booking['id']}/label.pdf",
        params={"size": "custom", "width_mm": 100, "height_mm": 80},
    )
    assert custom.status_code == 200
    bad = await owner.get(f"/api/v1/bookings/{booking['id']}/label.pdf", params={"size": "custom"})
    assert bad.status_code == 422
    other = await owner_with_studio(make_client, "b@example.com", "Studio B")
    assert (await other.get(f"/api/v1/bookings/{booking['id']}/label.pdf")).status_code == 404


async def test_editor_gets_one_booking(make_client: ClientFactory) -> None:
    from tests.helpers import booking_payload, create_client_record

    owner = await owner_with_studio(make_client)
    editor, editor_id = await add_member(owner, make_client, "ed@example.com", "editor", "Esha Editor")
    client_id = await create_client_record(owner)
    mine = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    payload = booking_payload(client_id, title="Other wedding")
    payload["functions"][0]["event_date"] = "2027-02-01"
    payload["functions"][1]["event_date"] = "2027-02-02"
    other = (await owner.post("/api/v1/bookings", json=payload)).json()

    assert (await editor.get(f"/api/v1/bookings/{mine['id']}")).status_code == 404
    assert (await editor.get(f"/api/v1/media/orders/{mine['id']}/folders")).status_code == 404
    saved = await owner.put(f"/api/v1/bookings/{mine['id']}/editors", json={"membership_ids": [editor_id]})
    assert saved.status_code == 200 and saved.json()["membership_ids"] == [editor_id]
    assert (await owner.get(f"/api/v1/bookings/{mine['id']}/editors")).json()["membership_ids"] == [editor_id]

    seen = await editor.get(f"/api/v1/bookings/{mine['id']}")
    assert seen.status_code == 200 and len(seen.json()["functions"]) == 2
    assert (await editor.get(f"/api/v1/media/orders/{mine['id']}/folders")).status_code == 200
    assert (await editor.get(f"/api/v1/bookings/{other['id']}")).status_code == 404
    listed = (await editor.get("/api/v1/bookings")).json()["items"]
    assert [b["id"] for b in listed] == [mine["id"]]
    # Editors can't hand out access themselves; removing them closes it again.
    assert (
        await editor.put(f"/api/v1/bookings/{mine['id']}/editors", json={"membership_ids": []})
    ).status_code == 403
    await owner.put(f"/api/v1/bookings/{mine['id']}/editors", json={"membership_ids": []})
    assert (await editor.get(f"/api/v1/bookings/{mine['id']}")).status_code == 404


async def test_private_favourites_and_closing_warnings(make_client: ClientFactory) -> None:
    from datetime import UTC, datetime, timedelta
    from urllib.parse import parse_qs, urlparse

    from app.features.maintenance import expiry_warnings
    from tests.integration.test_gallery import _gallery_with_photos

    owner = await owner_with_studio(make_client)
    gallery, _ = await _gallery_with_photos(owner)
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    family = await make_client()
    code = gallery["code"]
    await family.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    folder = (await family.get(f"/api/v1/g/{code}")).json()["folders"][0]["id"]
    ids = [p["id"] for p in (await family.get(f"/api/v1/g/{code}/folders/{folder}/photos")).json()["items"]]
    for pid in ids:
        assert (await family.put(f"/api/v1/g/{code}/favourites/{pid}", json={"on": True})).status_code == 204
    await family.put(f"/api/v1/g/{code}/favourites/{ids[0]}", json={"on": False})
    assert sorted((await family.get(f"/api/v1/g/{code}/favourites")).json()) == sorted(ids[1:])
    only = await family.get(f"/api/v1/g/{code}/folders/{folder}/photos", params={"favourites": True})
    assert {p["id"] for p in only.json()["items"]} == set(ids[1:])
    picked = (await family.post(f"/api/v1/g/{code}/favourites/select")).json()
    assert picked == {"picked": 2, "skipped": 0}  # the pick limit is 2
    # A view-only visitor has no favourites.
    viewer = await make_client()
    await viewer.post(f"/api/v1/g/{code}/access", json={"pin": "246813"})
    assert (await viewer.get(f"/api/v1/g/{code}/favourites")).status_code == 403

    # Closing warnings: a week before, then a day before, each once.
    await owner.patch(
        f"/api/v1/galleries/orders/{gallery['order_id']}",
        json={"expires_at": (datetime.now(UTC) + timedelta(days=5)).isoformat()},
    )
    assert await expiry_warnings() == 1
    assert await expiry_warnings() == 0
    assert await expiry_warnings(datetime.now(UTC) + timedelta(days=4, hours=12)) == 1
    titles = [n["title"] for n in (await owner.get("/api/v1/notifications")).json()["items"]]
    assert any("closes tomorrow" in t for t in titles) and any("closes in a week" in t for t in titles)


async def test_gallery_films(make_client: ClientFactory) -> None:
    from urllib.parse import parse_qs, urlparse

    from tests.integration.test_gallery import _gallery_with_photos

    owner = await owner_with_studio(make_client)
    gallery, _ = await _gallery_with_photos(owner, 1)
    order = gallery["order_id"]
    ticket = await owner.post(
        f"/api/v1/galleries/orders/{order}/videos/upload",
        json={"content_type": "video/mp4", "size_bytes": 64},
    )
    assert ticket.status_code == 200, ticket.text
    t = ticket.json()
    put = await owner.put(
        t["upload_url"].replace("http://testserver", ""), content=b"\x00" * 64, headers=t["headers"]
    )
    assert put.status_code == 204
    added = await owner.post(
        f"/api/v1/galleries/orders/{order}/videos", json={"key": t["key"], "title": "Teaser"}
    )
    assert added.status_code == 201, added.text
    assert added.json()[0]["title"] == "Teaser" and added.json()[0]["size_bytes"] == 64
    again = await owner.post(f"/api/v1/galleries/orders/{order}/videos", json={"key": t["key"], "title": "x"})
    assert again.status_code == 409
    foreign = await owner.post(
        f"/api/v1/galleries/orders/{order}/videos",
        json={"key": "studios/x/orders/y/videos/z.mp4", "title": "x"},
    )
    assert foreign.status_code == 422

    family = await make_client()
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    code = gallery["code"]
    assert (await family.get(f"/api/v1/g/{code}/videos")).status_code == 401  # locked until the PIN
    await family.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    films = (await family.get(f"/api/v1/g/{code}/videos")).json()
    assert [f["title"] for f in films] == ["Teaser"] and films[0]["download_url"]

    vid = added.json()[0]["id"]
    assert (await owner.delete(f"/api/v1/galleries/orders/{order}/videos/{vid}")).json() == []
    other = await owner_with_studio(make_client, "b@example.com", "Studio B")
    assert (await other.get(f"/api/v1/galleries/orders/{order}/videos")).status_code == 404


async def test_studio_whatsapp_number(make_client: ClientFactory) -> None:
    from app.database.session import session_factory
    from app.features.studios.models import Studio
    from app.features.studios.whatsapp_sender import sender_for

    owner = await owner_with_studio(make_client)
    off = (await owner.get("/api/v1/studios/current/whatsapp")).json()
    assert off["connected"] is False and {t["name"] for t in off["templates"]} >= {"guest_photos"}
    bad = await owner.put(
        "/api/v1/studios/current/whatsapp", json={"phone_number_id": "abc", "access_token": "x"}
    )
    assert bad.status_code == 422
    token = "EAAG" + "x" * 40
    on = await owner.put(
        "/api/v1/studios/current/whatsapp", json={"phone_number_id": "1234567890", "access_token": token}
    )
    assert on.status_code == 200, on.text
    assert on.json()["connected"] is True and "access_token" not in on.json() and token not in on.text
    async with session_factory()() as db:
        studio = (await db.scalars(__import__("sqlalchemy").select(Studio))).first()
        assert studio is not None and token not in str(studio.whatsapp_sender)  # stored encrypted
        assert sender_for(studio) is None  # development sends through the console, not Meta
    photographer, _ = await add_member(owner, make_client, "p@example.com", "photographer", "Pia")
    assert (await photographer.get("/api/v1/studios/current/whatsapp")).status_code == 403
    gone = await owner.delete("/api/v1/studios/current/whatsapp")
    assert gone.json()["connected"] is False


async def test_fill_with_ai_drafts(make_client: ClientFactory) -> None:
    import base64

    owner = await owner_with_studio(make_client)
    lead = await owner.post(
        "/api/v1/ai/extract", json={"kind": "client", "text": "Hi, Meera here, wedding 14 Feb"}
    )
    assert lead.status_code == 200, lead.text
    assert lead.json()["client"]["full_name"] == "Meera Shah" and lead.json()["expense"] is None
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 20).decode()
    bill = await owner.post(
        "/api/v1/ai/extract", json={"kind": "expense", "image_base64": png, "image_type": "image/png"}
    )
    assert bill.status_code == 200 and bill.json()["expense"]["gst_rupees"] == 1800
    assert (await owner.post("/api/v1/ai/extract", json={"kind": "payment"})).status_code == 422
    bad = await owner.post(
        "/api/v1/ai/extract", json={"kind": "expense", "image_base64": "%%%", "image_type": "image/png"}
    )
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "bad_image"
    photographer, _ = await add_member(owner, make_client, "p@example.com", "photographer", "Pia")
    assert (
        await photographer.post("/api/v1/ai/extract", json={"kind": "expense", "text": "x"})
    ).status_code == 403


async def test_business_csv_export(make_client: ClientFactory) -> None:
    import csv
    import io
    import zipfile

    from tests.helpers import booking_payload, create_client_record

    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner, "=Sharma Family")
    await owner.post("/api/v1/bookings", json=booking_payload(client_id))
    counts = {f["name"]: f["rows"] for f in (await owner.get("/api/v1/exports/business")).json()["files"]}
    assert counts["clients"] == 1 and counts["bookings"] == 1 and counts["functions"] == 2
    z = await owner.get("/api/v1/exports/business.zip")
    assert z.status_code == 200 and z.content[:2] == b"PK"
    archive = zipfile.ZipFile(io.BytesIO(z.content))
    assert {"clients.csv", "bookings.csv", "payments.csv", "README.txt"} <= set(archive.namelist())
    rows = list(csv.reader(io.StringIO(archive.read("clients.csv").decode("utf-8-sig"))))
    assert rows[0][0] == "Name" and rows[1][0] == "'=Sharma Family"  # formulas stay text
    bookings = list(csv.reader(io.StringIO(archive.read("bookings.csv").decode("utf-8-sig"))))
    assert bookings[1][2] == "'=Sharma Family"
    manager, _ = await add_member(owner, make_client, "m@example.com", "manager", "Mo")
    assert (await manager.get("/api/v1/exports/business")).status_code == 403


async def test_bookable_time_slots(make_client: ClientFactory) -> None:
    from datetime import date, timedelta

    from tests.helpers import booking_payload, create_client_record

    owner = await owner_with_studio(make_client)
    slots = [
        {"id": "morning", "name": "Morning", "start": "07:00", "end": "13:00"},
        {"id": "evening", "name": "Evening", "start": "18:00", "end": "01:00"},  # past midnight
    ]
    saved = await owner.put(
        "/api/v1/profile", json={"slug": "slot-studio", "published": True, "slots": slots}
    )
    assert saved.status_code == 200, saved.text
    assert [s["id"] for s in saved.json()["slots"]] == ["morning", "evening"]
    dup = await owner.put("/api/v1/profile", json={"slug": "slot-studio", "slots": [slots[0], slots[0]]})
    assert dup.status_code == 422

    half = date.today() + timedelta(days=30)
    whole = date.today() + timedelta(days=31)
    client_id = await create_client_record(owner)
    p1 = booking_payload(client_id)
    p1["functions"] = [
        {"name": "Sangeet", "event_date": half.isoformat(), "start_time": "19:00", "end_time": "23:30"}
    ]
    assert (await owner.post("/api/v1/bookings", json=p1)).status_code == 201
    p2 = booking_payload(client_id, title="Second")
    p2["functions"] = [{"name": "Wedding", "event_date": whole.isoformat()}]  # no time: the whole day
    assert (await owner.post("/api/v1/bookings", json=p2)).status_code == 201

    public = await make_client()
    page = (await public.get("/api/v1/p/slot-studio")).json()
    assert page["busy_dates"] == [whole.isoformat()]
    assert page["slot_busy"] == {half.isoformat(): ["evening"]}
    base = {"name": "Ira", "phone": "+919833333333", "consent": True, "event_date": half.isoformat()}
    taken = await public.post("/api/v1/p/slot-studio/enquire", json={**base, "slot_id": "evening"})
    assert taken.status_code == 409 and taken.json()["error"]["code"] == "slot_booked"
    unknown = await public.post("/api/v1/p/slot-studio/enquire", json={**base, "slot_id": "night"})
    assert unknown.status_code == 422
    ok = await public.post("/api/v1/p/slot-studio/enquire", json={**base, "slot_id": "morning"})
    assert ok.status_code == 202, ok.text
    assert (await owner.get("/api/v1/leads")).json()[0]["slot"] == "Morning 07:00-13:00"


async def test_client_paid_gallery_renewal(make_client: ClientFactory) -> None:
    from datetime import UTC, datetime, timedelta
    from urllib.parse import parse_qs, urlparse

    from tests.integration.test_gallery import _gallery_with_photos

    owner = await owner_with_studio(make_client)
    defaults = (await owner.get("/api/v1/galleries/defaults")).json()
    r = await owner.put(
        "/api/v1/galleries/defaults", json={**defaults, "renewal_price_paise": 200_000, "renewal_days": 180}
    )
    assert r.status_code == 200, r.text
    gallery, _ = await _gallery_with_photos(owner, 1)
    order = gallery["order_id"]
    family = await make_client()
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    code = gallery["code"]
    await family.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})

    # Far from closing: no offer yet.
    assert (await family.get(f"/api/v1/g/{code}/renewal")).json()["offered"] is False
    closes = datetime.now(UTC) + timedelta(days=10)
    await owner.patch(f"/api/v1/galleries/orders/{order}", json={"expires_at": closes.isoformat()})
    offer = (await family.get(f"/api/v1/g/{code}/renewal")).json()
    assert offer["offered"] is True and offer["price_paise"] == 200_000 and offer["days"] == 180

    paid = await family.post(f"/api/v1/g/{code}/renewal", json={"payer_name": "Priya", "reference": "UTR123"})
    assert paid.status_code == 200 and paid.json()["pending"] is True
    again = await family.post(f"/api/v1/g/{code}/renewal", json={"payer_name": "Priya"})
    assert again.status_code == 409 and again.json()["error"]["code"] == "renewal_pending"
    viewer = await make_client()
    await viewer.post(f"/api/v1/g/{code}/access", json={"pin": "246813"})
    assert (await viewer.get(f"/api/v1/g/{code}/renewal")).status_code == 403

    listed = (await owner.get(f"/api/v1/galleries/orders/{order}/renewals")).json()
    assert listed[0]["status"] == "requested" and listed[0]["reference"] == "UTR123"
    done = await owner.post(f"/api/v1/galleries/renewals/{listed[0]['id']}/confirm")
    assert done.status_code == 200, done.text
    assert done.json()[0]["status"] == "confirmed"
    new = datetime.fromisoformat((await owner.get(f"/api/v1/galleries/orders/{order}")).json()["expires_at"])
    assert new > closes + timedelta(days=179)
    payments = (await owner.get("/api/v1/billing/payments")).json()["items"]
    assert any(p["amount_paise"] == 200_000 and p["reference"] == "UTR123" for p in payments)
    twice = await owner.post(f"/api/v1/galleries/renewals/{listed[0]['id']}/confirm")
    assert twice.status_code == 409
    other = await owner_with_studio(make_client, "b@example.com", "Studio B")
    assert (await other.post(f"/api/v1/galleries/renewals/{listed[0]['id']}/decline")).status_code == 404


async def test_lead_follow_ups(make_client: ClientFactory) -> None:
    from datetime import UTC, datetime, timedelta

    owner = await owner_with_studio(make_client)
    await owner.put("/api/v1/profile", json={"slug": "fu-studio", "published": True})
    public = await make_client()
    sent = await public.post(
        "/api/v1/p/fu-studio/enquire", json={"name": "Kavya", "phone": "+919844444444", "consent": True}
    )
    assert sent.status_code == 202
    lead = (await owner.get("/api/v1/leads")).json()[0]
    assert lead["next_follow_up"] is None
    due = datetime.now(UTC) + timedelta(days=2)
    t = await owner.post(
        "/api/v1/tasks", json={"title": "Call Kavya back", "due_at": due.isoformat(), "lead_id": lead["id"]}
    )
    assert t.status_code == 201, t.text
    assert t.json()["lead_name"] == "Kavya"
    lead = (await owner.get("/api/v1/leads")).json()[0]
    assert lead["next_follow_up"] is not None
    assert [x["id"] for x in (await owner.get("/api/v1/tasks", params={"lead_id": lead["id"]})).json()] == [
        t.json()["id"]
    ]
    converted = (await owner.post(f"/api/v1/leads/{lead['id']}/convert")).json()
    moved = (await owner.get("/api/v1/tasks", params={"client_id": converted["client_id"]})).json()
    assert [x["id"] for x in moved] == [t.json()["id"]]
    other = await owner_with_studio(make_client, "b@example.com", "Studio B")
    bad = await other.post("/api/v1/tasks", json={"title": "x", "lead_id": lead["id"]})
    assert bad.status_code == 422


async def test_deliverables_tracker(make_client: ClientFactory) -> None:
    from datetime import date, timedelta
    from urllib.parse import parse_qs, urlparse

    from tests.integration.test_gallery import _gallery_with_photos

    owner = await owner_with_studio(make_client)
    editor, editor_id = await add_member(owner, make_client, "ed@example.com", "editor", "Esha")
    gallery, _ = await _gallery_with_photos(owner, 1)
    order = gallery["order_id"]
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": order})).json()
    content = q["content"]
    content["deliverables"] = [{"count": 1, "name": "Album"}, {"count": 1, "name": "Teaser film"}]
    assert (
        await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    ).status_code == 200
    made = (await owner.post(f"/api/v1/bookings/{order}/deliverables/from-quotation")).json()
    assert [d["name"] for d in made] == ["Album", "Teaser film"]
    again = (await owner.post(f"/api/v1/bookings/{order}/deliverables/from-quotation")).json()
    assert len(again) == 2  # not duplicated

    album = made[0]
    late_day = (date.today() - timedelta(days=1)).isoformat()
    body = {
        "name": "Album",
        "status": "editing",
        "assignee_membership_id": editor_id,
        "due_on": late_day,
        "internal_note": "Use matte paper",
        "client_note": "Designing your spreads",
        "client_visible": True,
    }
    upd = await owner.put(f"/api/v1/deliverables/{album['id']}", json=body)
    assert upd.status_code == 200, upd.text
    assert upd.json()["late"] is True and upd.json()["assignee_name"] == "Esha"
    board = (await owner.get("/api/v1/deliverables")).json()
    assert board[0]["id"] == album["id"]  # late first

    # The editor sees and moves only their own; can't rename or reassign.
    mine = (await editor.get("/api/v1/deliverables")).json()
    assert [d["id"] for d in mine] == [album["id"]]
    moved = await editor.put(
        f"/api/v1/deliverables/{album['id']}",
        json={**body, "name": "Renamed", "status": "client_review", "link": "https://example.com/proof"},
    )
    assert (
        moved.status_code == 200
        and moved.json()["name"] == "Album"
        and moved.json()["status"] == "client_review"
    )
    assert (await editor.put(f"/api/v1/deliverables/{made[1]['id']}", json=body)).status_code == 404
    assert (
        await editor.post(f"/api/v1/bookings/{order}/deliverables", json={"name": "x"})
    ).status_code == 403

    # The family sees status and their note, never the internal note.
    hide = await owner.put(
        f"/api/v1/deliverables/{made[1]['id']}", json={"name": "Teaser film", "client_visible": False}
    )
    assert hide.status_code == 200
    family = await make_client()
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    await family.post(f"/api/v1/g/{gallery['code']}/access", json={"pin": "246813", "selector_token": token})
    shown = (await family.get(f"/api/v1/g/{gallery['code']}/deliverables")).json()
    assert shown == [
        {
            "name": "Album",
            "status": "client_review",
            "status_label": "Waiting for your review",
            "due_on": late_day,
            "note": "Designing your spreads",
            "link": "https://example.com/proof",
        }
    ]
    done = await owner.put(f"/api/v1/deliverables/{album['id']}", json={**body, "status": "delivered"})
    assert done.json()["delivered_at"] and done.json()["late"] is False
    assert (await owner.get("/api/v1/deliverables")).json()[0]["name"] == "Teaser film"


async def test_white_label(make_client: ClientFactory) -> None:
    from sqlalchemy import update

    from app.database.session import session_factory
    from app.features.notifications.service import deliver
    from app.features.subscriptions.models import Plan
    from app.integrations import messaging
    from tests.helpers import make_paying
    from tests.integration.test_gallery import _gallery_with_photos

    owner = await owner_with_studio(make_client)
    gallery, _ = await _gallery_with_photos(owner, 1)
    public = await make_client()
    assert (await public.get(f"/api/v1/g/{gallery['code']}")).json()["white_label"] is False
    on = await owner.patch("/api/v1/studios/current", json={"white_label": True})
    assert on.status_code == 200 and on.json()["white_label"] is True
    # A trial keeps the credit on client pages; a paid plan with white label removes it.
    assert (await public.get(f"/api/v1/g/{gallery['code']}")).json()["white_label"] is False
    await make_paying(on.json()["id"])
    assert (await public.get(f"/api/v1/g/{gallery['code']}")).json()["white_label"] is True
    kept = await owner.patch("/api/v1/studios/current", json={"city": "Pune"})
    assert kept.json()["white_label"] is True

    # Emails for the studio go out without our sign-off (and, with a real sender, under its name).
    studio_id = (await owner.get("/api/v1/studios/current")).json()["id"]
    await deliver(
        "email", "fam@example.com", "selection_reminder", ["Priya", "Wedding", "https://x"], studio_id
    )
    assert "bookings, billing and photo delivery" not in messaging.OUTBOX[-1].body
    await owner.patch("/api/v1/studios/current", json={"white_label": False})
    await deliver(
        "email", "fam@example.com", "selection_reminder", ["Priya", "Wedding", "https://x"], studio_id
    )
    assert "bookings, billing and photo delivery" in messaging.OUTBOX[-1].body

    # A plan without white label can't turn it on.
    async with session_factory()() as db:
        await db.execute(update(Plan).values(white_label=False))
        await db.commit()
    refused = await owner.patch("/api/v1/studios/current", json={"white_label": True})
    assert refused.status_code == 403 and refused.json()["error"]["code"] == "plan_limit"
