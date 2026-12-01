"""Client source, company and GSTIN, and the computed client status with a manual Lost."""

from tests.conftest import ClientFactory
from tests.helpers import booking_payload, create_client_record, owner_with_studio, register


async def test_source_company_and_gstin_for_an_indian_studio(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    created = await owner.post(
        "/api/v1/clients",
        json={
            "full_name": "Mehta Events",
            "source": "Instagram",
            "company": "Mehta Events Pvt Ltd",
            "gstin": " 27abcde1234f1z5 ",
        },
    )
    assert created.status_code == 201, created.text
    client = created.json()
    assert (client["source"], client["company"], client["gstin"]) == (
        "Instagram",
        "Mehta Events Pvt Ltd",
        "27ABCDE1234F1Z5",
    )
    bad = await owner.patch(f"/api/v1/clients/{client['id']}", json={"gstin": "27ABCDE1234F1X5"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_gstin"
    bad_new = await owner.post("/api/v1/clients", json={"full_name": "X", "gstin": "12345"})
    assert bad_new.status_code == 422
    cleared = await owner.patch(f"/api/v1/clients/{client['id']}", json={"gstin": "", "source": "My cousin"})
    assert cleared.json()["gstin"] is None and cleared.json()["source"] == "My cousin"
    found = (await owner.get("/api/v1/clients", params={"q": "Pvt Ltd"})).json()
    assert found["total"] == 1


async def test_gstin_not_checked_outside_india(make_client: ClientFactory) -> None:
    owner = await make_client()
    await register(owner, "us@example.com", "Sam Owner")
    await owner.post("/api/v1/studios", json={"name": "Garden State Studio", "country": "US"})
    created = await owner.post("/api/v1/clients", json={"full_name": "Acme LLC", "gstin": "12-3456789"})
    assert created.status_code == 201, created.text
    assert created.json()["gstin"] == "12-3456789"


async def test_status_is_computed_from_bookings(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    lead = await create_client_record(owner, "Neha Lead")
    upcoming = await create_client_record(owner, "Priya Upcoming")
    undated = await create_client_record(owner, "Kavya Undated")
    past = await create_client_record(owner, "Ritu Past")
    declined = await create_client_record(owner, "Asha Declined")

    def book(client_id: str, functions: list[dict], **extra: object) -> dict:  # type: ignore[type-arg]
        return booking_payload(client_id, functions=functions, advance_paise=0, **extra)

    await owner.post(
        "/api/v1/bookings", json=book(upcoming, [{"name": "Wedding", "event_date": "2099-01-10"}])
    )
    await owner.post("/api/v1/bookings", json=book(undated, [{"name": "Wedding"}], status="quoted"))
    await owner.post("/api/v1/bookings", json=book(past, [{"name": "Wedding", "event_date": "2020-01-10"}]))
    res = await owner.post(
        "/api/v1/bookings",
        json=book(declined, [{"name": "Wedding", "event_date": "2099-02-10"}], status="quoted"),
    )
    await owner.patch(f"/api/v1/bookings/{res.json()['id']}", json={"status": "declined"})

    everyone = (await owner.get("/api/v1/clients")).json()["items"]
    assert {c["full_name"]: c["status"] for c in everyone} == {
        "Asha Declined": "lead",
        "Kavya Undated": "booked",
        "Neha Lead": "lead",
        "Priya Upcoming": "booked",
        "Ritu Past": "past",
    }
    leads = (await owner.get("/api/v1/clients", params={"status": "lead"})).json()
    assert sorted(c["full_name"] for c in leads["items"]) == ["Asha Declined", "Neha Lead"]
    assert (await owner.get(f"/api/v1/clients/{past}")).json()["status"] == "past"
    assert (await owner.get(f"/api/v1/clients/{lead}")).json()["status"] == "lead"


async def test_lost_is_set_and_cleared_by_hand(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    lost = await owner.put(f"/api/v1/clients/{client_id}/lost", json={"reason": "Went with a cheaper studio"})
    assert lost.status_code == 200
    assert (lost.json()["status"], lost.json()["lost_reason"]) == ("lost", "Went with a cheaper studio")
    listed = (await owner.get("/api/v1/clients", params={"status": "lost"})).json()
    assert [c["id"] for c in listed["items"]] == [client_id]

    cleared = await owner.delete(f"/api/v1/clients/{client_id}/lost")
    assert (cleared.json()["status"], cleared.json()["lost_reason"]) == ("lead", None)

    # Booking a lost client clears Lost.
    await owner.put(f"/api/v1/clients/{client_id}/lost", json={})
    await owner.post(
        "/api/v1/bookings",
        json=booking_payload(client_id, functions=[{"name": "Wedding", "event_date": "2099-01-10"}]),
    )
    assert (await owner.get(f"/api/v1/clients/{client_id}")).json()["status"] == "booked"

    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    assert (await other.put(f"/api/v1/clients/{client_id}/lost", json={})).status_code == 404
    assert (await other.delete(f"/api/v1/clients/{client_id}/lost")).status_code == 404
