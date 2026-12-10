"""Automatic invoices: made when a booking is booked, kept in step with the booking total, and
collecting the booking's payments."""

from tests.conftest import Api, ClientFactory
from tests.helpers import booking_payload, create_client_record, owner_with_studio


async def _gst_letterhead(owner: Api) -> None:
    profile = (await owner.get("/api/v1/billing/profiles")).json()[0]
    body = {
        **{k: profile[k] for k in ("name", "invoice_prefix", "receipt_prefix")},
        "state_code": "23",
        "gstin": "23AAAAA0000A1Z5",
        "is_default": True,
    }
    res = await owner.put(f"/api/v1/billing/profiles/{profile['id']}", json=body)
    assert res.status_code == 200, res.text
    # A GSTIN means GST on automatic invoices by default.
    assert res.json()["default_tax_mode"] == "exclusive" and res.json()["default_gst_rate"] == 18


async def _invoices(owner: Api, order_id: str) -> list[dict]:  # type: ignore[type-arg]
    items = (await owner.get("/api/v1/billing/invoices", params={"order_id": order_id})).json()["items"]
    return [(await owner.get(f"/api/v1/billing/invoices/{i['id']}")).json() for i in items]


async def test_booked_booking_gets_an_invoice_with_its_advance(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await _gst_letterhead(owner)
    assert (await owner.get("/api/v1/billing/settings")).json() == {
        "auto_invoice_on_booking": True,
        "quote_price_display": "itemised",
    }
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()

    [invoice] = await _invoices(owner, booking["id"])
    assert invoice["number"] == "INV-0001" and invoice["auto_managed"] and not invoice["booking_changed"]
    assert invoice["tax_mode"] == "exclusive"
    assert [line["description"] for line in invoice["lines"]] == ["Gold - Priya & Arjun wedding"]
    assert invoice["subtotal_paise"] == 25_000_000 and invoice["total_paise"] == 29_500_000
    assert invoice["paid_paise"] == 5_000_000  # the advance counts towards it

    # A later payment for the booking lands on the invoice by itself.
    pay = await owner.post(
        "/api/v1/billing/payments",
        json={
            "order_id": booking["id"],
            "amount_paise": 10_000_000,
            "method": "upi",
            "paid_on": "2026-11-12",
        },
    )
    assert pay.status_code == 201 and pay.json()["invoice_number"] == "INV-0001"
    # One that doesn't fit within what is due stays on the client's account instead.
    too_much = await owner.post(
        "/api/v1/billing/payments",
        json={
            "order_id": booking["id"],
            "amount_paise": 20_000_000,
            "method": "upi",
            "paid_on": "2026-11-12",
        },
    )
    assert too_much.status_code == 201 and too_much.json()["invoice_id"] is None


async def test_total_change_revises_the_automatic_invoice(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)  # no GSTIN: no GST
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    [invoice] = await _invoices(owner, booking["id"])
    assert invoice["tax_mode"] == "none" and invoice["total_paise"] == 25_000_000

    res = await owner.patch(f"/api/v1/bookings/{booking['id']}", json={"total_amount_paise": 30_000_000})
    assert res.status_code == 200, res.text
    [revised] = await _invoices(owner, booking["id"])
    assert revised["number"] == invoice["number"] and revised["version"] == 2
    assert revised["total_paise"] == 30_000_000 and not revised["booking_changed"]
    history = (await owner.get(f"/api/v1/billing/invoices/{invoice['id']}/revisions")).json()
    assert [h["total_paise"] for h in history] == [25_000_000]

    # Edited by hand: the studio owns it, so a later booking change only flags it.
    edited = await owner.put(
        f"/api/v1/billing/invoices/{invoice['id']}",
        json={
            "client_id": client_id,
            "order_id": booking["id"],
            "issue_date": revised["issue_date"],
            "tax_mode": "none",
            "lines": [{"description": "Wedding photography", "unit_price_paise": 30_000_000}],
        },
    )
    assert edited.status_code == 200 and not edited.json()["auto_managed"]
    await owner.patch(f"/api/v1/bookings/{booking['id']}", json={"total_amount_paise": 32_000_000})
    [flagged] = await _invoices(owner, booking["id"])
    assert flagged["total_paise"] == 30_000_000 and flagged["booking_changed"]


async def test_queries_wait_and_cancelled_bookings_cancel(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    query = (
        await owner.post(
            "/api/v1/bookings", json=booking_payload(client_id, status="quoted", advance_paise=0)
        )
    ).json()
    assert await _invoices(owner, query["id"]) == []  # a query isn't billed

    booked = await owner.post(f"/api/v1/bookings/{query['id']}/confirm", json={})
    assert booked.status_code == 200, booked.text
    [invoice] = await _invoices(owner, query["id"])
    assert invoice["status"] == "issued"

    await owner.patch(f"/api/v1/bookings/{query['id']}", json={"status": "cancelled"})
    [cancelled] = await _invoices(owner, query["id"])
    assert cancelled["status"] == "cancelled"  # nothing was paid against it


async def test_studio_can_turn_it_off(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    res = await owner.put("/api/v1/billing/settings", json={"auto_invoice_on_booking": False})
    assert res.status_code == 200 and res.json()["auto_invoice_on_booking"] is False
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    assert await _invoices(owner, booking["id"]) == []
