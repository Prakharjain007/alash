"""Payment reminders that follow the plan, UPI per instalment, "I've paid" checks, plan presets and
payer names (beat-Wedza B1, B3, B4, B8, B10)."""

import base64
import io
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from typing import Any

from PIL import Image
from sqlalchemy import select, update

from app.core.config import get_settings
from app.database.session import session_factory
from app.features.billing import reminders
from app.features.billing.models import BusinessProfile, PaymentReminder
from app.features.notifications.models import Notification
from app.features.studios.models import Studio
from app.integrations import messaging
from tests.conftest import ClientFactory
from tests.helpers import booking_payload, create_client_record, owner_with_studio

DUE = date(2027, 3, 10)


@contextmanager
def setting(**values: Any) -> Iterator[None]:
    settings = get_settings()
    before = {k: getattr(settings, k) for k in values}
    for k, v in values.items():
        object.__setattr__(settings, k, v)
    try:
        yield
    finally:
        for k, v in before.items():
            object.__setattr__(settings, k, v)


def at(day: date, hour: int = 12) -> datetime:
    """A moment on `day` in India (UTC+5:30), inside the 10:00-19:00 sending window."""
    return datetime(day.year, day.month, day.day, hour, 0, tzinfo=UTC) - timedelta(hours=5, minutes=30)


async def _booking(owner: Any, name: str = "Reminder Family", **overrides: Any) -> dict[str, Any]:
    client_id = await create_client_record(owner, name)
    res = await owner.post(
        "/api/v1/bookings", json=booking_payload(client_id, acknowledge_clashes=True, **overrides)
    )
    assert res.status_code == 201, res.text
    return dict(res.json())


async def _plan(owner: Any, booking: dict[str, Any]) -> dict[str, Any]:
    res = await owner.put(
        f"/api/v1/billing/orders/{booking['id']}/payment-plan",
        json={
            "items": [
                {"label": "Advance", "due_on": "2026-01-01", "amount_paise": 5_000_000},
                {"label": "Before the wedding", "due_on": DUE.isoformat(), "amount_paise": 10_000_000},
                {"label": "On delivery", "due_on": None, "amount_paise": 10_000_000},
            ]
        },
    )
    assert res.status_code == 200, res.text
    return dict(res.json())


async def _run(day: date, hour: int = 12) -> dict[str, int]:
    async with session_factory()() as db:
        return await reminders.schedule(db, at(day, hour))


