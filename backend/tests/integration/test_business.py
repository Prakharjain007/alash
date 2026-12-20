import hashlib
import hmac
import io
import json
import zipfile

from openpyxl import load_workbook
from pydantic import SecretStr
from sqlalchemy import select, update

from app.core.config import get_settings
from app.database.session import session_factory
from app.features.auth.models import User
from app.features.subscriptions.models import Plan, PlatformPayment, Subscription
from tests.conftest import ClientFactory
from tests.helpers import (
    booking_payload,
    create_client_record,
    owner_with_studio,
    pass_admin_mfa,
    register,
)
from tests.integration.test_gallery import _gallery_with_photos


async def test_trial_plans_and_limits(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    sub = (await owner.get("/api/v1/subscription")).json()
    assert sub["status"] == "trialing" and sub["ai_credits"] >= 1
    assert {p["code"] for p in sub["plans"]} >= {"free", "starter", "basic", "premium", "signature"}
    assert not any(p["on_sale"] for p in sub["plans"])  # no price in code: the admin sets them
    blocked = await owner.post("/api/v1/subscription/checkout", json={"plan_code": "basic"})
    assert blocked.json()["error"]["code"] == "payments_not_configured"
    async with session_factory()() as db:
        await db.execute(update(Subscription).values(trial_ends_at=Subscription.created_at))
        await db.commit()
    booking = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()
    folder = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]
    expired = await owner.post(
        f"/api/v1/media/folders/{folder['id']}/uploads",
        json={"files": [{"filename": "a.jpg", "size_bytes": 10, "content_type": "image/jpeg"}]},
    )
    assert expired.json()["error"]["code"] == "subscription_required"


