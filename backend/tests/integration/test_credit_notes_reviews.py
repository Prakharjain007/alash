"""Credit notes and refunds (B6), crew payouts (T10) and family reviews (M3), 2026-12-11."""

from typing import Any

from tests.conftest import Api, ClientFactory
from tests.helpers import (
    booking_payload,
    create_client_record,
    create_crew,
    manual_invoicing,
    owner_with_studio,
)


async def _invoice(owner: Api) -> tuple[dict[str, Any], str]:
    """An intra-state invoice: ₹2,00,000 at 18% plus ₹10,000 at 5%."""
    await manual_invoicing(owner)
    profile = (await owner.get("/api/v1/billing/profiles")).json()[0]
    body = {
        **{k: profile[k] for k in ("name", "invoice_prefix", "receipt_prefix")},
        "state_code": "23",
        "gstin": "23AAAAA0000A1Z5",
        "is_default": True,
    }
    assert (await owner.put(f"/api/v1/billing/profiles/{profile['id']}", json=body)).status_code == 200
    client_id = await create_client_record(owner)
    inv = await owner.post(
        "/api/v1/billing/invoices",
        json={
            "client_id": client_id,
            "issue_date": "2026-11-10",
            "lines": [
                {"description": "Wedding photography", "unit_price_paise": 20_000_000, "gst_rate": 18},
                {"description": "Prints", "unit_price_paise": 1_000_000, "gst_rate": 5},
            ],
        },
    )
    assert inv.status_code == 201, inv.text
    return inv.json(), client_id


