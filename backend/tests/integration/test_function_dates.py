"""Function dates can be to be decided, or pencilled in (tentative): neither blocks other bookings."""

from tests.conftest import ClientFactory
from tests.helpers import booking_payload, create_client_record, create_crew, owner_with_studio


async def test_undecided_and_tentative_dates(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    crew = await create_crew(owner)
    first = booking_payload(await create_client_record(owner))
    first["functions"][0]["crew_ids"] = [crew]
    assert (await owner.post("/api/v1/bookings", json=first)).status_code == 201

    second = booking_payload(await create_client_record(owner, "Kavya Rao"), title="Kavya wedding")
    second["functions"] = [
        # Same day and photographer as the first booking, but only pencilled in: warns, doesn't block.
        {**first["functions"][0], "crew_ids": [crew], "date_tentative": True},
        {"name": "Reception", "event_date": None, "venue": "Club"},  # date to be decided
    ]
    made = await owner.post("/api/v1/bookings", json=second)
    assert made.status_code == 201, made.text
    out = made.json()
    assert out["warnings"] and all(w["tentative"] for w in out["warnings"])
    fns = {f["name"]: f for f in out["functions"]}
    assert fns["Reception"]["event_date"] is None and fns["Reception"]["date_tentative"] is False
    assert fns["Haldi"]["date_tentative"] is True

    entries = (
        await owner.get("/api/v1/calendar", params={"start": "2026-12-01", "end": "2026-12-31"})
    ).json()
    mine = [e for e in entries if e["order_id"] == out["id"]]
    assert [(e["function_name"], e["tentative"]) for e in mine] == [("Haldi", True)]

    # Fixing the date later, then clearing it again.
    reception = fns["Reception"]["id"]
    fixed = await owner.patch(
        f"/api/v1/bookings/{out['id']}/functions/{reception}", json={"event_date": "2027-01-20"}
    )
    assert fixed.status_code == 200, fixed.text
    cleared = await owner.patch(
        f"/api/v1/bookings/{out['id']}/functions/{reception}", json={"event_date": None}
    )
    assert next(f for f in cleared.json()["functions"] if f["id"] == reception)["event_date"] is None


async def test_two_couple_mobiles(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    payload = booking_payload(
        await create_client_record(owner), couple_phone="9876500001", couple_phone_2="9876500002"
    )
    made = (await owner.post("/api/v1/bookings", json=payload)).json()
    assert (made["couple_phone"], made["couple_phone_2"]) == ("+919876500001", "+919876500002")
    changed = await owner.patch(f"/api/v1/bookings/{made['id']}", json={"couple_phone_2": None})
    assert changed.json()["couple_phone_2"] is None
