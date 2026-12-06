"""Booking numbers, couple names, venue map links, crew fee and brief, missing-detail hints,
the crew filter and the totals strip."""

from typing import Any

from tests.conftest import Api, ClientFactory
from tests.helpers import (
    add_member,
    booking_payload,
    create_client_record,
    create_crew,
    manual_invoicing,
    owner_with_studio,
)


async def _book(owner: Api, client_id: str, **overrides: Any) -> dict[str, Any]:
    response = await owner.post("/api/v1/bookings", json=booking_payload(client_id, **overrides))
    assert response.status_code == 201, response.text
    return dict(response.json())


def _one_function(name: str, day: str, **extra: Any) -> list[dict[str, Any]]:
    return [{"name": name, "event_date": day, "venue": "Taj Palace", **extra}]


async def test_bookings_are_numbered_per_studio(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    first = await _book(owner, client_id, functions=_one_function("Wedding", "2027-01-10"))
    second = await _book(owner, client_id, functions=_one_function("Wedding", "2027-02-10"))
    assert (first["number"], second["number"]) == ("BK-0001", "BK-0002")

    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    other_client = await create_client_record(other)
    theirs = await _book(other, other_client, functions=_one_function("Wedding", "2027-01-10"))
    assert theirs["number"] == "BK-0001"  # each studio counts on its own

    listed = (await owner.get("/api/v1/bookings", params={"q": "BK-0002"})).json()
    assert [b["number"] for b in listed["items"]] == ["BK-0002"]
    assert (await other.get("/api/v1/bookings", params={"q": "BK-0002"})).json()["total"] == 0


async def test_numbering_prefix_and_counter(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    numbering = (await owner.get("/api/v1/bookings/numbering")).json()
    assert numbering == {"prefix": "BK-", "next_number": 1, "preview": "BK-0001"}
    await _book(owner, client_id, functions=_one_function("Wedding", "2027-01-10"))

    changed = await owner.put("/api/v1/bookings/numbering", json={"prefix": "LL/", "next_number": 42})
    assert changed.status_code == 200 and changed.json()["preview"] == "LL/0042"
    booked = await _book(owner, client_id, functions=_one_function("Wedding", "2027-02-10"))
    assert booked["number"] == "LL/0042"

    # Going back to a number already used skips past it instead of repeating it.
    await owner.put("/api/v1/bookings/numbering", json={"prefix": "BK-", "next_number": 1})
    again = await _book(owner, client_id, functions=_one_function("Wedding", "2027-03-10"))
    assert again["number"] == "BK-0002"

    bad = await owner.put("/api/v1/bookings/numbering", json={"prefix": "BK 1"})
    assert bad.status_code == 422
    assert (await owner.put("/api/v1/bookings/numbering", json={"next_number": 0})).status_code == 422


async def test_only_managers_change_numbering(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    photographer, _ = await add_member(owner, make_client, "p@example.com", "photographer", "Pia")
    denied = await photographer.put("/api/v1/bookings/numbering", json={"prefix": "X-"})
    assert denied.status_code == 403


async def test_couple_names_fill_an_empty_title(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    payload = booking_payload(client_id, bride_name="Priya Sharma", groom_name="Arjun Mehta")
    del payload["title"]
    created = await owner.post("/api/v1/bookings", json=payload)
    assert created.status_code == 201, created.text
    booking = created.json()
    assert (booking["title"], booking["bride_name"], booking["groom_name"]) == (
        "Priya & Arjun wedding",
        "Priya Sharma",
        "Arjun Mehta",
    )
    no_title = booking_payload(client_id)
    del no_title["title"]
    assert (await owner.post("/api/v1/bookings", json=no_title)).status_code == 422

    updated = await owner.patch(f"/api/v1/bookings/{booking['id']}", json={"groom_name": None})
    assert updated.json()["groom_name"] is None
    assert updated.json()["title"] == "Priya & Arjun wedding"  # a set title is never rewritten
    found = (await owner.get("/api/v1/bookings", params={"q": "Priya Sharma"})).json()
    assert found["total"] == 1


async def test_venue_map_link_must_be_http(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    bad = booking_payload(
        client_id, functions=_one_function("Wedding", "2027-01-10", map_url="javascript:alert(1)")
    )
    response = await owner.post("/api/v1/bookings", json=bad)
    assert response.status_code == 422
    no_host = booking_payload(client_id, functions=_one_function("Wedding", "2027-01-10", map_url="https://"))
    assert (await owner.post("/api/v1/bookings", json=no_host)).status_code == 422

    link = "https://maps.app.goo.gl/abc123"
    booking = await _book(owner, client_id, functions=_one_function("Wedding", "2027-01-10", map_url=link))
    fn = booking["functions"][0]
    assert fn["map_url"] == link
    path = f"/api/v1/bookings/{booking['id']}/functions/{fn['id']}"
    assert (await owner.patch(path, json={"map_url": "ftp://x.org"})).status_code == 422
    cleared = await owner.patch(path, json={"map_url": None})
    assert cleared.json()["functions"][0]["map_url"] is None


async def test_crew_fee_defaults_to_rate_and_brief_is_kept(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    aman = await create_crew(owner)  # daily rate 800000
    ravi = await create_crew(owner, "Ravi Drone", "Drone")
    booking = await _book(
        owner,
        client_id,
        functions=_one_function(
            "Wedding",
            "2027-01-10",
            crew_ids=[aman],
            crew_details=[{"crew_member_id": ravi, "fee_paise": 500000, "brief": "Entry shots"}],
        ),
    )
    crew = {c["name"]: c for c in booking["functions"][0]["crew"]}
    assert crew["Aman Candid"]["fee_paise"] == 800000 and crew["Aman Candid"]["brief"] is None
    assert crew["Ravi Drone"]["fee_paise"] == 500000 and crew["Ravi Drone"]["brief"] == "Entry shots"

    fn_id = booking["functions"][0]["id"]
    one = f"/api/v1/bookings/{booking['id']}/functions/{fn_id}/crew/{aman}"
    changed = await owner.patch(one, json={"fee_paise": 900000, "brief": "Bride's side, candid"})
    assert changed.status_code == 200
    crew = {c["name"]: c for c in changed.json()["functions"][0]["crew"]}
    assert crew["Aman Candid"]["fee_paise"] == 900000
    assert crew["Aman Candid"]["brief"] == "Bride's side, candid"

    # Re-saving the function's crew keeps each person's fee and brief.
    path = f"/api/v1/bookings/{booking['id']}/functions/{fn_id}"
    resaved = await owner.patch(path, json={"crew_ids": [aman, ravi], "venue": "Leela"})
    crew = {c["name"]: c for c in resaved.json()["functions"][0]["crew"]}
    assert crew["Aman Candid"]["fee_paise"] == 900000 and crew["Ravi Drone"]["brief"] == "Entry shots"
    # Details for one member update just that member; an explicit null fee clears it.
    edited = await owner.patch(
        path, json={"crew_details": [{"crew_member_id": ravi, "fee_paise": None, "brief": "Drone only"}]}
    )
    crew = {c["name"]: c for c in edited.json()["functions"][0]["crew"]}
    assert crew["Ravi Drone"]["fee_paise"] is None and crew["Ravi Drone"]["brief"] == "Drone only"
    assert crew["Aman Candid"]["fee_paise"] == 900000

    missing = f"/api/v1/bookings/{booking['id']}/functions/{fn_id}/crew/{fn_id}"
    assert (await owner.patch(missing, json={"brief": "x"})).status_code == 404


async def test_crew_fees_hidden_without_finance_access(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    photographer, membership_id = await add_member(owner, make_client, "p@example.com", "photographer", "Pia")
    client_id = await create_client_record(owner)
    aman = await create_crew(owner)
    booking = await _book(
        owner,
        client_id,
        functions=_one_function(
            "Wedding",
            "2027-01-10",
            staff_ids=[membership_id],
            crew_details=[{"crew_member_id": aman, "brief": "Stage left"}],
        ),
    )
    seen = (await photographer.get(f"/api/v1/bookings/{booking['id']}")).json()
    crew = seen["functions"][0]["crew"][0]
    assert crew["fee_paise"] is None and crew["brief"] == "Stage left"
    assert seen["missing"] == []  # staff see only their functions, so no hints about the rest
    fn_id = booking["functions"][0]["id"]
    denied = await photographer.patch(
        f"/api/v1/bookings/{booking['id']}/functions/{fn_id}/crew/{aman}", json={"fee_paise": 1}
    )
    assert denied.status_code == 403
    totals = (await photographer.get("/api/v1/bookings/totals")).json()
    assert totals == {"count": 1, "total_amount_paise": None, "received_paise": None, "balance_paise": None}


async def test_crew_assignment_is_studio_scoped(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    aman = await create_crew(owner)
    booking = await _book(owner, client_id, functions=_one_function("Wedding", "2027-01-10", crew_ids=[aman]))
    fn_id = booking["functions"][0]["id"]
    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    path = f"/api/v1/bookings/{booking['id']}/functions/{fn_id}/crew/{aman}"
    assert (await other.patch(path, json={"brief": "hijack"})).status_code == 404
    other_crew = await create_crew(other, "Their Crew")
    foreign = booking_payload(
        client_id,
        functions=_one_function("Wedding", "2027-02-10", crew_details=[{"crew_member_id": other_crew}]),
    )
    assert (await owner.post("/api/v1/bookings", json=foreign)).status_code == 422


async def test_missing_details_hint_but_never_block(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await owner.patch("/api/v1/studios/current", json={"solo_mode": False})
    client_id = await create_client_record(owner)
    aman = await create_crew(owner)
    booking = await _book(
        owner,
        client_id,
        status="quoted",
        advance_paise=0,
        contacts=[],
        functions=[
            {"name": "Haldi"},
            {"name": "Sangeet"},
            {"name": "Wedding", "event_date": "2027-01-10", "venue": "Taj", "crew_ids": [aman]},
        ],
    )
    hints = {h["key"]: h["message"] for h in booking["missing"]}
    assert hints == {
        "no_date": "2 functions have no date",
        "no_venue": "No venue for Haldi, Sangeet",
        "no_crew": "No crew on Haldi, Sangeet",
        "no_contact": "No point of contact for the day",
    }
    cancelled = await owner.patch(f"/api/v1/bookings/{booking['id']}", json={"status": "declined"})
    assert cancelled.json()["missing"] == []


async def test_solo_studio_gets_no_crew_hint(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await owner.patch("/api/v1/studios/current", json={"solo_mode": True})
    client_id = await create_client_record(owner)
    booking = await _book(owner, client_id, functions=_one_function("Wedding", "2027-01-10"))
    assert [h["key"] for h in booking["missing"]] == []


async def test_crew_filter_and_totals(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    rahul = await create_crew(owner, "Rahul Video", "Video")
    aman = await create_crew(owner)
    december = await _book(
        owner, client_id, total_amount_paise=20000000, advance_paise=5000000,
        functions=_one_function("Wedding", "2026-12-20", crew_ids=[rahul]),
    )  # fmt: skip
    await _book(
        owner, client_id, total_amount_paise=10000000, advance_paise=0,
        functions=_one_function("Reception", "2027-01-15", crew_ids=[rahul, aman]),
    )  # fmt: skip
    dropped = await _book(
        owner, client_id, total_amount_paise=7000000, advance_paise=0,
        functions=_one_function("Engagement", "2027-01-20", crew_ids=[aman]),
    )  # fmt: skip
    await owner.patch(f"/api/v1/bookings/{dropped['id']}", json={"status": "cancelled"})

    rahuls = (await owner.get("/api/v1/bookings", params={"crew_id": rahul})).json()
    assert rahuls["total"] == 2
    in_december = await owner.get(
        "/api/v1/bookings", params={"crew_id": rahul, "date_from": "2026-12-01", "date_to": "2026-12-31"}
    )
    assert [b["id"] for b in in_december.json()["items"]] == [december["id"]]

    totals = (await owner.get("/api/v1/bookings/totals")).json()
    # The cancelled booking counts but its value doesn't.
    assert totals == {
        "count": 3,
        "total_amount_paise": 30000000,
        "received_paise": 5000000,
        "balance_paise": 25000000,
    }
    only_rahul = (await owner.get("/api/v1/bookings/totals", params={"crew_id": rahul})).json()
    assert only_rahul["count"] == 2 and only_rahul["total_amount_paise"] == 30000000
    cancelled = (await owner.get("/api/v1/bookings/totals", params={"status": "cancelled"})).json()
    assert cancelled["count"] == 1 and cancelled["total_amount_paise"] == 7000000

    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    assert (await other.get("/api/v1/bookings/totals")).json()["count"] == 0
    assert (await other.get("/api/v1/bookings", params={"crew_id": rahul})).json()["total"] == 0


async def test_overdue_comes_from_issued_invoices_past_due(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await manual_invoicing(owner)
    profile = (await owner.get("/api/v1/billing/profiles")).json()[0]
    state = {**{k: profile[k] for k in ("name", "invoice_prefix", "receipt_prefix")}, "state_code": "23"}
    assert (await owner.put(f"/api/v1/billing/profiles/{profile['id']}", json=state)).status_code == 200
    photographer, membership_id = await add_member(owner, make_client, "p@example.com", "photographer", "Pia")
    client_id = await create_client_record(owner)
    booking = await _book(
        owner, client_id, functions=_one_function("Wedding", "2027-01-10", staff_ids=[membership_id])
    )
    url = f"/api/v1/bookings/{booking['id']}"
    fresh = (await owner.get(url)).json()
    assert fresh["overdue_paise"] == 0 and fresh["overdue_since"] is None
    assert "address" in fresh["client"] and "city" in fresh["client"]

    async def invoice(issue: str, due: str) -> dict[str, Any]:
        res = await owner.post(
            "/api/v1/billing/invoices",
            json={
                "client_id": client_id,
                "order_id": booking["id"],
                "issue_date": issue,
                "due_date": due,
                "lines": [{"description": "Wedding photography", "unit_price_paise": 1000000}],
            },
        )
        assert res.status_code == 201, res.text
        return dict(res.json())

    late = await invoice("2026-01-01", "2026-01-15")
    await invoice("2026-01-01", "2099-01-15")  # not due yet
    paid = await owner.post(
        "/api/v1/billing/payments",
        json={"invoice_id": late["id"], "amount_paise": 100000, "method": "upi", "paid_on": "2026-01-10"},
    )
    assert paid.status_code == 201, paid.text
    seen = (await owner.get(url)).json()
    assert seen["overdue_paise"] == late["total_paise"] - 100000
    assert seen["overdue_since"] == "2026-01-15"
    assert seen["overdue_paise"] <= seen["balance_paise"]

    hidden = (await photographer.get(url)).json()
    assert hidden["overdue_paise"] is None and hidden["overdue_since"] is None