async def test_credit_note_lowers_invoice_and_refunds(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    invoice, _ = await _invoice(owner)
    iid = invoice["id"]
    assert invoice["total_paise"] == 24_650_000  # 2,36,000 + 10,500
    pay = await owner.post(
        "/api/v1/billing/payments",
        json={"invoice_id": iid, "amount_paise": 10_000_000, "method": "upi", "paid_on": "2026-11-11"},
    )
    assert pay.status_code == 201, pay.text

    base = f"/api/v1/billing/invoices/{iid}/credit-notes"
    early = await owner.post(
        base, json={"amount_paise": 100, "issue_date": "2026-11-01", "reason": "Too early"}
    )
    assert early.status_code == 422 and early.json()["error"]["code"] == "credit_before_invoice"
    big = await owner.post(
        base, json={"amount_paise": 30_000_000, "issue_date": "2026-11-20", "reason": "Big"}
    )
    assert big.status_code == 422 and big.json()["error"]["code"] == "credit_too_large"
    over_refund = await owner.post(
        base,
        json={
            "amount_paise": 5_000_000,
            "issue_date": "2026-11-20",
            "reason": "Haldi dropped",
            "refund": {"amount_paise": 6_000_000, "method": "upi", "paid_on": "2026-11-20"},
        },
    )
    assert over_refund.status_code == 422 and over_refund.json()["error"]["code"] == "refund_too_large"

    made = await owner.post(
        base,
        json={
            "amount_paise": 5_000_000,
            "issue_date": "2026-11-20",
            "reason": "Haldi dropped",
            "refund": {
                "amount_paise": 2_000_000,
                "method": "upi",
                "paid_on": "2026-11-21",
                "reference": "UTR1",
            },
        },
    )
    assert made.status_code == 201, made.text
    cn = made.json()
    assert cn["number"] == "CN-0001" and cn["total_paise"] == 5_000_000 and cn["refund_paise"] == 2_000_000
    # Split by rate in proportion; intra-state, so CGST and SGST halves, and the parts add up.
    assert cn["igst_paise"] == 0 and abs(cn["cgst_paise"] - cn["sgst_paise"]) <= 1
    assert cn["taxable_paise"] + cn["cgst_paise"] + cn["sgst_paise"] == 5_000_000

    after = (await owner.get(f"/api/v1/billing/invoices/{iid}")).json()
    assert after["credited_paise"] == 5_000_000
    assert after["paid_paise"] == 8_000_000  # 1,00,000 received less the 20,000 refund
    assert after["payment_state"] == "partial"
    assert after["total_paise"] == invoice["total_paise"]  # the invoice itself never changes

    # The refund is a negative payment: no receipt of its own, can't move to another invoice.
    refund = next(
        p
        for p in (await owner.get("/api/v1/billing/payments", params={"invoice_id": iid})).json()["items"]
        if p["credit_note_id"]
    )
    assert refund["amount_paise"] == -2_000_000 and refund["receipt_number"] == "CN-0001-R"
    assert (await owner.get(f"/api/v1/billing/payments/{refund['id']}/receipt")).status_code == 404
    pdf = await owner.get(f"/api/v1/billing/credit-notes/{cn['id']}/pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"

    # Fixed now: no revising or cancelling; more changes are more credit notes.
    revise = await owner.put(
        f"/api/v1/billing/invoices/{iid}",
        json={
            "client_id": after["client_id"],
            "issue_date": "2026-11-10",
            "lines": [{"description": "X", "unit_price_paise": 100}],
        },
    )
    assert revise.status_code == 409 and revise.json()["error"]["code"] == "invoice_has_credit_notes"
    # A payment above what is now owed is refused.
    owed = after["total_paise"] - after["credited_paise"] - after["paid_paise"]
    too_much = await owner.post(
        "/api/v1/billing/payments",
        json={"invoice_id": iid, "amount_paise": owed + 1, "method": "cash", "paid_on": "2026-11-22"},
    )
    assert too_much.status_code == 422

    # Waive what is still owed: settled by payment, the rest credited.
    rest = await owner.post(
        base, json={"amount_paise": owed, "issue_date": "2026-11-25", "reason": "Rest waived"}
    )
    assert rest.status_code == 201 and rest.json()["number"] == "CN-0002"
    final = (await owner.get(f"/api/v1/billing/invoices/{iid}")).json()
    assert final["credited_paise"] + final["paid_paise"] == final["total_paise"]
    assert final["payment_state"] == "paid"
    listed = (await owner.get(base)).json()
    assert [n["number"] for n in listed] == ["CN-0001", "CN-0002"]

    # GST report for November nets both notes off the output tax.
    report = (await owner.get("/api/v1/reports/gst", params={"month": "2026-11"})).json()
    invoice_tax = invoice["cgst_paise"] + invoice["sgst_paise"] + invoice["igst_paise"]
    credit_tax = sum(n["cgst_paise"] + n["sgst_paise"] + n["igst_paise"] for n in listed)
    assert report["credit_notes"] == 2 and report["credit_tax_paise"] == credit_tax
    assert report["output_tax_paise"] == invoice_tax - credit_tax


async def test_credit_note_on_unpaid_invoice_shows_credited(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    invoice, _ = await _invoice(owner)
    made = await owner.post(
        f"/api/v1/billing/invoices/{invoice['id']}/credit-notes",
        json={"full": True, "issue_date": "2026-11-12", "reason": "Booking cancelled"},
    )
    assert made.status_code == 201, made.text
    after = (await owner.get(f"/api/v1/billing/invoices/{invoice['id']}")).json()
    assert after["payment_state"] == "credited"
    cancel = await owner.post(f"/api/v1/billing/invoices/{invoice['id']}/cancel")
    assert cancel.status_code == 409 and cancel.json()["error"]["code"] == "invoice_has_credit_notes"
    again = await owner.post(
        f"/api/v1/billing/invoices/{invoice['id']}/credit-notes",
        json={"full": True, "issue_date": "2026-11-12", "reason": "Again"},
    )
    assert again.status_code == 422
    # Other studios can't see it.
    other = await owner_with_studio(make_client, "b@example.com", "Studio B")
    note = made.json()["id"]
    assert (await other.get(f"/api/v1/billing/credit-notes/{note}/pdf")).status_code in (403, 404)


async def test_crew_payout_lowers_what_is_owed(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    crew_id = await create_crew(owner)
    client_id = await create_client_record(owner)
    payload = booking_payload(client_id)
    payload["functions"][0]["crew_ids"] = [crew_id]
    assert (await owner.post("/api/v1/bookings", json=payload)).status_code == 201
    period = {"start": "2026-12-01", "end": "2026-12-31"}
    row = (await owner.get("/api/v1/reports/crew", params=period)).json()["rows"][0]
    owed = row["owed_paise"]
    pay = await owner.post(
        "/api/v1/billing/expenses",
        json={
            "category": "crew",
            "crew_member_id": crew_id,
            "amount_paise": max(owed, 100),
            "spent_on": "2026-12-15",
            "method": "upi",
        },
    )
    assert pay.status_code == 201, pay.text
    row = (await owner.get("/api/v1/reports/crew", params=period)).json()["rows"][0]
    assert row["paid_paise"] == max(owed, 100) and row["owed_paise"] == owed - max(owed, 100)


async def _tracking_link(owner: Api) -> tuple[dict[str, Any], str]:
    client_id = await create_client_record(owner, "Review Family")
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    share = await owner.post(
        "/api/v1/billing/shares", json={"document_type": "order", "document_id": booking["id"]}
    )
    assert share.status_code in (200, 201), share.text
    return booking, share.json()["url"].rsplit("/", 1)[1]


async def test_family_review_after_delivery(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    booking, token = await _tracking_link(owner)
    anon = await make_client()
    review = {"name": "Priya Sharma", "rating": 5, "text": "Lovely photos, thank you!"}

    early = await anon.post(f"/api/v1/share/{token}/review", json=review)
    assert early.status_code == 409 and early.json()["error"]["code"] == "not_delivered"
    info = (await anon.get(f"/api/v1/share/{token}/info")).json()["tracking"]
    assert info["can_review"] is False and info["my_review"] is None

    d = await owner.post(
        f"/api/v1/bookings/{booking['id']}/deliverables",
        json={"name": "Album", "status": "delivered", "client_visible": True},
    )
    assert d.status_code == 201, d.text

    sent = await anon.post(f"/api/v1/share/{token}/review", json=review)
    assert sent.status_code == 200, sent.text
    tracking = sent.json()["tracking"]
    assert tracking["can_review"] is True and tracking["my_review"]["status"] == "pending"
    changed = await anon.post(f"/api/v1/share/{token}/review", json={**review, "rating": 4})
    assert changed.json()["tracking"]["my_review"]["rating"] == 4

    listed = (await owner.get("/api/v1/profile/reviews")).json()
    assert [(r["name"], r["status"]) for r in listed] == [("Priya Sharma", "pending")]
    other = await owner_with_studio(make_client, "b@example.com", "Studio B")
    assert (await other.get("/api/v1/profile/reviews")).json() == []
    assert (await other.post(f"/api/v1/profile/reviews/{booking['id']}/approve")).status_code == 404

    ok = await owner.post(f"/api/v1/profile/reviews/{booking['id']}/approve")
    assert ok.status_code == 200 and ok.json()["status"] == "approved"
    page = (await owner.get("/api/v1/profile")).json()
    assert page["reviews"][0] == {
        "name": "Priya Sharma",
        "event": booking["title"],
        "text": "Lovely photos, thank you!",
        "rating": 4,
    }
    closed = await anon.post(f"/api/v1/share/{token}/review", json=review)
    assert closed.status_code == 409 and closed.json()["error"]["code"] == "review_closed"