async def test_reminders_follow_the_plan_and_stop_when_paid(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    rule = (await owner.get("/api/v1/billing/payment-reminder-rule")).json()
    assert rule["offsets"] == [-3, 0, 3] and rule["weekly_after"] == 2 and rule["auto_send"] is False
    booking = await _booking(owner)
    await _plan(owner, booking)
    plan_url = f"/api/v1/billing/orders/{booking['id']}/payment-plan"

    assert (await _run(DUE - timedelta(days=4)))["made"] == 0  # before the first step
    assert (await _run(DUE - timedelta(days=3)))["made"] == 1  # 3 days before
    assert (await _run(DUE - timedelta(days=3)))["made"] == 0  # idempotent
    ready = (await owner.get(plan_url)).json()["reminders"]
    assert len(ready) == 1
    r = ready[0]
    assert r["status"] == "ready" and r["when"] == "3 days before"
    assert r["plan_label"] == "Before the wedding" and r["amount_paise"] == 10_000_000
    assert r["tracking_url"] and "/q/" in r["tracking_url"]
    assert r["phone"]
    async with session_factory()() as db:
        kinds = set(await db.scalars(select(Notification.kind)))
    assert "payment_reminder_ready" in kinds

    sent = await owner.post(f"/api/v1/billing/payment-reminders/{r['id']}/sent")
    assert sent.status_code == 204
    assert (await owner.post(f"/api/v1/billing/payment-reminders/{r['id']}/dismiss")).status_code == 409
    assert (await owner.get("/api/v1/billing/payment-reminders")).json() == []

    # On the day: a new draft; the next run a week later is stale-proofed by the weekly steps.
    assert (await _run(DUE))["made"] == 1
    listed = (await owner.get("/api/v1/billing/payment-reminders")).json()
    assert [x["when"] for x in listed] == ["On the due date"]

    # Paid: the ready reminder stops and no more are made.
    paid = await owner.post(
        "/api/v1/billing/payments",
        json={
            "order_id": booking["id"],
            "amount_paise": 10_000_000,
            "method": "upi",
            "paid_on": DUE.isoformat(),
            "reference": "UTR-PAID-1",
        },
    )
    assert paid.status_code == 201, paid.text
    assert (await owner.get("/api/v1/billing/payment-reminders")).json() == []  # hidden at once
    result = await _run(DUE + timedelta(days=3))
    assert result["made"] == 0 and result["stopped"] == 1
    history = (await owner.get(plan_url)).json()["reminders"]
    assert [x["status"] for x in history] == ["sent"]


async def test_reminder_rule_and_automatic_sends_are_capped(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    with setting(auto_reminder_monthly_cap=0):
        refused = await owner.put(
            "/api/v1/billing/payment-reminder-rule",
            json={"offsets": [0], "weekly_after": 0, "auto_send": True},
        )
        assert refused.status_code == 403 and refused.json()["error"]["code"] == "auto_reminders_unavailable"
    bad = await owner.put("/api/v1/billing/payment-reminder-rule", json={"offsets": [], "weekly_after": 0})
    assert bad.status_code == 422

    with setting(auto_reminder_monthly_cap=1):
        saved = await owner.put(
            "/api/v1/billing/payment-reminder-rule",
            json={"offsets": [3, 0, 0], "weekly_after": 1, "auto_send": True},
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["offsets"] == [0, 3] and saved.json()["auto_cap"] == 1
        first = await _booking(owner, "First Family")
        second = await _booking(owner, "Second Family")
        await _plan(owner, first)
        await _plan(owner, second)

        before = len(messaging.OUTBOX)
        night = await _run(DUE, hour=22)  # outside the sending window: drafts only
        assert night["made"] == 2 and night["auto_sent"] == 0
        day = await _run(DUE, hour=12)
        assert day["made"] == 0 and day["auto_sent"] == 1  # the monthly cap is 1
        sent = [m for m in messaging.OUTBOX[before:] if m.subject == "payment_reminder"]
        assert len(sent) == 1 and "Before the wedding" in sent[0].body
        again = await _run(DUE, hour=13)
        assert again["auto_sent"] == 0
        # Sends count in the month they go out (March here), not the month the rule is read in.
        async with session_factory()() as db:
            studio = await db.get(
                Studio, uuid.UUID((await owner.get("/api/v1/studios/current")).json()["id"])
            )
            assert studio is not None
            assert await reminders.auto_used(db, studio, at(DUE, 13)) == 1
        async with session_factory()() as db:
            kinds = list(await db.scalars(select(Notification.kind)))
            statuses = sorted(await db.scalars(select(PaymentReminder.status)))
        assert kinds.count("auto_reminders_cap") == 1
        assert statuses == ["auto_sent", "ready"]  # the other one waits as a free draft


async def test_reminders_only_for_own_studio(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    booking = await _booking(owner)
    await _plan(owner, booking)
    await _run(DUE)
    reminder = (await owner.get("/api/v1/billing/payment-reminders")).json()[0]
    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    assert (await other.get("/api/v1/billing/payment-reminders")).json() == []
    res = await other.post(f"/api/v1/billing/payment-reminders/{reminder['id']}/sent")
    assert res.status_code == 404


async def test_tracking_page_upi_for_next_instalment(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    booking = await _booking(owner)
    await _plan(owner, booking)
    async with session_factory()() as db:
        await db.execute(update(BusinessProfile).values(upi_id="lensandlight@okhdfcbank"))
        await db.commit()
    share = await owner.post(
        "/api/v1/billing/shares", json={"document_type": "order", "document_id": booking["id"]}
    )
    token = share.json()["url"].rsplit("/", 1)[1]
    anon = await make_client()
    tracking = (await anon.get(f"/api/v1/share/{token}/info")).json()["tracking"]
    # The advance is paid; the next instalment is ₹1,00,000, not the whole ₹2,00,000 balance.
    assert tracking["upi_amount_paise"] == 10_000_000 and tracking["upi_label"] == "Before the wedding"
    assert "am=100000.00" in tracking["upi_link"]
    assert tracking["upi_qr"].startswith("data:image/png;base64,")

    await _run(DUE)
    reminder = (await owner.get("/api/v1/billing/payment-reminders")).json()[0]
    assert reminder["upi_link"] and "am=100000.00" in reminder["upi_link"]


def _png() -> str:
    out = io.BytesIO()
    Image.new("RGB", (40, 40), (200, 200, 200)).save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()


async def test_duplicate_utr_read_with_ai_and_payer_on_receipt(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    booking = await _booking(owner)
    await _plan(owner, booking)
    share = await owner.post(
        "/api/v1/billing/shares", json={"document_type": "order", "document_id": booking["id"]}
    )
    token = share.json()["url"].rsplit("/", 1)[1]
    recorded = await owner.post(
        "/api/v1/billing/payments",
        json={
            "order_id": booking["id"],
            "amount_paise": 1_000_000,
            "method": "upi",
            "paid_on": "2026-12-01",
            "reference": "UTR 4512",
            "payer_name": "Mr Sharma",
        },
    )
    assert recorded.status_code == 201 and recorded.json()["payer_name"] == "Mr Sharma"
    anon = await make_client()
    base = {
        "name": "Anita Sharma",
        "amount_paise": 2_000_000,
        "paid_on": "2026-12-04",
        "method": "upi",
    }
    dup = await anon.post(
        f"/api/v1/share/{token}/paid",
        json={**base, "submission_key": str(uuid.uuid4()), "reference": "utr4512"},
    )
    assert dup.status_code == 200, dup.text
    shot = await anon.post(
        f"/api/v1/share/{token}/paid",
        json={**base, "submission_key": str(uuid.uuid4()), "screenshot": _png()},
    )
    assert shot.status_code == 200, shot.text

    plan_url = f"/api/v1/billing/orders/{booking['id']}/payment-plan"
    reports = (await owner.get(plan_url)).json()["reports"]
    with_ref = next(r for r in reports if r["reference"])
    with_shot = next(r for r in reports if r["has_image"])
    assert with_ref["duplicate"] and "already has this reference" in with_ref["duplicate"]
    assert with_shot["duplicate"] is None

    no_image = await owner.post(
        f"/api/v1/billing/orders/{booking['id']}/payment-reports/{with_ref['id']}/read"
    )
    assert no_image.status_code == 404 and no_image.json()["error"]["code"] == "no_screenshot"
    read = await owner.post(f"/api/v1/billing/orders/{booking['id']}/payment-reports/{with_shot['id']}/read")
    assert read.status_code == 200, read.text
    draft = read.json()["payment"]
    assert draft["amount_rupees"] == 50000 and draft["reference"] == "UTR4512"
    # Nothing was saved by reading.
    after = (await owner.get(plan_url)).json()
    assert next(r for r in after["reports"] if r["id"] == with_shot["id"])["status"] == "pending"

    approved = await owner.post(
        f"/api/v1/billing/orders/{booking['id']}/payment-reports/{with_shot['id']}",
        json={
            "decision": "approve",
            "amount_paise": 1_500_000,
            "paid_on": "2026-12-05",
            "reference": "UTR7788",
            "payer_name": "Groom's father",
        },
    )
    assert approved.status_code == 200, approved.text
    report = next(r for r in approved.json()["reports"] if r["id"] == with_shot["id"])
    assert report["status"] == "approved" and report["amount_paise"] == 1_500_000
    payments = (await owner.get("/api/v1/billing/payments")).json()["items"]
    payment = next(p for p in payments if p["id"] == report["payment_id"])
    assert payment["payer_name"] == "Groom's father" and payment["reference"] == "UTR7788"
    assert payment["amount_paise"] == 1_500_000 and payment["paid_on"] == "2026-12-05"
    receipt = await owner.get(f"/api/v1/billing/payments/{payment['id']}/receipt")
    assert receipt.status_code == 200 and receipt.content.startswith(b"%PDF-")


async def test_plan_presets_work_out_amounts_and_dates(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    bad = await owner.put(
        "/api/v1/billing/plan-presets",
        json={
            "presets": [{"name": "Wrong", "parts": [{"label": "All", "percent": 90, "anchor": "booking"}]}]
        },
    )
    assert bad.status_code == 422
    saved = await owner.put(
        "/api/v1/billing/plan-presets",
        json={
            "presets": [
                {
                    "name": "30 / 40 / 30",
                    "parts": [
                        {"label": "Advance", "percent": 30, "anchor": "booking"},
                        {"label": "A week before", "percent": 40, "anchor": "before_first", "days": 7},
                        {"label": "On delivery", "percent": 30, "anchor": "delivery"},
                    ],
                }
            ]
        },
    )
    assert saved.status_code == 200, saved.text
    preset = saved.json()[0]
    assert preset["id"]
    assert (await owner.get("/api/v1/billing/plan-presets")).json() == saved.json()

    functions = [
        {"name": "Haldi", "event_date": "2027-06-10", "venue": "Home"},
        {"name": "Wedding", "event_date": "2027-06-12", "venue": "Taj"},
    ]
    booking = await _booking(owner, total_amount_paise=25_000_100, functions=functions)
    applied = await owner.post(
        f"/api/v1/billing/orders/{booking['id']}/payment-plan/preset", json={"preset_id": preset["id"]}
    )
    assert applied.status_code == 200, applied.text
    items = applied.json()["items"]
    assert [i["amount_paise"] for i in items] == [7_500_000, 10_000_000, 7_500_100]
    assert sum(i["amount_paise"] for i in items) == 25_000_100
    assert items[1]["due_on"] == "2027-06-03" and items[2]["due_on"] is None
    assert items[0]["due_on"] is not None
    # Nothing is saved until the studio saves the plan.
    assert (await owner.get(f"/api/v1/billing/orders/{booking['id']}/payment-plan")).json()["items"] == []
    missing = await owner.post(
        f"/api/v1/billing/orders/{booking['id']}/payment-plan/preset", json={"preset_id": str(uuid.uuid4())}
    )
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "preset_not_found"


async def test_basic_sends_its_monthly_automatic_payment_reminders_then_stops(
    make_client: ClientFactory,
) -> None:
    from tests.helpers import plan_entitlements

    owner = await owner_with_studio(make_client)
    async with plan_entitlements(
        features={"auto_payment_reminders": True},
        limits={"auto_payment_reminders_per_month": 1, "whatsapp_auto_per_month": 50},
    ):
        saved = await owner.put(
            "/api/v1/billing/payment-reminder-rule",
            json={"offsets": [0], "weekly_after": 0, "auto_send": True},
        )
        assert saved.status_code == 200, saved.text
        await _plan(owner, await _booking(owner, "First Family"))
        await _plan(owner, await _booking(owner, "Second Family"))
        await _run(DUE, hour=22)  # drafts only
        day = await _run(DUE, hour=12)
        assert day["auto_sent"] == 1  # the payment reminder limit (1), not the WhatsApp one (50)
        async with session_factory()() as db:
            statuses = sorted(await db.scalars(select(PaymentReminder.status)))
        assert statuses == ["auto_sent", "ready"]  # the other waits as a free draft

    # Turning automatic reminders on with this month's already used: the plan limit, by code.
    async with plan_entitlements(
        features={"auto_payment_reminders": True}, limits={"auto_payment_reminders_per_month": 0}
    ):
        off = await owner.put(
            "/api/v1/billing/payment-reminder-rule", json={"offsets": [0], "weekly_after": 0}
        )
        assert off.status_code == 200
        on = await owner.put(
            "/api/v1/billing/payment-reminder-rule",
            json={"offsets": [0], "weekly_after": 0, "auto_send": True},
        )
        assert on.status_code == 409, on.text
        error = on.json()["error"]
        assert error["code"] == "plan_limit_reached"
        assert error["details"]["limit"] == "auto_payment_reminders_per_month"
