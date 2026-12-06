"""Availability: functions per day, closed and limited dates, day counts and save-time warnings."""

from typing import Any

from tests.conftest import Api, ClientFactory
from tests.helpers import add_member, booking_payload, create_client_record, owner_with_studio

DAY = "2027-03-14"


async def _book(owner: Api, client_id: str, day: str = DAY, **overrides: Any) -> dict[str, Any]:
    payload = booking_payload(
        client_id,
        functions=[{"name": "Wedding", "event_date": day, "venue": "Taj Palace"}],
        acknowledge_clashes=True,
        **overrides,
    )
    response = await owner.post("/api/v1/bookings", json=payload)
    assert response.status_code == 201, response.text
    return dict(response.json())


async def _check(owner: Api, day: str = DAY) -> dict[str, Any]:
    response = await owner.post(
        "/api/v1/bookings/availability", json={"functions": [{"name": "Reception", "event_date": day}]}
    )
    assert response.status_code == 200, response.text
    return dict(response.json())


async def test_functions_per_day_marks_a_day_full(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    settings = (await owner.get("/api/v1/availability/settings")).json()
    assert settings == {"functions_per_day": None, "limits": []}

    await _book(owner, client_id)
    assert (await _check(owner))["days"] == []  # no limit yet: never full

    changed = await owner.put("/api/v1/availability/settings", json={"functions_per_day": 1})
    assert changed.status_code == 200 and changed.json()["functions_per_day"] == 1
    warning = (await _check(owner))["days"]
    assert warning == [{"event_date": DAY, "kind": "full", "limit": 1, "booked": 1, "note": None}]

    # Queries are holds: they don't fill a day.
    await _book(owner, client_id, day="2027-03-15", status="quoted")
    assert (await _check(owner, "2027-03-15"))["days"] == []

    days = (
        await owner.get("/api/v1/availability/days", params={"start": "2027-03-01", "end": "2027-03-31"})
    ).json()
    assert days["functions_per_day"] == 1
    by_day = {d["day"]: d for d in days["days"]}
    assert (by_day[DAY]["booked"], by_day[DAY]["held"], by_day[DAY]["limit"]) == (1, 0, 1)
    assert (by_day["2027-03-15"]["booked"], by_day["2027-03-15"]["held"]) == (0, 1)

    assert (
        await owner.put("/api/v1/availability/settings", json={"functions_per_day": 0})
    ).status_code == 422
    cleared = await owner.put("/api/v1/availability/settings", json={"functions_per_day": None})
    assert cleared.json()["functions_per_day"] is None


async def test_close_or_limit_a_date_warns_but_saves(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    await _book(owner, client_id)

    closed = await owner.put(
        f"/api/v1/availability/limits/{DAY}", json={"max_functions": 0, "note": "Family function"}
    )
    assert closed.status_code == 200
    assert closed.json()["limits"] == [
        {"day": DAY, "max_functions": 0, "note": "Family function", "booked": 1}
    ]
    warning = (await _check(owner))["days"][0]
    assert (warning["kind"], warning["note"]) == ("closed", "Family function")

    # Still only a warning: the booking saves on a closed date.
    await _book(owner, client_id)

    # Take two on that date instead: one more fits, a third doesn't.
    await owner.put(f"/api/v1/availability/limits/{DAY}", json={"max_functions": 3})
    assert (await _check(owner))["days"] == []
    await owner.put(f"/api/v1/availability/limits/{DAY}", json={"max_functions": 2})
    assert (await _check(owner))["days"][0]["kind"] == "full"

    # Editing a booking doesn't count its own functions against the limit.
    mine = await _book(owner, client_id, day="2027-03-20")
    await owner.put("/api/v1/availability/limits/2027-03-20", json={"max_functions": 1})
    own = await owner.post(
        "/api/v1/bookings/availability",
        json={"exclude_order_id": mine["id"], "functions": [{"name": "Wedding", "event_date": "2027-03-20"}]},
    )
    assert own.json()["days"] == []

    removed = await owner.delete(f"/api/v1/availability/limits/{DAY}")
    assert removed.status_code == 204
    left = (await owner.get("/api/v1/availability/settings")).json()["limits"]
    assert [limit["day"] for limit in left] == ["2027-03-20"]

    past = await owner.put("/api/v1/availability/limits/2020-01-01", json={"max_functions": 0})
    assert past.status_code == 422 and past.json()["error"]["code"] == "past_date"


async def test_limits_are_studio_scoped_and_permissioned(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await owner.put(f"/api/v1/availability/limits/{DAY}", json={"max_functions": 0})
    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    assert (await other.get("/api/v1/availability/settings")).json()["limits"] == []
    assert (await other.delete(f"/api/v1/availability/limits/{DAY}")).status_code == 204
    assert len((await owner.get("/api/v1/availability/settings")).json()["limits"]) == 1

    photographer, _ = await add_member(owner, make_client, "p@example.com", "photographer", "Pia")
    assert (await photographer.get("/api/v1/availability/settings")).status_code == 403
    denied = await photographer.put(f"/api/v1/availability/limits/{DAY}", json={"max_functions": 1})
    assert denied.status_code == 403
    manager, _ = await add_member(owner, make_client, "m@example.com", "manager", "Mo")
    assert (
        await manager.put(f"/api/v1/availability/limits/{DAY}", json={"max_functions": 1})
    ).status_code == 200
    assert (
        await manager.put("/api/v1/availability/settings", json={"functions_per_day": 2})
    ).status_code == 200
