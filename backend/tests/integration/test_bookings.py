from tests.conftest import Api, ClientFactory
from tests.helpers import (
    add_member,
    booking_payload,
    create_client_record,
    create_crew,
    owner_with_studio,
)


async def _book(owner: Api, client_id: str, **overrides: object) -> dict:  # type: ignore[type-arg]
    response = await owner.post("/api/v1/bookings", json=booking_payload(client_id, **overrides))
    assert response.status_code == 201, response.text
    return dict(response.json())


async def test_create_booking_with_functions_contacts_and_crew(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    crew_id = await create_crew(owner)
    payload = booking_payload(client_id)
    payload["functions"][1]["crew_ids"] = [crew_id, crew_id]  # duplicates are collapsed
    response = await owner.post("/api/v1/bookings", json=payload)
    assert response.status_code == 201
    booking = response.json()
    assert [f["name"] for f in booking["functions"]] == ["Haldi", "Wedding"]
    assert booking["functions"][1]["crew"][0]["name"] == "Aman Candid"
    assert booking["balance_paise"] == 20000000
    assert booking["contacts"][0]["relation"] == "Bride's brother"
    assert booking["warnings"] == []
    listed = (await owner.get("/api/v1/bookings")).json()
    assert listed["total"] == 1 and listed["items"][0]["function_count"] == 2
    assert listed["items"][0]["first_date"] == "2026-12-10"


async def test_validation_rules(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    too_much = await owner.post("/api/v1/bookings", json=booking_payload(client_id, advance_paise=30000000))
    assert too_much.status_code == 422
    no_functions = await owner.post("/api/v1/bookings", json=booking_payload(client_id, functions=[]))
    assert no_functions.status_code == 422
    three_contacts = await owner.post(
        "/api/v1/bookings",
        json=booking_payload(
            client_id, contacts=[{"name": f"C{i}", "phone": "+919811111111"} for i in range(3)]
        ),
    )
    assert three_contacts.status_code == 422
    bad_times = booking_payload(client_id)
    bad_times["functions"][0]["end_time"] = "09:00"
    assert (await owner.post("/api/v1/bookings", json=bad_times)).status_code == 422


async def test_date_clash_requires_acknowledgement(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    first = await _book(owner, client_id)
    clash = await owner.post(
        "/api/v1/bookings",
        json=booking_payload(
            client_id,
            title="Another wedding",
            functions=[{"name": "Reception", "event_date": "2026-12-12"}],
        ),
    )
    assert clash.status_code == 409
    error = clash.json()["error"]
    assert error["code"] == "booking_clash"
    detail = error["details"]["clashes"][0]
    assert detail["type"] == "date" and detail["other_order_id"] == first["id"]
    assert detail["other_function_name"] == "Wedding"
    accepted = await _book(
        owner,
        client_id,
        title="Another wedding",
        functions=[{"name": "Reception", "event_date": "2026-12-12"}],
        acknowledge_clashes=True,
    )
    assert accepted["warnings"][0]["type"] == "date"


async def test_crew_double_booking_detected(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    crew_id = await create_crew(owner)
    await _book(
        owner,
        client_id,
        functions=[{"name": "Wedding", "event_date": "2026-12-20", "crew_ids": [crew_id]}],
    )
    check = await owner.post(
        "/api/v1/bookings/availability",
        json={"functions": [{"name": "Sangeet", "event_date": "2026-12-20", "crew_ids": [crew_id]}]},
    )
    types = sorted(c["type"] for c in check.json()["clashes"])
    assert types == ["crew", "date"]
    crew_clash = next(c for c in check.json()["clashes"] if c["type"] == "crew")
    assert crew_clash["crew_member_name"] == "Aman Candid"
    free = await owner.post(
        "/api/v1/bookings/availability",
        json={"functions": [{"event_date": "2026-12-21", "crew_ids": [crew_id]}]},
    )
    assert free.json()["clashes"] == []


async def test_cancelled_bookings_do_not_clash(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    first = await _book(owner, client_id)
    cancelled = await owner.patch(f"/api/v1/bookings/{first['id']}", json={"status": "cancelled"})
    assert cancelled.json()["status"] == "cancelled"
    await _book(owner, client_id, title="Rebooked")


async def test_update_booking_and_functions(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    booking = await _book(owner, client_id)
    order_id = booking["id"]
    bad = await owner.patch(f"/api/v1/bookings/{order_id}", json={"title": "x"})
    assert bad.status_code == 422
    added = await owner.post(
        f"/api/v1/bookings/{order_id}/functions",
        json={"name": "Reception", "event_date": "2026-12-13", "venue": "Lawn"},
    )
    assert added.status_code == 201 and len(added.json()["functions"]) == 3
    reception = next(f for f in added.json()["functions"] if f["name"] == "Reception")
    crew_id = await create_crew(owner)
    patched = await owner.patch(
        f"/api/v1/bookings/{order_id}/functions/{reception['id']}",
        json={"venue": "Garden", "crew_ids": [crew_id]},
    )
    updated = next(f for f in patched.json()["functions"] if f["id"] == reception["id"])
    assert updated["venue"] == "Garden" and updated["crew"][0]["id"] == crew_id
    cleared = await owner.patch(
        f"/api/v1/bookings/{order_id}/functions/{reception['id']}", json={"crew_ids": []}
    )
    assert next(f for f in cleared.json()["functions"] if f["id"] == reception["id"])["crew"] == []
    contacts = await owner.put(
        f"/api/v1/bookings/{order_id}/contacts",
        json={"contacts": [{"name": "Meena", "phone": "9822222222", "relation": "Groom's sister"}]},
    )
    assert [c["name"] for c in contacts.json()["contacts"]] == ["Meena"]
    for fn in booking["functions"]:
        await owner.delete(f"/api/v1/bookings/{order_id}/functions/{fn['id']}")
    last = await owner.delete(f"/api/v1/bookings/{order_id}/functions/{reception['id']}")
    assert last.status_code == 409 and last.json()["error"]["code"] == "last_function"


async def test_photographer_sees_only_assigned_work(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    photographer, membership_id = await add_member(
        owner, make_client, "p@example.com", "photographer", "Pooja"
    )
    client_id = await create_client_record(owner)
    payload = booking_payload(client_id)
    payload["functions"][1]["staff_ids"] = [membership_id]
    assigned = await _book(owner, client_id, functions=payload["functions"])
    await _book(
        owner,
        client_id,
        title="Unassigned wedding",
        functions=[{"name": "Wedding", "event_date": "2027-01-05"}],
    )

    listed = (await photographer.get("/api/v1/bookings")).json()
    assert [b["title"] for b in listed["items"]] == ["Priya & Arjun wedding"]
    assert listed["items"][0]["total_amount_paise"] is None
    detail = (await photographer.get(f"/api/v1/bookings/{assigned['id']}")).json()
    assert [f["name"] for f in detail["functions"]] == ["Wedding"]
    assert detail["total_amount_paise"] is None and detail["client"]["phone"] is None
    assert detail["contacts"][0]["phone"] == "+919811111111"  # POCs are visible to the shoot team
    other_id = next(
        b["id"]
        for b in (await owner.get("/api/v1/bookings")).json()["items"]
        if b["title"] == "Unassigned wedding"
    )
    assert (await photographer.get(f"/api/v1/bookings/{other_id}")).status_code == 404
    denied = await photographer.post("/api/v1/bookings", json=booking_payload(client_id))
    assert denied.status_code == 403
    calendar = (
        await photographer.get("/api/v1/calendar", params={"start": "2026-12-01", "end": "2027-01-31"})
    ).json()
    assert [e["function_name"] for e in calendar] == ["Wedding"]
    assert calendar[0]["staff"] == ["Pooja"]


async def test_staff_clash_detected(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    _, membership_id = await add_member(owner, make_client, "p@example.com", "photographer", "Pooja")
    client_id = await create_client_record(owner)
    await _book(
        owner,
        client_id,
        functions=[{"name": "Wedding", "event_date": "2026-12-20", "staff_ids": [membership_id]}],
    )
    check = await owner.post(
        "/api/v1/bookings/availability",
        json={"functions": [{"event_date": "2026-12-20", "staff_ids": [membership_id]}]},
    )
    assert "staff" in {c["type"] for c in check.json()["clashes"]}


async def test_calendar_for_owner(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    await _book(owner, client_id)
    entries = (
        await owner.get("/api/v1/calendar", params={"start": "2026-12-01", "end": "2026-12-31"})
    ).json()
    assert [(e["event_date"], e["function_name"]) for e in entries] == [
        ("2026-12-10", "Haldi"),
        ("2026-12-12", "Wedding"),
    ]
    too_long = await owner.get("/api/v1/calendar", params={"start": "2026-01-01", "end": "2026-12-31"})
    assert too_long.status_code == 422


async def test_bookings_isolated_between_studios(make_client: ClientFactory) -> None:
    first = await owner_with_studio(make_client, "a@example.com", "Studio A")
    second = await owner_with_studio(make_client, "b@example.com", "Studio B")
    client_a = await create_client_record(first)
    crew_a = await create_crew(first)
    booking = await _book(first, client_a)
    assert (await second.get(f"/api/v1/bookings/{booking['id']}")).status_code == 404
    assert (
        await second.patch(f"/api/v1/bookings/{booking['id']}", json={"title": "Hijack"})
    ).status_code == 404
    client_b = await create_client_record(second)
    foreign_crew = booking_payload(client_b)
    foreign_crew["functions"][0]["crew_ids"] = [crew_a]
    response = await second.post("/api/v1/bookings", json=foreign_crew)
    assert response.status_code == 422 and response.json()["error"]["code"] == "invalid_crew"
    foreign_client = await second.post("/api/v1/bookings", json=booking_payload(client_a))
    assert foreign_client.status_code == 422
    # Studio A's booking on the same date doesn't clash for studio B.
    assert (await second.post("/api/v1/bookings", json=booking_payload(client_b))).status_code == 201


async def test_same_day_functions_share_crew_unless_times_overlap(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    aman = (await owner.post("/api/v1/crew", json={"name": "Aman", "role": "Candid"})).json()["id"]

    # Haldi in the morning and Mehendi in the evening, same day, same crew: a normal wedding day.
    ok = await owner.post(
        "/api/v1/bookings",
        json=booking_payload(
            client_id,
            functions=[
                {
                    "name": "Haldi",
                    "event_date": "2026-12-10",
                    "start_time": "09:00",
                    "end_time": "12:00",
                    "crew_ids": [aman],
                },
                {"name": "Mehendi", "event_date": "2026-12-10", "start_time": "17:00", "crew_ids": [aman]},
                {"name": "Sangeet", "event_date": "2026-12-10", "crew_ids": [aman]},  # no time yet
            ],
        ),
    )
    assert ok.status_code == 201, ok.text
    booking = ok.json()

    # Overlapping times on the same day are blocked, whether added or moved there.
    added = await owner.post(
        f"/api/v1/bookings/{booking['id']}/functions",
        json={
            "name": "Puja",
            "event_date": "2026-12-10",
            "start_time": "11:00",
            "end_time": "13:00",
            "crew_ids": [aman],
        },
    )
    assert added.status_code == 422 and added.json()["error"]["code"] == "crew_double_booked"
    assert "Aman is on Haldi at the same time as Puja" in added.json()["error"]["message"]
    mehendi = next(f for f in booking["functions"] if f["name"] == "Mehendi")
    moved = await owner.patch(
        f"/api/v1/bookings/{booking['id']}/functions/{mehendi['id']}", json={"start_time": "09:00"}
    )
    assert moved.status_code == 422 and moved.json()["error"]["code"] == "crew_double_booked"
    # Without the shared crew member the same times are fine.
    other = await owner.post(
        f"/api/v1/bookings/{booking['id']}/functions",
        json={"name": "Puja", "event_date": "2026-12-10", "start_time": "11:00", "end_time": "13:00"},
    )
    assert other.status_code == 201, other.text


async def test_booking_can_start_as_quotation_sent_then_be_booked(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    quoted = await owner.post(
        "/api/v1/bookings", json=booking_payload(client_id, status="quoted", advance_paise=0)
    )
    assert quoted.status_code == 201, quoted.text
    booking = quoted.json()
    assert booking["status"] == "quoted"
    listed = (await owner.get("/api/v1/bookings", params={"status": "quoted"})).json()["items"]
    assert [b["id"] for b in listed] == [booking["id"]]
    booked = await owner.patch(f"/api/v1/bookings/{booking['id']}", json={"status": "confirmed"})
    assert booked.json()["status"] == "confirmed"
    bad = await owner.post("/api/v1/bookings", json=booking_payload(client_id, status="completed"))
    assert bad.status_code == 422


async def test_next_steps_chase_each_open_booking(make_client: ClientFactory) -> None:
    from datetime import date, timedelta

    from tests.helpers import add_member
    from tests.integration.test_media import jpeg, upload

    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    past = (date.today() - timedelta(days=30)).isoformat()
    future = (date.today() + timedelta(days=40)).isoformat()

    query = (
        await owner.post(
            "/api/v1/bookings",
            json=booking_payload(
                client_id,
                title="Query wedding",
                status="quoted",
                advance_paise=0,
                functions=[{"name": "Wedding", "event_date": future}],
            ),
        )
    ).json()
    no_advance = (
        await owner.post(
            "/api/v1/bookings",
            json=booking_payload(
                client_id,
                title="Booked, no advance",
                advance_paise=0,
                functions=[{"name": "Haldi", "event_date": future}],
            ),
        )
    ).json()
    shot = (
        await owner.post(
            "/api/v1/bookings",
            json=booking_payload(
                client_id,
                title="Shot last month",
                functions=[{"name": "Wedding", "event_date": past}],
                acknowledge_clashes=True,
            ),
        )
    ).json()

    steps = {s["order_id"]: s for s in (await owner.get("/api/v1/bookings/next-steps")).json()}
    assert steps[query["id"]]["key"] == "send_quotation" and steps[query["id"]]["tab"] == "quotation"
    assert steps[no_advance["id"]]["key"] == "record_advance"
    assert steps[shot["id"]]["key"] == "upload" and steps[shot["id"]]["late"] is True
    # late steps come first
    assert (await owner.get("/api/v1/bookings/next-steps")).json()[0]["order_id"] == shot["id"]

    # photos uploaded but the gallery isn't shared yet
    folder = (await owner.get(f"/api/v1/media/orders/{shot['id']}/folders")).json()[0]
    await upload(owner, folder["id"], jpeg(), "IMG_1.jpg")
    steps = {s["order_id"]: s for s in (await owner.get("/api/v1/bookings/next-steps")).json()}
    assert steps[shot["id"]]["key"] == "share_gallery"
    await owner.patch(f"/api/v1/galleries/orders/{shot['id']}", json={"pin": "246813", "published": True})
    steps = {s["order_id"]: s for s in (await owner.get("/api/v1/bookings/next-steps")).json()}
    assert steps[shot["id"]]["key"] == "selection"

    # assigned-only staff don't get the studio-wide list
    staff, _ = await add_member(owner, make_client, "p@example.com", "photographer", "P")
    assert (await staff.get("/api/v1/bookings/next-steps")).status_code == 403
