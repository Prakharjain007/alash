"""Payment plans, the family's "I've paid" and the wedding tracking link (owner decision 2026-12-06)."""

import uuid
from typing import Any

from tests.conftest import ClientFactory
from tests.helpers import booking_payload, create_client_record, owner_with_studio
from tests.integration.test_wave1 import _upload


async def _booking_link(make_client: ClientFactory) -> tuple[Any, dict[str, Any], str]:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner, "Tracker Family")
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    share = await owner.post(
        "/api/v1/billing/shares", json={"document_type": "order", "document_id": booking["id"]}
    )
    assert share.status_code in (200, 201), share.text
    url = share.json()["url"]
    assert "/q/" in url  # a booking link opens the tracker page, not a bare PDF
    return owner, booking, url.rsplit("/", 1)[1]


async def test_plan_fills_in_due_order_and_family_reports_payment(make_client: ClientFactory) -> None:
    owner, booking, token = await _booking_link(make_client)
    base = f"/api/v1/billing/orders/{booking['id']}/payment-plan"
    too_much = await owner.put(
        base, json={"items": [{"label": "All", "due_on": "2026-12-01", "amount_paise": 99_000_000}]}
    )
    assert too_much.status_code == 422 and too_much.json()["error"]["code"] == "plan_exceeds_total"
    plan = await owner.put(
        base,
        json={
            "items": [
                {"label": "Advance", "due_on": "2026-01-01", "amount_paise": 5_000_000},
                {"label": "Before the wedding", "due_on": "2026-12-05", "amount_paise": 10_000_000},
                {"label": "On delivery", "due_on": None, "amount_paise": 10_000_000},
            ]
        },
    )
    assert plan.status_code == 200, plan.text
    items = plan.json()["items"]
    # The ₹50,000 advance taken at booking fills the first instalment.
    assert items[0]["status"] == "paid"
    assert plan.json()["planned_paise"] == plan.json()["total_paise"] == 25_000_000

    anon = await make_client()
    info = (await anon.get(f"/api/v1/share/{token}/info")).json()
    tracking = info["tracking"]
    assert tracking["title"] == booking["title"] and tracking["balance_paise"] == 20_000_000
    assert [f["name"] for f in tracking["functions"]] == ["Haldi", "Wedding"]
    assert {d["kind"] for d in tracking["documents"]} >= {"booking", "receipt"}
    assert len(tracking["plan"]) == 3

    # Each listed document opens through the family's link.
    for doc in tracking["documents"]:
        path = doc["url"].split("/api/v1", 1)[1]
        res = await anon.get(f"/api/v1{path}")
        assert res.status_code == 200 and res.content.startswith(b"%PDF-"), (doc["kind"], res.text[:200])
    # Another booking's receipt never opens through this link.
    bad = await anon.get(f"/api/v1/share/{token}/files/receipt/{uuid.uuid4()}")
    assert bad.status_code == 404

    report = {
        "submission_key": str(uuid.uuid4()),
        "plan_item_id": items[1]["id"],
        "name": "Anita Sharma",
        "amount_paise": 10_000_000,
        "paid_on": "2026-12-04",
        "method": "upi",
        "reference": "UTR123456",
    }
    no_proof = await anon.post(f"/api/v1/share/{token}/paid", json={**report, "reference": None})
    assert no_proof.status_code == 422
    sent = await anon.post(f"/api/v1/share/{token}/paid", json=report)
    assert sent.status_code == 200, sent.text
    assert sent.json()["tracking"]["reports"][0]["status"] == "pending"
    again = await anon.post(f"/api/v1/share/{token}/paid", json=report)  # same submission: no duplicate
    assert again.status_code == 200
    over = await anon.post(
        f"/api/v1/share/{token}/paid",
        json={**report, "submission_key": str(uuid.uuid4()), "amount_paise": 15_000_000},
    )
    assert over.status_code == 409 and over.json()["error"]["code"] == "report_exceeds_due"

    pending = (await owner.get(base)).json()["reports"]
    assert len(pending) == 1 and pending[0]["plan_label"] == "Before the wedding"
    approved = await owner.post(
        f"/api/v1/billing/orders/{booking['id']}/payment-reports/{pending[0]['id']}",
        json={"decision": "approve"},
    )
    assert approved.status_code == 200, approved.text
    body = approved.json()
    assert body["received_paise"] == 15_000_000
    assert [i["status"] for i in body["items"]][:2] == ["paid", "paid"]
    assert body["reports"][0]["status"] == "approved" and body["reports"][0]["payment_id"]
    twice = await owner.post(
        f"/api/v1/billing/orders/{booking['id']}/payment-reports/{pending[0]['id']}",
        json={"decision": "decline"},
    )
    assert twice.status_code == 409


