from tests.conftest import ClientFactory
from tests.helpers import (
    add_member,
    booking_payload,
    create_client_record,
    manual_invoicing,
    owner_with_studio,
)


async def _studio_with_records(owner, staff_id: str | None = None) -> dict:  # type: ignore[no-untyped-def]
    await manual_invoicing(owner)
    profile = (await owner.get("/api/v1/billing/profiles")).json()[0]
    body = {
        **{k: profile[k] for k in ("name", "invoice_prefix", "receipt_prefix")},
        "state_code": "23",
        "is_default": True,
    }
    assert (await owner.put(f"/api/v1/billing/profiles/{profile['id']}", json=body)).status_code == 200
    client_id = await create_client_record(owner, "Priya Sharma")
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    if staff_id:  # a second booking the staff member works on
        payload = booking_payload(client_id, title="Priya & Kabir reception")
        payload["functions"][0]["staff_ids"] = [staff_id]
        assigned = await owner.post("/api/v1/bookings", json={**payload, "acknowledge_clashes": True})
        assert assigned.status_code == 201, assigned.text
        booking["assigned_id"] = assigned.json()["id"]
    invoice = (
        await owner.post(
            "/api/v1/billing/invoices",
            json={
                "client_id": client_id,
                "order_id": booking["id"],
                "issue_date": "2026-11-10",
                "lines": [{"description": "Wedding photography", "unit_price_paise": 1000000}],
            },
        )
    ).json()
    await owner.get(f"/api/v1/galleries/orders/{booking['id']}")
    return {"client_id": client_id, "booking": booking, "invoice": invoice}


async def test_search_finds_each_kind(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    made = await _studio_with_records(owner)
    res = await owner.get("/api/v1/search", params={"q": "priya"})
    assert res.status_code == 200, res.text
    hits = res.json()
    assert [c["id"] for c in hits["clients"]] == [made["client_id"]]
    assert [b["id"] for b in hits["bookings"]] == [made["booking"]["id"]]
    assert hits["invoices"][0]["id"] == made["invoice"]["id"]  # by client name
    assert hits["galleries"][0]["order_id"] == made["booking"]["id"]

    by_number = (await owner.get("/api/v1/search", params={"q": made["invoice"]["number"]})).json()
    assert [i["title"] for i in by_number["invoices"]] == [made["invoice"]["number"]]
    by_phone = (await owner.get("/api/v1/search", params={"q": "98123 45678"})).json()
    assert [c["id"] for c in by_phone["clients"]] == [made["client_id"]]
    # LIKE wildcards are matched literally.
    assert (await owner.get("/api/v1/search", params={"q": "%%"})).json()["clients"] == []
    short = await owner.get("/api/v1/search", params={"q": "p"})
    assert short.status_code == 422 and short.json()["error"]["code"] == "query_too_short"


async def test_search_permissions_and_isolation(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    staff, membership_id = await add_member(owner, make_client, "photo@example.com", "photographer", "Aman")
    made = await _studio_with_records(owner, membership_id)
    seen = (await staff.get("/api/v1/search", params={"q": "priya"})).json()
    assert seen["clients"] == [] and seen["invoices"] == [] and seen["quotations"] == []
    assert seen["galleries"] == []
    # Only the booking they are assigned to, without the client's details.
    assert [b["id"] for b in seen["bookings"]] == [made["booking"]["assigned_id"]]
    assert seen["bookings"][0]["subtitle"] is None and seen["bookings"][0]["client_id"] is None
    assert len((await owner.get("/api/v1/search", params={"q": "priya"})).json()["bookings"]) == 2

    # A locked billing passcode hides invoices, even from the owner.
    assert (await owner.put("/api/v1/billing/lock/passcode", json={"passcode": "4321"})).status_code == 200
    await owner.post("/api/v1/billing/lock/lock")
    locked = (await owner.get("/api/v1/search", params={"q": "priya"})).json()
    assert locked["invoices"] == [] and locked["clients"] != []

    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    theirs = (await other.get("/api/v1/search", params={"q": "priya"})).json()
    assert all(theirs[k] == [] for k in ("clients", "bookings", "invoices", "quotations", "galleries"))