async def test_pack_purchase_verify_and_webhook_idempotency(make_client: ClientFactory, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    owner = await owner_with_studio(make_client)
    settings = get_settings()
    monkeypatch.setattr(settings, "razorpay_key_id", "rzp_test_1")
    monkeypatch.setattr(settings, "razorpay_key_secret", SecretStr("secret"))
    monkeypatch.setattr(settings, "razorpay_webhook_secret", SecretStr("whsec"))
    from app.features.subscriptions.models import AiPack
    from app.integrations import razorpay_client

    async with session_factory()() as db:
        await db.execute(update(AiPack).where(AiPack.code == "ai_5").values(price_paise=100000))
        await db.commit()

    async def fake_order(amount: int, receipt: str, notes: dict) -> dict:  # type: ignore[type-arg]
        assert amount == 118000  # price + 18% GST, computed on the server
        return {"id": "order_123"}

    monkeypatch.setattr(razorpay_client, "create_order", fake_order)
    checkout = (await owner.post("/api/v1/subscription/ai-packs/checkout", json={"pack_code": "ai_5"})).json()
    assert checkout["order_id"] == "order_123" and checkout["key_id"] == "rzp_test_1"
    bad = await owner.post(
        "/api/v1/subscription/verify",
        json={
            "razorpay_order_id": "order_123",
            "razorpay_payment_id": "pay_1",
            "razorpay_signature": "forged",
        },
    )
    assert bad.json()["error"]["code"] == "bad_signature"
    sig = hmac.new(b"secret", b"order_123|pay_1", hashlib.sha256).hexdigest()
    before = (await owner.get("/api/v1/subscription")).json()["ai_credits"]
    ok = (
        await owner.post(
            "/api/v1/subscription/verify",
            json={
                "razorpay_order_id": "order_123",
                "razorpay_payment_id": "pay_1",
                "razorpay_signature": sig,
            },
        )
    ).json()
    assert ok["ai_credits"] == before + 5
    payments = (await owner.get("/api/v1/subscription/payments")).json()
    assert payments[0]["invoice_number"].startswith("PLT/")
    pdf = await owner.get(f"/api/v1/subscription/payments/{payments[0]['id']}/invoice")
    assert pdf.content.startswith(b"%PDF-")
    # A replayed webhook for the same capture changes nothing.
    event = {
        "id": "evt_1",
        "event": "payment.captured",
        "payload": {"payment": {"entity": {"id": "pay_1", "order_id": "order_123"}}},
    }
    body = json.dumps(event).encode()
    signature = hmac.new(b"whsec", body, hashlib.sha256).hexdigest()
    anon = await make_client()
    for _ in range(2):
        response = await anon.post(
            "/api/v1/webhooks/razorpay",
            content=body,
            headers={"x-razorpay-signature": signature, "content-type": "application/json"},
        )
        assert response.status_code == 204
    # Real Razorpay events carry their id only in the X-Razorpay-Event-Id header.
    real = json.dumps({k: v for k, v in event.items() if k != "id"}).encode()
    real_sig = hmac.new(b"whsec", real, hashlib.sha256).hexdigest()
    for _ in range(2):
        response = await anon.post(
            "/api/v1/webhooks/razorpay",
            content=real,
            headers={
                "x-razorpay-signature": real_sig,
                "x-razorpay-event-id": "evt_header_1",
                "content-type": "application/json",
            },
        )
        assert response.status_code == 204, response.text
    assert (
        await anon.post("/api/v1/webhooks/razorpay", content=body, headers={"x-razorpay-signature": "bad"})
    ).status_code == 403
    assert (await owner.get("/api/v1/subscription")).json()["ai_credits"] == before + 5
    async with session_factory()() as db:
        assert len(list(await db.scalars(select(PlatformPayment)))) == 1


async def test_crm_enquiry_exports(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    task = (
        await owner.post(
            "/api/v1/tasks",
            json={
                "title": "Send album draft",
                "client_id": client_id,
                "due_at": "2026-01-01T10:00:00Z",
            },
        )
    ).json()
    assert task["overdue"] is True and task["client_name"] == "Priya Sharma"
    gallery, _ = await _gallery_with_photos(owner)
    visitor = await make_client()
    not_a_date = await visitor.post(
        f"/api/v1/g/{gallery['code']}/enquire",
        json={"name": "Neha", "phone": "9800012345", "event_date": "next winter"},
    )
    assert not_a_date.status_code == 422
    sent = await visitor.post(
        f"/api/v1/g/{gallery['code']}/enquire",
        json={
            "name": "Neha",
            "phone": "9800012345",
            "event_date": "2027-12-14",
            "message": "Wedding in Indore",
        },
    )
    assert sent.status_code == 202
    leads = (await owner.get("/api/v1/leads")).json()
    assert leads[0]["event_date"] == "2027-12-14"
    converted = (await owner.post(f"/api/v1/leads/{leads[0]['id']}/convert")).json()
    assert converted["status"] == "converted" and converted["client_id"]
    xlsx = await owner.get("/api/v1/exports/clients.xlsx")
    sheet = load_workbook(io.BytesIO(xlsx.content)).active
    assert sheet is not None and {row[0] for row in sheet.iter_rows(min_row=2, values_only=True)} == {
        "Priya Sharma",
        "Neha",
    }


async def test_admin_and_privacy(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    # Studio owners can't tell the admin area exists: every admin route answers "not found".
    for path in ("/api/v1/admin/overview", "/api/v1/admin/studios", "/api/v1/admin/audit"):
        assert (await owner.get(path)).status_code == 404
    admin = await make_client()
    await register(admin, "admin@example.com")
    async with session_factory()() as db:
        await db.execute(update(User).where(User.email == "admin@example.com").values(is_superadmin=True))
        await db.execute(update(Plan).where(Plan.code == "basic").values(price_paise=1_000_00))
        await db.commit()
    await pass_admin_mfa(admin)
    assert (await admin.get("/api/v1/admin/overview")).json()["studios"] == 1
    studios = (await admin.get("/api/v1/admin/studios")).json()
    patched = (
        await admin.patch(f"/api/v1/admin/studios/{studios[0]['id']}", json={"add_ai_credits": 3})
    ).json()
    assert patched["ai_credits"] == studios[0]["ai_credits"] + 3
    assert (await admin.get("/api/v1/admin/usage")).status_code == 200
    overview = (await admin.get("/api/v1/admin/overview")).json()
    assert overview["new_30d"] == 1 and overview["attention"]["past_due"] == 0
    assert overview["attention"]["trials_ending"] == 0  # a fresh trial lasts longer than a week
    trials = (await admin.get("/api/v1/admin/studios", params={"show": "trial"})).json()
    assert [s["name"] for s in trials] == ["Lens & Light Studio"] and trials[0]["owner_name"] == "Rohit Owner"
    assert (await admin.get("/api/v1/admin/studios", params={"show": "suspended"})).json() == []
    assert (await admin.get("/api/v1/admin/studios", params={"q": "owner@example"})).json()[0]["name"]
    detail = (await admin.get(f"/api/v1/admin/studios/{studios[0]['id']}")).json()
    assert detail["usage"]["team"] == 1 and detail["drives"] == []
    assert detail["recent"][0]["action"] == "admin.studio_updated"
    assert (await owner.get(f"/api/v1/admin/studios/{studios[0]['id']}")).status_code == 404
    audit = (await admin.get("/api/v1/admin/audit")).json()
    edited = next(r for r in audit if r["action"] == "admin.studio_updated")
    assert edited["studio_name"] == "Lens & Light Studio" and edited["actor_email"] == "admin@example.com"
    assert all(not r["action"].startswith("auth.log") for r in audit)  # sign-ins hidden by default
    with_sign_ins = (await admin.get("/api/v1/admin/audit", params={"sign_ins": True})).json()
    assert len(with_sign_ins) >= len(audit)
    export = await owner.get("/api/v1/privacy/export")
    names = zipfile.ZipFile(io.BytesIO(export.content)).namelist()
    assert "clients.json" in names and "README.txt" in names
    wrong = await owner.post("/api/v1/privacy/delete-studio", json={"confirm_name": "nope"})
    assert wrong.status_code == 422
    assert (
        await owner.post("/api/v1/privacy/delete-studio", json={"confirm_name": "Lens & Light Studio"})
    ).status_code == 204
    assert (await owner.get("/api/v1/studios/current")).status_code == 403


async def test_task_priority_and_several_assignees(make_client: ClientFactory) -> None:
    from app.features.crm.service import task_reminders
    from app.integrations import messaging
    from tests.helpers import add_member

    owner = await owner_with_studio(make_client)
    _, pooja = await add_member(owner, make_client, "pooja@example.com", "manager", "Pooja Manager")
    _, ravi = await add_member(owner, make_client, "ravi@example.com", "editor", "Ravi Editor")
    plain = (await owner.post("/api/v1/tasks", json={"title": "Plain"})).json()
    assert plain["priority"] == "normal" and plain["assignees"] == []
    created = await owner.post(
        "/api/v1/tasks",
        json={
            "title": "Send album draft",
            "priority": "urgent",
            "due_at": "2026-01-01T10:00:00Z",
            "assignee_membership_ids": [pooja, ravi, pooja],  # repeats are ignored
        },
    )
    assert created.status_code == 201, created.text
    task = created.json()
    assert task["priority"] == "urgent"
    assert [a["name"] for a in task["assignees"]] == ["Pooja Manager", "Ravi Editor"]
    bad = await owner.post("/api/v1/tasks", json={"title": "x", "priority": "someday"})
    assert bad.status_code == 422

    # Someone else's team member can't be assigned.
    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    _, outsider = await add_member(other, make_client, "out@example.com", "manager", "Outsider")
    foreign = await owner.put(
        f"/api/v1/tasks/{task['id']}",
        json={"title": task["title"], "assignee_membership_ids": [outsider]},
    )
    assert foreign.status_code == 422 and foreign.json()["error"]["code"] == "invalid_staff"

    # Each assignee gets the reminder; the bell names who it is for.
    messaging.OUTBOX.clear()
    assert await task_reminders() == 1
    emailed = {m.to for m in messaging.OUTBOX if m.channel == "email"}
    assert {"pooja@example.com", "ravi@example.com"} <= emailed
    bell = (await owner.get("/api/v1/notifications")).json()
    items = bell["items"] if isinstance(bell, dict) else bell
    assert any(n.get("body") == "For Pooja Manager, Ravi Editor" for n in items)

    edited = await owner.put(
        f"/api/v1/tasks/{task['id']}",
        json={"title": task["title"], "priority": "low", "assignee_membership_ids": [ravi]},
    )
    assert [a["membership_id"] for a in edited.json()["assignees"]] == [ravi]
    listed = (await owner.get("/api/v1/tasks")).json()
    assert {t["title"]: t["priority"] for t in listed} == {"Plain": "normal", "Send album draft": "low"}