async def test_quotation_link_tracks_only_booked_weddings(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner, "Query Family")
    anon = await make_client()
    for status, tracked in (("quoted", False), ("confirmed", True)):
        payload = booking_payload(client_id, status=status)
        if status == "quoted":
            payload.pop("advance_paise")
        booking = (await owner.post("/api/v1/bookings", json=payload)).json()
        key = await _upload(owner, b"%PDF-1.7 our quotation", "application/pdf")
        quote = (
            await owner.post(
                "/api/v1/billing/quotations",
                json={"client_id": client_id, "order_id": booking["id"], "title": "Quote", "key": key},
            )
        ).json()
        share = await owner.post(
            "/api/v1/billing/shares", json={"document_type": "quotation", "document_id": quote["id"]}
        )
        assert share.status_code in (200, 201), share.text
        token = share.json()["url"].rsplit("/", 1)[1]
        info = (await anon.get(f"/api/v1/share/{token}/info")).json()
        assert (info["tracking"] is not None) is tracked, (status, booking.get("status"))
        if not tracked:
            refused = await anon.post(
                f"/api/v1/share/{token}/paid",
                json={
                    "submission_key": str(uuid.uuid4()),
                    "name": "Someone",
                    "amount_paise": 100,
                    "paid_on": "2026-12-04",
                    "method": "cash",
                },
            )
            assert refused.status_code == 404


async def test_plan_needs_billing_rights(make_client: ClientFactory) -> None:
    _, booking, _ = await _booking_link(make_client)
    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    res = await other.get(f"/api/v1/billing/orders/{booking['id']}/payment-plan")
    assert res.status_code == 404


async def test_report_approval_never_double_counts(make_client: ClientFactory) -> None:
    owner, booking, token = await _booking_link(make_client)
    anon = await make_client()
    report = {
        "submission_key": str(uuid.uuid4()),
        "name": "Anita Sharma",
        "amount_paise": 20_000_000,
        "paid_on": "2026-12-04",
        "method": "cash",
    }
    future = await anon.post(f"/api/v1/share/{token}/paid", json={**report, "paid_on": "2099-01-01"})
    assert future.status_code == 422 and future.json()["error"]["code"] == "future_date"
    assert (await anon.post(f"/api/v1/share/{token}/paid", json=report)).status_code == 200

    # The studio records the same cash itself before seeing the report…
    paid = await owner.post(
        "/api/v1/billing/payments",
        json={
            "order_id": booking["id"],
            "amount_paise": 20_000_000,
            "method": "cash",
            "paid_on": "2026-12-04",
        },
    )
    assert paid.status_code == 201, paid.text
    # …so approving the report would count it twice: refused, and declining still works.
    base = f"/api/v1/billing/orders/{booking['id']}"
    pending = (await owner.get(f"{base}/payment-plan")).json()["reports"][0]
    approve = await owner.post(f"{base}/payment-reports/{pending['id']}", json={"decision": "approve"})
    assert approve.status_code == 409 and approve.json()["error"]["code"] == "report_exceeds_due"
    decline = await owner.post(f"{base}/payment-reports/{pending['id']}", json={"decision": "decline"})
    assert decline.status_code == 200 and decline.json()["received_paise"] == 25_000_000
