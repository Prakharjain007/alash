from datetime import UTC, datetime

from sqlalchemy import update

from app.database.session import session_factory
from app.features.gallery.models import Gallery
from tests.conftest import ClientFactory
from tests.helpers import (
    add_member,
    booking_payload,
    create_client_record,
    manual_invoicing,
    owner_with_studio,
)

RANGE = {"start": "2026-12-01", "end": "2026-12-31"}


async def _setup(owner) -> dict:  # type: ignore[no-untyped-def]
    await manual_invoicing(owner)
    profile = (await owner.get("/api/v1/billing/profiles")).json()[0]
    body = {
        **{k: profile[k] for k in ("name", "invoice_prefix", "receipt_prefix")},
        "state_code": "23",
        "is_default": True,
    }
    assert (await owner.put(f"/api/v1/billing/profiles/{profile['id']}", json=body)).status_code == 200
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    invoice = (
        await owner.post(
            "/api/v1/billing/invoices",
            json={
                "client_id": client_id,
                "order_id": booking["id"],
                "issue_date": "2026-11-10",
                "due_date": "2026-12-05",
                "lines": [{"description": "Wedding photography", "unit_price_paise": 1000000}],
            },
        )
    ).json()
    paid_off = (
        await owner.post(
            "/api/v1/billing/invoices",
            json={
                "client_id": client_id,
                "issue_date": "2026-11-10",
                "due_date": "2026-12-06",
                "lines": [{"description": "Album", "unit_price_paise": 100000}],
            },
        )
    ).json()
    paid = await owner.post(
        "/api/v1/billing/payments",
        json={
            "invoice_id": paid_off["id"],
            "amount_paise": paid_off["total_paise"],
            "method": "upi",
            "paid_on": "2026-11-11",
        },
    )
    assert paid.status_code == 201, paid.text
    task = await owner.post(
        "/api/v1/tasks",
        # 20:00 UTC on the 9th is 01:30 on the 10th in India: the studio's day is used.
        json={"title": "Call the family", "order_id": booking["id"], "due_at": "2026-12-09T20:00:00Z"},
    )
    assert task.status_code == 201, task.text
    await owner.get(f"/api/v1/galleries/orders/{booking['id']}")
    async with session_factory()() as db:
        await db.execute(
            update(Gallery)
            .where(Gallery.order_id == booking["id"])
            .values(
                published=True,
                selection_deadline=datetime(2026, 12, 20, 12, tzinfo=UTC),
                expires_at=datetime(2026, 12, 28, 12, tzinfo=UTC),
            )
        )
        await db.commit()
    return {"booking": booking, "invoice": invoice}


async def test_layers_for_owner(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    made = await _setup(owner)
    res = await owner.get("/api/v1/calendar/layers", params=RANGE)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["kinds"] == ["payments", "tasks", "selection", "expiry"]
    by_kind = {i["kind"]: i for i in body["items"]}
    assert len(body["items"]) == 4  # the paid invoice is not due
    pay = by_kind["payments"]
    assert pay["day"] == "2026-12-05" and pay["invoice_id"] == made["invoice"]["id"]
    assert pay["amount_paise"] == made["invoice"]["total_paise"]
    assert by_kind["tasks"]["day"] == "2026-12-10" and by_kind["tasks"]["title"] == "Call the family"
    assert by_kind["selection"]["day"] == "2026-12-20"
    assert by_kind["expiry"]["day"] == "2026-12-28"
    assert [i["day"] for i in body["items"]] == sorted(i["day"] for i in body["items"])

    only = (await owner.get("/api/v1/calendar/layers", params={**RANGE, "kinds": ["tasks"]})).json()
    assert [i["kind"] for i in only["items"]] == ["tasks"]
    too_long = await owner.get("/api/v1/calendar/layers", params={"start": "2026-01-01", "end": "2026-12-31"})
    assert too_long.status_code == 422 and too_long.json()["error"]["code"] == "invalid_range"


async def test_layers_permissions_and_isolation(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await _setup(owner)
    staff, _ = await add_member(owner, make_client, "photo@example.com", "photographer", "Aman Photo")
    seen = (await staff.get("/api/v1/calendar/layers", params=RANGE)).json()
    assert seen["kinds"] == [] and seen["items"] == []  # no billing, tasks or gallery access
    asked = (await staff.get("/api/v1/calendar/layers", params={**RANGE, "kinds": ["payments"]})).json()
    assert asked["items"] == []

    # Billing passcode locked: payments disappear until unlocked.
    assert (await owner.put("/api/v1/billing/lock/passcode", json={"passcode": "4321"})).status_code == 200
    await owner.post("/api/v1/billing/lock/lock")
    locked = (await owner.get("/api/v1/calendar/layers", params=RANGE)).json()
    assert "payments" not in locked["kinds"]
    assert all(i["kind"] != "payments" for i in locked["items"])

    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    assert (await other.get("/api/v1/calendar/layers", params=RANGE)).json()["items"] == []
