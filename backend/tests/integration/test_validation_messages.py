"""Validation errors say which field is wrong and why, in words a studio understands."""

from tests.conftest import ClientFactory
from tests.helpers import booking_payload, create_client_record, manual_invoicing, owner_with_studio


async def test_booking_errors_name_the_field(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    payload = booking_payload(await create_client_record(owner))
    payload["total_amount_paise"] = 34_534_544_500
    payload["functions"][0]["name"] = ""
    res = await owner.post("/api/v1/bookings", json=payload)
    assert res.status_code == 422
    message = res.json()["error"]["message"]
    assert message.startswith("Check these: ")
    assert "Total amount can be at most Rs. 10,00,00,000" in message, message
    assert "Functions 1 name" in message, message


async def test_ledger_counts_agreed_booking_totals(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await manual_invoicing(owner)
    client_id = await create_client_record(owner)
    # Booked: Rs 2,50,000 agreed, Rs 50,000 advance. A query for the same client charges nothing.
    assert (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).status_code == 201
    query = booking_payload(client_id, title="Engagement", status="quoted", advance_paise=0)
    query["functions"][0]["event_date"] = "2027-02-01"
    query["functions"] = query["functions"][:1]
    assert (await owner.post("/api/v1/bookings", json=query)).status_code == 201
    ledger = (await owner.get(f"/api/v1/billing/clients/{client_id}/ledger")).json()
    assert ledger["agreed_paise"] == 25_000_000 and ledger["invoiced_paise"] == 0
    assert ledger["received_paise"] == 5_000_000
    assert ledger["balance_paise"] == 20_000_000
    assert [e["kind"] for e in ledger["entries"]].count("booking") == 1
