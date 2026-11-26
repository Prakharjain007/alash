"""Plan purchase lifecycle (PRD O, ADR 0011) with Razorpay mocked: trial checkout, first charge,
renewals, failed-payment grace, upgrade with proration, downgrade to Free, cancel, webhook-only
completion, and the plan limits."""

import hashlib
import hmac
import json
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from pydantic import SecretStr
from sqlalchemy import select, update

from app.core.config import get_settings
from app.database.session import session_factory
from app.features.auth.models import User
from app.features.notifications.models import Notification
from app.features.subscriptions import service
from app.features.subscriptions.models import Plan, Subscription
from app.integrations import razorpay_client
from tests.conftest import Api, ClientFactory
from tests.helpers import owner_with_studio, pass_admin_mfa, register
from tests.integration.test_gallery import _gallery_with_photos

STUDIO, STUDIO_AI = 100_000, 200_000  # test prices in paise (the real ones aren't decided)


class FakeRazorpay:
    def __init__(self) -> None:
        self.plans: list[dict[str, Any]] = []
        self.subscriptions: list[dict[str, Any]] = []
        self.cancelled: list[tuple[str, bool]] = []

    async def create_plan(self, period: str, amount: int, name: str, notes: dict[str, str]) -> dict[str, Any]:
        self.plans.append({"period": period, "amount": amount, "name": name})
        return {"id": f"plan_{len(self.plans)}"}

    async def create_subscription(
        self,
        plan_id: str,
        total_count: int,
        notes: dict[str, str],
        *,
        start_at: int | None = None,
        upfront: tuple[str, int] | None = None,
    ) -> dict[str, Any]:
        sub_id = f"sub_{len(self.subscriptions) + 1}"
        self.subscriptions.append(
            {"id": sub_id, "plan_id": plan_id, "start_at": start_at, "upfront": upfront, "notes": notes}
        )
        return {"id": sub_id}

    async def cancel_subscription(self, subscription_id: str, *, at_cycle_end: bool) -> dict[str, Any]:
        self.cancelled.append((subscription_id, at_cycle_end))
        return {"id": subscription_id}


