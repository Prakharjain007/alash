"""Receivables ageing (B9), the year view (R5) and expense categories, overheads and the studio P&L (R6)."""

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from tests.conftest import ClientFactory
from tests.helpers import add_member, booking_payload, manual_invoicing, owner_with_studio, register

# Reports count days in the studio's own zone (test studios are in India), not the server's:
# CI runs in UTC, a day behind India after 18:30 UTC.
TODAY = datetime.now(ZoneInfo("Asia/Kolkata")).date()


def _day(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


def _functions(offset: int) -> list[dict[str, Any]]:
    return [{"name": "Wedding", "event_date": _day(offset), "start_time": "19:00", "venue": "Taj Palace"}]


async def _client(owner: Any, name: str, source: str | None = None) -> str:
    body: dict[str, Any] = {"full_name": name, "phone": "9812345678"}
    if source:
        body["source"] = source
    res = await owner.post("/api/v1/clients", json=body)
    assert res.status_code == 201, res.text
    return str(res.json()["id"])


async def _book(owner: Any, client_id: str, title: str, offset: int, total: int, advance: int = 0) -> str:
    res = await owner.post(
        "/api/v1/bookings",
        json=booking_payload(
            client_id,
            title=title,
            total_amount_paise=total,
            advance_paise=advance,
            functions=_functions(offset),
        ),
    )
    assert res.status_code == 201, res.text
    return str(res.json()["id"])


async def test_receivables_age_plan_and_booking_balances(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await manual_invoicing(owner)
    planned = await _book(
        owner, await _client(owner, "Anita Sharma"), "Sharma wedding", 20, 25_000_000, 5_000_000
    )
    plan = await owner.put(
        f"/api/v1/billing/orders/{planned}/payment-plan",
        json={
            "items": [
                {"label": "Advance", "due_on": _day(-120), "amount_paise": 5_000_000},
                {"label": "Second", "due_on": _day(-45), "amount_paise": 5_000_000},
                {"label": "Third", "due_on": _day(-10), "amount_paise": 5_000_000},
                {"label": "Before the wedding", "due_on": _day(3), "amount_paise": 5_000_000},
                {"label": "On delivery", "due_on": None, "amount_paise": 5_000_000},
            ]
        },
    )
    assert plan.status_code == 200, plan.text
    # No plan and no invoice: the balance is due by the first function date.
    plain = await _book(owner, await _client(owner, "Vikram Rao"), "Rao reception", -75, 10_000_000)
    # Paid in full: not listed.
    await _book(owner, await _client(owner, "Paid Up"), "Paid wedding", -5, 3_000_000, 3_000_000)

    res = await owner.get("/api/v1/reports/receivables")
    assert res.status_code == 200, res.text
    report = res.json()
    rows = {r["order_id"]: r for r in report["rows"]}
    assert set(rows) == {planned, plain}
    p = rows[planned]
    assert p["basis"] == "plan"
    assert (p["d0_30_paise"], p["d31_60_paise"], p["not_due_paise"], p["total_paise"]) == (
        5_000_000,
        5_000_000,
        10_000_000,
        20_000_000,
    )
    assert p["days_overdue"] == 45 and p["oldest_due_on"] == _day(-45)
    assert p["received_paise"] == 5_000_000 and p["phone"]
    r = rows[plain]
    assert r["basis"] == "booking" and r["d61_90_paise"] == 10_000_000 and r["days_overdue"] == 75
    # The most overdue booking comes first.
    assert report["rows"][0]["order_id"] == plain
    t = report["totals"]
    assert (t["d0_30_paise"], t["d31_60_paise"], t["d61_90_paise"], t["d90_plus_paise"]) == (
        5_000_000,
        5_000_000,
        10_000_000,
        0,
    )
    assert t["total_paise"] == 30_000_000
    week = report["due_this_week"]
    assert [(d["label"], d["due_on"], d["amount_paise"]) for d in week] == [
        ("Before the wedding", _day(3), 5_000_000)
    ]
    assert week[0]["balance_paise"] == 20_000_000 and report["due_this_week_paise"] == 5_000_000

    x = await owner.get("/api/v1/reports/receivables.xlsx", params={"start": _day(-1), "end": _day(0)})
    assert x.status_code == 200 and x.content[:2] == b"PK"

    photographer, _ = await add_member(owner, make_client, "photo@example.com", "photographer", "Pia Photo")
    assert (await photographer.get("/api/v1/reports/receivables")).status_code == 403
    other = await owner_with_studio(make_client, email="other@example.com", studio="Other Studio")
    assert (await other.get("/api/v1/reports/receivables")).json()["rows"] == []


async def test_receivables_follow_invoice_due_dates(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await _client(owner, "Meera Iyer")
    await manual_invoicing(owner)
    profile = (await owner.get("/api/v1/billing/profiles")).json()[0]
    body = {**{k: profile[k] for k in ("name", "invoice_prefix", "receipt_prefix")}, "state_code": "23"}
    assert (await owner.put(f"/api/v1/billing/profiles/{profile['id']}", json=body)).status_code == 200
    res = await owner.post(
        "/api/v1/billing/invoices",
        json={
            "client_id": client_id,
            "issue_date": _day(-100),
            "due_date": _day(-95),
            "lines": [{"description": "Pre-wedding shoot", "unit_price_paise": 4_000_000, "gst_rate": 0}],
        },
    )
    assert res.status_code == 201, res.text
    report = (await owner.get("/api/v1/reports/receivables")).json()
    row = next(r for r in report["rows"] if r["invoice_id"] == res.json()["id"])
    assert row["basis"] == "invoice" and row["d90_plus_paise"] == 4_000_000 and row["days_overdue"] == 95


async def test_year_view_compares_financial_years(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    insta = await _client(owner, "Insta Family", "Instagram")
    await _book(owner, insta, "This year", 3, 20_000_000, 5_000_000)
    await _book(owner, await _client(owner, "Second", "instagram "), "Also this year", 4, 10_000_000)
    await _book(owner, await _client(owner, "Old", "Referral"), "Last year", -365, 8_000_000)

    res = await owner.get("/api/v1/reports/year")
    assert res.status_code == 200, res.text
    y = res.json()
    fy = TODAY.year if TODAY.month >= 4 else TODAY.year - 1
    assert y["kind"] == "financial" and y["label"] == f"FY {fy}-{(fy + 1) % 100:02d}"
    assert y["start"] == f"{fy}-04-01" and len(y["months"]) == 12 and y["months"][0]["label"] == "Apr"
    assert y["this"]["bookings"] == 2 and y["this"]["booked_paise"] == 30_000_000
    assert y["this"]["average_paise"] == 15_000_000 and y["this"]["received_paise"] == 5_000_000
    assert y["last"]["bookings"] == 1 and y["last"]["booked_paise"] == 8_000_000
    sources = {s["source"]: s for s in y["sources"]}
    assert sources["Instagram"]["bookings"] == 2  # trimmed and case-insensitive
    assert sources["Referral"]["last_bookings"] == 1 and sources["Referral"]["bookings"] == 0
    x = await owner.get("/api/v1/reports/year.xlsx", params={"year": fy})
    assert x.status_code == 200 and x.content[:2] == b"PK"
    bad = await owner.get("/api/v1/reports/year", params={"year": 1900})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_year"

    us = await make_client()
    await register(us, "us@example.com", "Sam Owner")
    await us.post("/api/v1/studios", json={"name": "Garden State Studio", "country": "US"})
    cal = (await us.get("/api/v1/reports/year", params={"year": 2026})).json()
    assert cal["kind"] == "calendar" and cal["label"] == "2026" and cal["start"] == "2026-01-01"
    assert cal["months"][0]["label"] == "Jan" and cal["this"]["bookings"] == 0


async def test_categories_overheads_and_studio_pnl(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    props = await owner.post("/api/v1/billing/expense-categories", json={"name": "Props"})
    assert props.status_code == 201, props.text
    dup = await owner.post("/api/v1/billing/expense-categories", json={"name": "props"})
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "expense_category_exists"
    builtin = await owner.post("/api/v1/billing/expense-categories", json={"name": "Rent"})
    assert builtin.status_code == 409
    assert [c["name"] for c in (await owner.get("/api/v1/billing/expense-categories")).json()] == ["Props"]

    month = TODAY.replace(day=1)
    spent_on = TODAY.isoformat()
    custom = await owner.post(
        "/api/v1/billing/expenses",
        json={
            "category": "travel",
            "custom_category_id": props.json()["id"],
            "amount_paise": 300_000,
            "spent_on": spent_on,
        },
    )
    assert custom.status_code == 201, custom.text
    assert custom.json()["category"] == "other" and custom.json()["custom_category_name"] == "Props"
    rent = await owner.post(
        "/api/v1/billing/expenses", json={"category": "rent", "amount_paise": 2_500_000, "spent_on": spent_on}
    )
    assert rent.status_code == 201, rent.text

    overhead = await owner.post(
        "/api/v1/billing/overheads",
        json={
            "name": "Editing software",
            "category": "software",
            "amount_paise": 500_000,
            "starts_on": (month - timedelta(days=40)).isoformat(),
        },
    )
    assert overhead.status_code == 201, overhead.text
    assert overhead.json()["starts_on"].endswith("-01")
    ended = await owner.post(
        "/api/v1/billing/overheads",
        json={
            "name": "Old office",
            "category": "rent",
            "amount_paise": 900_000,
            "starts_on": "2025-01-01",
            "ends_on": "2025-03-15",
        },
    )
    assert ended.status_code == 201
    backwards = await owner.post(
        "/api/v1/billing/overheads",
        json={"name": "X", "amount_paise": 1, "starts_on": "2025-03-01", "ends_on": "2025-01-01"},
    )
    assert backwards.status_code == 422

    client_id = await _client(owner, "Anita Sharma")
    await _book(owner, client_id, "Sharma wedding", 20, 25_000_000, 5_000_000)

    end = (month + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    res = await owner.get("/api/v1/reports/pnl", params={"start": month.isoformat(), "end": end.isoformat()})
    assert res.status_code == 200, res.text
    p = res.json()
    assert len(p["months"]) == 1
    m = p["months"][0]
    assert m["received_paise"] == 5_000_000
    assert (m["expenses_paise"], m["overheads_paise"], m["spent_paise"]) == (2_800_000, 500_000, 3_300_000)
    assert m["net_paise"] == 1_700_000
    labels = {c["label"]: c["total_paise"] for c in p["categories"]}
    assert labels == {"Rent": 2_500_000, "Software": 500_000, "Props": 300_000}
    assert p["monthly_overhead_paise"] == 500_000

    # The old office counted only in its own months.
    early = (
        await owner.get("/api/v1/reports/pnl", params={"start": "2025-01-01", "end": "2025-04-30"})
    ).json()
    assert [r["overheads_paise"] for r in early["months"]] == [900_000, 900_000, 900_000, 0]
    # Months still to come don't count: an overhead isn't spent before its month arrives.
    ahead = (
        await owner.get(
            "/api/v1/reports/pnl",
            params={"start": month.isoformat(), "end": (month + timedelta(days=100)).isoformat()},
        )
    ).json()
    assert [r["month"] for r in ahead["months"]] == [month.isoformat()[:7]]
    x = await owner.get(
        "/api/v1/reports/pnl.xlsx", params={"start": month.isoformat(), "end": end.isoformat()}
    )
    assert x.status_code == 200 and x.content[:2] == b"PK"

    # Another studio can't use this studio's category.
    other = await owner_with_studio(make_client, email="other@example.com", studio="Other Studio")
    stolen = await other.post(
        "/api/v1/billing/expenses",
        json={
            "category": "other",
            "custom_category_id": props.json()["id"],
            "amount_paise": 1,
            "spent_on": spent_on,
        },
    )
    assert stolen.status_code == 404

    gone = await owner.delete(f"/api/v1/billing/expense-categories/{props.json()['id']}")
    assert gone.status_code == 204
    assert (await owner.get("/api/v1/billing/expense-categories")).json() == []
    assert (await owner.delete(f"/api/v1/billing/overheads/{overhead.json()['id']}")).status_code == 204
    assert len((await owner.get("/api/v1/billing/overheads")).json()) == 1
