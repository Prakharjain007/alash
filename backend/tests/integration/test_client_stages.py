"""The client list splits clients by their bookings' stage and counts them."""

from tests.conftest import ClientFactory
from tests.helpers import booking_payload, create_client_record, owner_with_studio


async def test_client_list_by_stage(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    booked = await create_client_record(owner, "Priya Sharma")
    asking = await create_client_record(owner, "Kavya Rao")
    await create_client_record(owner, "Neha Jain")  # no bookings yet
    await owner.post("/api/v1/bookings", json=booking_payload(booked))
    query = booking_payload(asking, title="Kavya wedding", status="quoted", advance_paise=0)
    query["functions"] = [{**query["functions"][0], "event_date": "2027-03-01"}]
    await owner.post("/api/v1/bookings", json=query)

    def names(res: dict) -> list[str]:  # type: ignore[type-arg]
        return [c["full_name"] for c in res["items"]]

    everyone = (await owner.get("/api/v1/clients")).json()
    assert {c["full_name"]: (c["booked"], c["queries"]) for c in everyone["items"]} == {
        "Kavya Rao": (0, 1),
        "Neha Jain": (0, 0),
        "Priya Sharma": (1, 0),
    }
    assert names((await owner.get("/api/v1/clients", params={"stage": "booked"})).json()) == ["Priya Sharma"]
    assert names((await owner.get("/api/v1/clients", params={"stage": "query"})).json()) == ["Kavya Rao"]
    assert names((await owner.get("/api/v1/clients", params={"stage": "none"})).json()) == ["Neha Jain"]
    assert names((await owner.get("/api/v1/clients", params={"stage": "cancelled"})).json()) == []