@pytest.fixture
async def rzp(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[FakeRazorpay]:
    settings = get_settings()
    monkeypatch.setattr(settings, "razorpay_key_id", "rzp_test_1")
    monkeypatch.setattr(settings, "razorpay_key_secret", SecretStr("secret"))
    monkeypatch.setattr(settings, "razorpay_webhook_secret", SecretStr("whsec"))
    fake = FakeRazorpay()
    for name in ("create_plan", "create_subscription", "cancel_subscription"):
        monkeypatch.setattr(razorpay_client, name, getattr(fake, name))
    # The plan catalogue survives between tests: set known prices, then put the seed back.
    async with session_factory()() as db:
        saved = {p.code: (p.price_paise, p.razorpay_plan_id) for p in await db.scalars(select(Plan))}
        for code, price in (("free", 0), ("studio", STUDIO), ("studio_ai", STUDIO_AI)):
            await db.execute(
                update(Plan).where(Plan.code == code).values(price_paise=price, razorpay_plan_id=None)
            )
        await db.commit()
    yield fake
    async with session_factory()() as db:
        for code, (price, rzp_plan) in saved.items():
            await db.execute(
                update(Plan).where(Plan.code == code).values(price_paise=price, razorpay_plan_id=rzp_plan)
            )
        await db.commit()


def _sign(payment_id: str, subscription_id: str) -> str:
    return hmac.new(b"secret", f"{payment_id}|{subscription_id}".encode(), hashlib.sha256).hexdigest()


async def _webhook(api: Api, event_id: str, kind: str, sub_id: str, **extra: Any) -> None:
    payload: dict[str, Any] = {"subscription": {"entity": {"id": sub_id, **extra.get("subscription", {})}}}
    if "payment" in extra:
        payload["payment"] = {"entity": extra["payment"]}
    body = json.dumps({"id": event_id, "event": kind, "payload": payload}).encode()
    signature = hmac.new(b"whsec", body, hashlib.sha256).hexdigest()
    response = await api.post(
        "/api/v1/webhooks/razorpay",
        content=body,
        headers={"x-razorpay-signature": signature, "content-type": "application/json"},
    )
    assert response.status_code == 204, response.text


async def _verify(owner: Api, sub_id: str, payment_id: str) -> dict[str, Any]:
    response = await owner.post(
        "/api/v1/subscription/verify",
        json={
            "razorpay_payment_id": payment_id,
            "razorpay_subscription_id": sub_id,
            "razorpay_signature": _sign(payment_id, sub_id),
        },
    )
    assert response.status_code == 200, response.text
    data: dict[str, Any] = response.json()
    return data


async def _end_trial(owner: Api) -> None:
    await owner.get("/api/v1/subscription")  # the trial starts on first use
    async with session_factory()() as db:
        await db.execute(update(Subscription).values(trial_ends_at=datetime.now(UTC) - timedelta(minutes=1)))
        await db.commit()


async def _active_on_studio(owner: Api) -> str:
    """Trial over, then Studio bought and charged at checkout. Returns the Razorpay sub id."""
    await _end_trial(owner)
    checkout = (await owner.post("/api/v1/subscription/checkout", json={"plan_code": "studio"})).json()
    await _verify(owner, checkout["subscription_id"], "pay_first")
    sub_id: str = checkout["subscription_id"]
    return sub_id


def _ts(dt: datetime) -> int:
    return int(dt.timestamp())


async def test_placeholder_prices_are_flagged_and_never_sold_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plan = Plan(
        id=uuid.uuid4(),
        code="x",
        name="X",
        price_paise=100,
        price_placeholder=True,
        is_public=True,
        interval="year",
    )
    plan.ai_events_included, plan.gallery_days = 0, 30
    assert service.plan_out(plan).on_sale is True  # test mode: the flow can be tried end to end
    monkeypatch.setattr(get_settings(), "env", "production")
    out = service.plan_out(plan)
    assert out.on_sale is False and out.price_placeholder is True
    plan.price_placeholder = False
    assert service.plan_out(plan).on_sale is True


async def test_public_catalogue_needs_no_sign_in(make_client: ClientFactory) -> None:
    anon = await make_client()
    res = await anon.get("/api/v1/plans")
    assert res.status_code == 200
    body = res.json()
    assert body["trial_days"] == get_settings().trial_days
    assert body["plans"] and {"code", "price_paise", "on_sale"} <= body["plans"][0].keys()
    assert "razorpay_key_id" not in body


async def test_trial_checkout_defers_the_first_charge_then_renews(
    make_client: ClientFactory, rzp: FakeRazorpay
) -> None:
    owner = await owner_with_studio(make_client)
    sub = (await owner.get("/api/v1/subscription")).json()
    assert sub["status"] == "trialing" and sub["trial_days"] == get_settings().trial_days
    trial_end = datetime.fromisoformat(sub["trial_ends_at"])

    quote = (await owner.get("/api/v1/subscription/quote", params={"plan_code": "studio"})).json()
    assert quote["kind"] == "trial" and quote["payment_required"] is True
    assert quote["charge_now_paise"] == 0 and quote["recurring_paise"] == 118_000
    assert datetime.fromisoformat(quote["first_charge_at"]) == trial_end

    checkout = (await owner.post("/api/v1/subscription/checkout", json={"plan_code": "studio"})).json()
    assert checkout["key_id"] == "rzp_test_1" and checkout["amount_paise"] == 0
    assert rzp.plans == [{"period": "yearly", "amount": 118_000, "name": "Studio"}]  # GST included
    assert rzp.subscriptions[0]["start_at"] == _ts(trial_end) and rzp.subscriptions[0]["upfront"] is None
    sub_id = checkout["subscription_id"]
    # Nothing changes until the signature checks out.
    assert (await owner.get("/api/v1/subscription")).json()["renews_with"] is None
    forged = await owner.post(
        "/api/v1/subscription/verify",
        json={
            "razorpay_payment_id": "pay_auth",
            "razorpay_subscription_id": sub_id,
            "razorpay_signature": "x",
        },
    )
    assert forged.json()["error"]["code"] == "bad_signature"

    verified = await _verify(owner, sub_id, "pay_auth")
    assert verified["status"] == "trialing" and verified["renews_with"]["code"] == "studio"
    assert verified["plan"]["code"] == "studio_ai"  # the trial keeps its plan until it ends
    anon = await make_client()
    await _webhook(
        anon, "evt_auth", "subscription.authenticated", sub_id, payment={"id": "pay_auth", "amount": 500}
    )
    assert (await owner.get("/api/v1/subscription/payments")).json() == []  # the ₹5 token isn't billed
    # Choosing the same plan again is a no-op.
    again = await owner.post("/api/v1/subscription/checkout", json={"plan_code": "studio"})
    assert again.json()["error"]["code"] == "already_on_plan"

    # The trial ends and Razorpay makes the first charge.
    period_end = trial_end + timedelta(days=365)
    charged = {
        "payment": {"id": "pay_r1", "amount": 118_000},
        "subscription": {"current_end": _ts(period_end)},
    }
    await _webhook(anon, "evt_c1", "subscription.charged", sub_id, **charged)
    await _webhook(anon, "evt_c1", "subscription.charged", sub_id, **charged)  # replayed event
    await _webhook(anon, "evt_c1b", "subscription.charged", sub_id, **charged)  # same payment, new event
    sub = (await owner.get("/api/v1/subscription")).json()
    assert sub["status"] == "active" and sub["plan"]["code"] == "studio" and sub["renews_with"] is None
    assert _ts(datetime.fromisoformat(sub["current_period_end"])) == _ts(period_end)
    payments = (await owner.get("/api/v1/subscription/payments")).json()
    assert len(payments) == 1 and payments[0]["kind"] == "subscription"
    assert payments[0]["amount_paise"] == 118_000 and payments[0]["gst_paise"] == 18_000
    pdf = await owner.get(f"/api/v1/subscription/payments/{payments[0]['id']}/invoice")
    assert pdf.content.startswith(b"%PDF-")

    # A year later it renews: a second invoice and a new period end.
    next_end = period_end + timedelta(days=365)
    await _webhook(
        anon,
        "evt_c2",
        "subscription.charged",
        sub_id,
        payment={"id": "pay_r2", "amount": 118_000},
        subscription={"current_end": _ts(next_end)},
    )
    sub = (await owner.get("/api/v1/subscription")).json()
    assert _ts(datetime.fromisoformat(sub["current_period_end"])) == _ts(next_end)
    invoices = [p["invoice_number"] for p in (await owner.get("/api/v1/subscription/payments")).json()]
    assert len(invoices) == 2 and len(set(invoices)) == 2


async def test_failed_renewal_keeps_access_through_grace(
    make_client: ClientFactory, rzp: FakeRazorpay
) -> None:
    owner = await owner_with_studio(make_client)
    quote = (await owner.get("/api/v1/subscription/quote", params={"plan_code": "studio"})).json()
    assert quote["kind"] == "trial"
    await _end_trial(owner)
    assert (await owner.get("/api/v1/subscription")).json()["status"] == "expired"
    quote = (await owner.get("/api/v1/subscription/quote", params={"plan_code": "studio"})).json()
    assert quote["kind"] == "new" and quote["charge_now_paise"] == 118_000
    sub_id = await _active_on_studio(owner)
    assert rzp.subscriptions[-1]["start_at"] is None  # charged at checkout
    sub = (await owner.get("/api/v1/subscription")).json()
    assert sub["status"] == "active" and sub["plan"]["code"] == "studio"
    assert len((await owner.get("/api/v1/subscription/payments")).json()) == 1

    anon = await make_client()
    async with session_factory()() as db:
        await db.execute(update(Subscription).values(current_period_end=datetime.now(UTC)))
        await db.commit()
    await _webhook(anon, "evt_p1", "subscription.pending", sub_id)
    await _webhook(anon, "evt_p2", "subscription.halted", sub_id)  # retries exhausted
    sub = (await owner.get("/api/v1/subscription")).json()
    assert sub["status"] == "past_due"
    grace = datetime.fromisoformat(sub["grace_ends_at"]) - datetime.now(UTC)
    assert timedelta(days=6) < grace <= timedelta(days=get_settings().subscription_grace_days)
    async with session_factory()() as db:
        alerts = list(
            await db.scalars(select(Notification).where(Notification.kind == "plan_payment_failed"))
        )
        assert len(alerts) == 1  # once, not on every retry

    async with session_factory()() as db:
        await db.execute(update(Subscription).values(grace_ends_at=datetime.now(UTC) - timedelta(minutes=1)))
        await db.commit()
    assert (await owner.get("/api/v1/subscription")).json()["status"] == "expired"

    # The customer fixes their card; Razorpay's retry succeeds.
    await _webhook(
        anon,
        "evt_c",
        "subscription.charged",
        sub_id,
        payment={"id": "pay_retry", "amount": 118_000},
        subscription={"current_end": _ts(datetime.now(UTC) + timedelta(days=365))},
    )
    sub = (await owner.get("/api/v1/subscription")).json()
    assert sub["status"] == "active" and sub["grace_ends_at"] is None


async def test_upgrade_prorates_and_replaces_the_old_subscription(
    make_client: ClientFactory, rzp: FakeRazorpay
) -> None:
    owner = await owner_with_studio(make_client)
    old_id = await _active_on_studio(owner)
    sub = (await owner.get("/api/v1/subscription")).json()
    period_end = datetime.fromisoformat(sub["current_period_end"])
    credits = sub["ai_credits"]

    quote = (await owner.get("/api/v1/subscription/quote", params={"plan_code": "studio_ai"})).json()
    days_left = (period_end - datetime.now(UTC)).total_seconds() / 86400
    net = round((STUDIO_AI - STUDIO) / 365 * days_left)
    assert quote["kind"] == "upgrade" and abs(quote["charge_now_paise"] - (net + (net * 18 + 50) // 100)) <= 2
    checkout = (await owner.post("/api/v1/subscription/checkout", json={"plan_code": "studio_ai"})).json()
    new = rzp.subscriptions[-1]
    assert new["start_at"] == _ts(period_end) and new["upfront"][1] == checkout["amount_paise"]

    # An abandoned or unpaid checkout doesn't touch the live subscription: it still renews.
    anon = await make_client()
    await _webhook(
        anon,
        "evt_old_renew",
        "subscription.charged",
        old_id,
        payment={"id": "pay_old_r", "amount": 118_000},
        subscription={"current_end": _ts(period_end)},
    )
    assert len((await owner.get("/api/v1/subscription/payments")).json()) == 2

    upgraded = await _verify(owner, checkout["subscription_id"], "pay_upfront")
    assert upgraded["plan"]["code"] == "studio_ai" and upgraded["renews_with"]["code"] == "studio_ai"
    assert upgraded["ai_credits"] == credits + 10  # the difference in AI events included
    assert (old_id, False) in rzp.cancelled  # the old mandate never charges again
    payments = (await owner.get("/api/v1/subscription/payments")).json()
    assert payments[0]["kind"] == "upgrade" and payments[0]["amount_paise"] == checkout["amount_paise"]
    # Events for the replaced subscription are ignored.
    await _webhook(anon, "evt_old_cancel", "subscription.cancelled", old_id)
    assert (await owner.get("/api/v1/subscription")).json()["status"] == "active"
    # At period end the new subscription's first charge renews on the new plan.
    await _webhook(
        anon,
        "evt_new_c",
        "subscription.charged",
        checkout["subscription_id"],
        payment={"id": "pay_new_r", "amount": 236_000},
        subscription={"current_end": _ts(period_end + timedelta(days=365))},
    )
    sub = (await owner.get("/api/v1/subscription")).json()
    assert sub["plan"]["code"] == "studio_ai" and sub["renews_with"] is None


async def test_downgrade_to_free_and_cancel(make_client: ClientFactory, rzp: FakeRazorpay) -> None:
    owner = await owner_with_studio(make_client)
    sub_id = await _active_on_studio(owner)
    quote = (await owner.get("/api/v1/subscription/quote", params={"plan_code": "free"})).json()
    assert quote["kind"] == "free" and quote["payment_required"] is False
    chosen = (await owner.post("/api/v1/subscription/checkout", json={"plan_code": "free"})).json()
    assert chosen["payment_required"] is False and chosen["subscription_id"] is None
    assert rzp.cancelled == [(sub_id, True)]  # renewal stops at the cycle end
    sub = (await owner.get("/api/v1/subscription")).json()
    assert sub["plan"]["code"] == "studio" and sub["status"] == "active"
    assert sub["cancel_at_period_end"] is True and sub["scheduled_plan"]["code"] == "free"
    assert (await owner.post("/api/v1/subscription/cancel")).json()["error"]["code"] == "nothing_to_cancel"

    # Period over: Razorpay's cancellation arrives and Free takes over.
    async with session_factory()() as db:
        await db.execute(
            update(Subscription).values(current_period_end=datetime.now(UTC) - timedelta(minutes=1))
        )
        await db.commit()
    await _webhook(await make_client(), "evt_end", "subscription.cancelled", sub_id)
    sub = (await owner.get("/api/v1/subscription")).json()
    assert sub["plan"]["code"] == "free" and sub["status"] == "active" and sub["current_period_end"] is None

    # Free plan limits: galleries published now stay live for the plan's gallery days.
    gallery, _ = await _gallery_with_photos(owner, n=1)
    expires = datetime.fromisoformat(gallery["expires_at"])
    assert expires <= datetime.now(UTC) + timedelta(days=sub["plan"]["gallery_days"], minutes=1)


async def test_cancel_runs_to_period_end_without_a_webhook(
    make_client: ClientFactory, rzp: FakeRazorpay
) -> None:
    owner = await owner_with_studio(make_client)
    sub_id = await _active_on_studio(owner)
    cancelled = (await owner.post("/api/v1/subscription/cancel")).json()
    assert cancelled["cancel_at_period_end"] is True and cancelled["status"] == "active"
    assert rzp.cancelled == [(sub_id, True)]
    async with session_factory()() as db:
        await db.execute(
            update(Subscription).values(current_period_end=datetime.now(UTC) - timedelta(minutes=1))
        )
        await db.commit()
    sub = (await owner.get("/api/v1/subscription")).json()
    assert sub["plan"]["code"] == "free"  # settled even though the webhook was missed


async def test_trial_cancel_and_free_choice(make_client: ClientFactory, rzp: FakeRazorpay) -> None:
    owner = await owner_with_studio(make_client)
    assert (await owner.post("/api/v1/subscription/cancel")).json()["error"]["code"] == "nothing_to_cancel"
    checkout = (await owner.post("/api/v1/subscription/checkout", json={"plan_code": "studio"})).json()
    await _verify(owner, checkout["subscription_id"], "pay_auth")
    # Cancelling during the trial drops the not-yet-charged mandate at once.
    sub = (await owner.post("/api/v1/subscription/cancel")).json()
    assert rzp.cancelled == [(checkout["subscription_id"], False)]
    assert (
        sub["status"] == "trialing" and sub["renews_with"] is None and sub["scheduled_plan"]["code"] == "free"
    )
    await _end_trial(owner)
    assert (await owner.get("/api/v1/subscription")).json()["plan"]["code"] == "free"


async def test_webhook_completes_a_checkout_the_browser_never_verified(
    make_client: ClientFactory, rzp: FakeRazorpay
) -> None:
    owner = await owner_with_studio(make_client)
    await _end_trial(owner)
    checkout = (await owner.post("/api/v1/subscription/checkout", json={"plan_code": "studio"})).json()
    sub_id = checkout["subscription_id"]
    anon = await make_client()
    await _webhook(
        anon, "evt_a", "subscription.activated", sub_id, payment={"id": "pay_1", "amount": 118_000}
    )
    end = datetime.now(UTC) + timedelta(days=365)
    await _webhook(
        anon,
        "evt_c",
        "subscription.charged",
        sub_id,
        payment={"id": "pay_1", "amount": 118_000},
        subscription={"current_end": _ts(end)},
    )
    sub = (await owner.get("/api/v1/subscription")).json()
    assert sub["status"] == "active" and sub["plan"]["code"] == "studio"
    assert len((await owner.get("/api/v1/subscription/payments")).json()) == 1
    before = sub["ai_credits"]
    await _verify(owner, sub_id, "pay_1")  # the late browser callback changes nothing
    assert (await owner.get("/api/v1/subscription")).json()["ai_credits"] == before
    assert len((await owner.get("/api/v1/subscription/payments")).json()) == 1


async def test_admin_price_change_confirms_and_needs_a_new_razorpay_plan(
    make_client: ClientFactory, rzp: FakeRazorpay
) -> None:
    owner = await owner_with_studio(make_client)
    await owner.post("/api/v1/subscription/checkout", json={"plan_code": "studio"})
    assert rzp.plans and rzp.plans[0]["amount"] == 118_000
    admin = await make_client()
    await register(admin, "admin@example.com")
    async with session_factory()() as db:
        await db.execute(update(User).where(User.email == "admin@example.com").values(is_superadmin=True))
        await db.commit()
    await pass_admin_mfa(admin)
    studio = next(p for p in (await admin.get("/api/v1/admin/plans")).json() if p["code"] == "studio")
    saved = await admin.put("/api/v1/admin/plans", json={**studio, "price_paise": 150_000})
    assert saved.status_code == 200, saved.text
    async with session_factory()() as db:
        plan = await db.scalar(select(Plan).where(Plan.code == "studio"))
        assert plan is not None and plan.razorpay_plan_id is None and plan.price_placeholder is False
        await db.execute(update(Plan).where(Plan.code == "studio").values(price_placeholder=True))
        await db.commit()
