from tests.conftest import ClientFactory
from tests.helpers import (
    add_member,
    booking_payload,
    create_client_record,
    create_crew,
    owner_with_studio,
)


async def test_client_crud_search_and_pagination(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    for name in ("Priya Sharma", "Anita Verma", "Priya Verma")  # orders the same in every collation:
        await create_client_record(owner, name)
    page = (await owner.get("/api/v1/clients", params={"q": "priya", "limit": 1})).json()
    assert page["total"] == 2 and len(page["items"]) == 1 and page["items"][0]["full_name"] == "Priya Sharma"
    client_id = page["items"][0]["id"]
    updated = await owner.patch(f"/api/v1/clients/{client_id}", json={"city": "Jaipur"})
    assert updated.json()["city"] == "Jaipur"
    assert (await owner.delete(f"/api/v1/clients/{client_id}")).status_code == 204
    assert (await owner.get(f"/api/v1/clients/{client_id}")).status_code == 404


async def test_search_escapes_wildcards(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await create_client_record(owner, "Normal Name")
    assert (await owner.get("/api/v1/clients", params={"q": "%"})).json()["total"] == 0


async def test_client_with_booking_cannot_be_deleted(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    assert (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).status_code == 201
    response = await owner.delete(f"/api/v1/clients/{client_id}")
    assert response.status_code == 409


async def test_clients_are_isolated_per_studio(make_client: ClientFactory) -> None:
    first = await owner_with_studio(make_client, "a@example.com", "Studio A")
    second = await owner_with_studio(make_client, "b@example.com", "Studio B")
    client_id = await create_client_record(first)
    assert (await second.get(f"/api/v1/clients/{client_id}")).status_code == 404
    assert (await second.patch(f"/api/v1/clients/{client_id}", json={"city": "X"})).status_code == 404
    assert (await second.get("/api/v1/clients")).json()["total"] == 0


async def test_photographer_cannot_read_clients(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    photographer, _ = await add_member(owner, make_client, "p@example.com", "photographer", "P")
    assert (await photographer.get("/api/v1/clients")).status_code == 403


async def test_crew_crud_and_rate_visibility(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    crew_id = await create_crew(owner)
    listed = (await owner.get("/api/v1/crew")).json()
    assert listed[0]["daily_rate_paise"] == 800000
    photographer, _ = await add_member(owner, make_client, "p@example.com", "photographer", "P")
    seen = (await photographer.get("/api/v1/crew")).json()
    assert seen[0]["name"] == "Aman Candid" and seen[0]["daily_rate_paise"] is None
    assert (await photographer.post("/api/v1/crew", json={"name": "X", "role": "Y"})).status_code == 403
    await owner.patch(f"/api/v1/crew/{crew_id}", json={"is_active": False})
    assert (await owner.get("/api/v1/crew")).json() == []
    assert len((await owner.get("/api/v1/crew", params={"include_inactive": True})).json()) == 1
    assert (await owner.delete(f"/api/v1/crew/{crew_id}")).status_code == 204


async def test_crew_in_use_cannot_be_deleted(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    crew_id = await create_crew(owner)
    client_id = await create_client_record(owner)
    payload = booking_payload(client_id)
    payload["functions"][0]["crew_ids"] = [crew_id]
    assert (await owner.post("/api/v1/bookings", json=payload)).status_code == 201
    response = await owner.delete(f"/api/v1/crew/{crew_id}")
    assert response.status_code == 409 and response.json()["error"]["code"] == "crew_in_use"
