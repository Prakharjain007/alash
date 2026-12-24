"""Plan entitlements: Premium-only features are refused on lower plans with `plan_feature_locked`,
count limits with `plan_limit_reached`, and the platform admin edits both per plan."""

import uuid
from typing import Any

import pytest
from sqlalchemy import update

from app.database.session import session_factory
from app.features.auth.models import User
from tests.conftest import Api, ClientFactory
from tests.helpers import (
    booking_payload,
    create_client_record,
    make_paying,
    owner_with_studio,
    pass_admin_mfa,
    plan_entitlements,
    register,
)
from tests.integration.test_guest_brand import _look

LOCKED = "plan_feature_locked"
LIMIT = "plan_limit_reached"


async def _on_plan(make_client: ClientFactory, plan_code: str, email: str = "owner@example.com") -> Api:
    owner = await owner_with_studio(make_client, email=email)
    await make_paying((await owner.get("/api/v1/studios/current")).json()["id"], plan_code)
    return owner


async def _admin(make_client: ClientFactory) -> Api:
    admin = await make_client()
    await register(admin, "admin@example.com")
    async with session_factory()() as db:
        await db.execute(update(User).where(User.email == "admin@example.com").values(is_superadmin=True))
        await db.commit()
    await pass_admin_mfa(admin)
    return admin


async def _premium_actions(owner: Api) -> dict[str, Any]:
    """One request per Premium-only action; each is refused before it touches anything else."""
    nobody = uuid.uuid4()
    return {
        "auto payment reminders": await owner.put(
            "/api/v1/billing/payment-reminder-rule",
            json={"offsets": [0], "weekly_after": 0, "auto_send": True},
        ),
        "credit note": await owner.post(
            f"/api/v1/billing/invoices/{nobody}/credit-notes",
            json={"full": True, "reason": "Discount", "issue_date": "2026-12-20"},
        ),
        "GST report": await owner.get("/api/v1/reports/gst", params={"month": "2026-11"}),
        "CA export": await owner.get("/api/v1/reports/year.xlsx"),
        "enquiry follow-up": await owner.post(
            "/api/v1/tasks", json={"title": "Call back", "lead_id": str(nobody)}
        ),
        "gallery and Spotlight branding": await owner.put("/api/v1/guest-brand", json={"look": _look()}),
        "white label": await owner.patch("/api/v1/studios/current", json={"white_label": True}),
        "invoice builder": await owner.put(
            "/api/v1/billing/invoices/design",
            json={"layout": {"design": {"layout": "desk", "brand": "#7a1f2b"}}},
        ),
    }


async def test_premium_features_are_refused_on_basic(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "basic")
    actions = await _premium_actions(owner)
    # Basic gets a counted taste of automatic payment reminders (pricing v5.1).
    assert actions.pop("auto payment reminders").status_code == 200
    for name, response in actions.items():
        assert response.status_code == 403, (name, response.text)
        error = response.json()["error"]
        assert error["code"] == LOCKED, name
        assert error["details"]["upgrade_to"]["code"] == "premium", name
    # The desktop app itself is on Basic; AI Edit isn't.
    connection = await owner.post("/api/v1/cull/connection")
    assert connection.status_code == 200 and connection.json()["ai_edit"] is False
    # Basic has the team roles; the drafts of payment reminders stay free.
    invite = await owner.post("/api/v1/team/invitations", json={"email": "ed@example.com", "role": "editor"})
    assert invite.status_code == 201, invite.text
    rule = await owner.put("/api/v1/billing/payment-reminder-rule", json={"offsets": [0], "weekly_after": 0})
    assert rule.status_code == 200


async def test_premium_features_are_allowed_on_premium(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "premium")
    for name, response in (await _premium_actions(owner)).items():
        assert response.status_code < 400 or response.json()["error"]["code"] != LOCKED, (name, response.text)
    assert (await owner.post("/api/v1/cull/connection")).json()["ai_edit"] is True
    sub = (await owner.get("/api/v1/subscription")).json()
    assert "web_quote" in sub["entitlements"]["features"]
    assert "own_domain" not in sub["entitlements"]["features"]  # Signature only


async def test_starter_is_bookings_and_billing_only(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "starter")
    auto = (await _premium_actions(owner))["auto payment reminders"]
    assert auto.status_code == 403 and auto.json()["error"]["code"] == LOCKED
    refused = await owner.post("/api/v1/cull/connection")
    assert refused.status_code == 403 and refused.json()["error"]["details"]["upgrade_to"]["code"] == "basic"
    photographer = await owner.post(
        "/api/v1/team/invitations", json={"email": "ph@example.com", "role": "photographer"}
    )
    assert photographer.status_code == 403 and photographer.json()["error"]["code"] == LOCKED
    manager = await owner.post(
        "/api/v1/team/invitations", json={"email": "mg@example.com", "role": "manager"}
    )
    assert manager.status_code == 201, manager.text


async def test_free_is_owner_only(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "free")
    refused = await owner.post(
        "/api/v1/team/invitations", json={"email": "mg@example.com", "role": "manager"}
    )
    assert refused.status_code == 403 and refused.json()["error"]["details"]["feature"] == "team_logins"


async def test_addon_unlocks_the_builder_on_basic(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "basic")
    design = {"layout": {"design": {"layout": "desk", "brand": "#7a1f2b"}}}
    assert (await owner.put("/api/v1/billing/invoices/design", json=design)).status_code == 403
    admin = await _admin(make_client)
    studio_id = (await owner.get("/api/v1/studios/current")).json()["id"]
    patched = await admin.patch(f"/api/v1/admin/studios/{studio_id}", json={"addons": ["document_builder"]})
    assert patched.status_code == 200 and patched.json()["addons"] == ["document_builder"]
    assert (await owner.put("/api/v1/billing/invoices/design", json=design)).status_code == 200
    # The standard design (no own look) is on every plan.
    assert (await admin.patch(f"/api/v1/admin/studios/{studio_id}", json={"addons": []})).status_code == 200
    plain = await owner.put("/api/v1/billing/invoices/design", json={"layout": {}})
    assert plain.status_code == 200


async def _booking(owner: Api) -> str:
    body = booking_payload(await create_client_record(owner), acknowledge_clashes=True)
    made = await owner.post("/api/v1/bookings", json=body)
    assert made.status_code == 201, made.text
    return str(made.json()["id"])


async def test_yearly_wedding_and_spotlight_limits(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "basic")
    first, second = await _booking(owner), await _booking(owner)
    async with plan_entitlements("basic", limits={"weddings_per_year": 1, "spotlight_events_per_year": 0}):
        ok = await owner.patch(f"/api/v1/galleries/orders/{first}", json={"pin": "246813", "published": True})
        assert ok.status_code == 200, ok.text
        full = await owner.patch(
            f"/api/v1/galleries/orders/{second}", json={"pin": "246813", "published": True}
        )
        assert full.status_code == 409 and full.json()["error"]["code"] == LIMIT
        assert full.json()["error"]["details"] == {
            "limit": "weddings_per_year",
            "allowed": 1,
            "used": 1,
            "upgrade_to": {"code": "premium", "name": "Premium"},
        }
        # Republishing the same wedding doesn't count again.
        await owner.patch(f"/api/v1/galleries/orders/{first}", json={"published": False})
        again = await owner.patch(
            f"/api/v1/galleries/orders/{first}", json={"pin": "246813", "published": True}
        )
        assert again.status_code == 200, again.text
        # No Spotlight events left this year: a bought credit is used, then it's refused.
        credits = (await owner.get("/api/v1/subscription")).json()["ai_credits"]
        spot = await owner.patch(f"/api/v1/galleries/orders/{first}", json={"ai_enabled": True})
        if credits:
            assert spot.status_code == 200
            assert (await owner.get("/api/v1/subscription")).json()["ai_credits"] == credits - 1
        else:
            assert spot.status_code == 409 and spot.json()["error"]["code"] == LIMIT
        meters = {
            m["key"]: m for m in (await owner.get("/api/v1/subscription")).json()["entitlements"]["limits"]
        }
        assert meters["weddings_per_year"] == {"key": "weddings_per_year", "allowed": 1, "used": 1}


async def test_fill_with_ai_monthly_credits(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "basic")
    async with plan_entitlements("basic", limits={"ai_fill_per_month": 1}):
        body = {"kind": "client", "text": "Priya Sharma 9812345678"}
        assert (await owner.post("/api/v1/ai/extract", json=body)).status_code == 200
        refused = await owner.post("/api/v1/ai/extract", json=body)
        assert refused.status_code == 409 and refused.json()["error"]["code"] == "ai_credits_exhausted"


async def test_admin_edits_plan_entitlements(make_client: ClientFactory) -> None:
    admin = await _admin(make_client)
    plans = {p["code"]: p for p in (await admin.get("/api/v1/admin/plans")).json()}
    assert [c for c in ("free", "starter", "basic", "premium", "signature") if c in plans] == [
        "free",
        "starter",
        "basic",
        "premium",
        "signature",
    ]
    basic = plans["basic"]
    assert basic["features"]["finance_reports"] is False and basic["limits"]["weddings_per_year"] == 20
    assert basic["features"]["web_quote"] is True and basic["limits"]["web_quotes_per_year"] == 3
    assert basic["limits"]["auto_payment_reminders_per_month"] == 20
    assert plans["premium"]["limits"]["web_quotes_per_year"] is None
    try:
        edited = {**basic, "features": {**basic["features"], "finance_reports": True}}
        edited["limits"] = {**basic["limits"], "weddings_per_year": 25}
        saved = await admin.put("/api/v1/admin/plans", json=edited)
        assert saved.status_code == 200, saved.text
        again = next(p for p in (await admin.get("/api/v1/admin/plans")).json() if p["code"] == "basic")
        assert again["features"]["finance_reports"] is True and again["limits"]["weddings_per_year"] == 25
        bad = await admin.put("/api/v1/admin/plans", json={**basic, "features": {"teleport": True}})
        assert bad.status_code == 422
    finally:
        assert (await admin.put("/api/v1/admin/plans", json=basic)).status_code == 200


@pytest.mark.parametrize("code", ["free", "starter", "basic", "premium", "signature"])
async def test_catalogue_lists_entitlements(make_client: ClientFactory, code: str) -> None:
    public = await make_client()
    plans = {p["code"]: p for p in (await public.get("/api/v1/plans")).json()["plans"]}
    assert set(plans[code]["limits"]) == {
        "weddings_per_year",
        "spotlight_events_per_year",
        "whatsapp_auto_per_month",
        "ai_fill_per_month",
        "web_quotes_per_year",
        "auto_payment_reminders_per_month",
    }
    # Unbuilt features are never listed as included, only as coming soon.
    soon = {"crew_post_roles", "cost_sheet", "own_domain"}  # crew payouts is built (Premium)
    assert not soon & set(plans[code]["features"])
    assert set(plans[code]["coming_soon"]) <= soon
    if code == "signature":
        assert set(plans[code]["coming_soon"]) == soon


async def _sent_web_quote(owner: Api) -> tuple[str, str]:
    """A complete made-in-app quotation on a new booking, sent by sharing it; (quotation id, token)."""
    from tests.integration.test_quotations import _query

    query = await _query(owner)
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": query["id"]})).json()
    content = q["content"]
    for prog in content["programs"]:
        prog["services"] = [{"count": 1, "name": "Candid Photographer"}]
    saved = await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    assert saved.status_code == 200, saved.text
    share = await owner.post(
        "/api/v1/billing/shares", json={"document_type": "quotation", "document_id": q["id"]}
    )
    assert share.status_code in (200, 201), share.text
    return q["id"], share.json()["url"].rsplit("/", 1)[1]


async def test_basic_gets_its_yearly_web_quotes_then_the_pdf(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "basic")
    anon = await make_client()
    async with plan_entitlements("basic", limits={"web_quotes_per_year": 1}):
        first_id, first = await _sent_web_quote(owner)
        second_id, second = await _sent_web_quote(owner)
        assert (await anon.get(f"/api/v1/share/{first}/info")).json()["web_quote"] is not None
        # Past the limit the quotation still goes out; its link shows the PDF.
        info = (await anon.get(f"/api/v1/share/{second}/info")).json()
        assert info["web_quote"] is None and info["pdf_url"]
        quote = (await owner.get(f"/api/v1/billing/quotations/{second_id}")).json()
        assert quote["web_quote_at"] is None
        assert (await owner.get(f"/api/v1/billing/quotations/{first_id}")).json()["web_quote_at"]
        meters = {
            m["key"]: m for m in (await owner.get("/api/v1/subscription")).json()["entitlements"]["limits"]
        }
        assert meters["web_quotes_per_year"] == {"key": "web_quotes_per_year", "allowed": 1, "used": 1}


async def test_free_and_starter_have_no_web_quote(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "starter")
    anon = await make_client()
    _, token = await _sent_web_quote(owner)
    assert (await anon.get(f"/api/v1/share/{token}/info")).json()["web_quote"] is None


async def test_bought_weddings_are_used_after_the_plans(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "basic")
    first, second, third = await _booking(owner), await _booking(owner), await _booking(owner)
    admin = await _admin(make_client)
    studio_id = (await owner.get("/api/v1/studios/current")).json()["id"]
    given = await admin.patch(f"/api/v1/admin/studios/{studio_id}", json={"add_weddings": 1})
    assert given.status_code == 200 and given.json()["extra_weddings"] == 1
    publish = {"pin": "246813", "published": True}
    async with plan_entitlements("basic", limits={"weddings_per_year": 1}):
        assert (await owner.patch(f"/api/v1/galleries/orders/{first}", json=publish)).status_code == 200
        assert (await owner.patch(f"/api/v1/galleries/orders/{second}", json=publish)).status_code == 200
        studios = (await admin.get("/api/v1/admin/studios")).json()
        rows = studios["items"] if isinstance(studios, dict) else studios
        assert next(r for r in rows if r["id"] == studio_id)["extra_weddings"] == 0
        full = await owner.patch(f"/api/v1/galleries/orders/{third}", json=publish)
        assert full.status_code == 409 and full.json()["error"]["code"] == LIMIT


async def test_add_on_packs_are_seeded_without_prices(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "basic")
    packs = {p["code"]: p for p in (await owner.get("/api/v1/subscription")).json()["packs"]}
    assert packs["spotlight_10"]["kind"] == "spotlight" and packs["spotlight_10"]["events"] == 10
    assert packs["weddings_20"]["kind"] == "weddings" and packs["weddings_20"]["events"] == 20
    assert packs["spotlight_10"]["price_paise"] is None and not packs["weddings_20"]["on_sale"]
    assert "assistant_500" not in packs  # offered by the AI credits bar instead
    admin = await _admin(make_client)
    listed = {p["code"]: p for p in (await admin.get("/api/v1/admin/packs")).json()}
    assert listed["weddings_20"]["kind"] == "weddings" and listed["assistant_500"]["kind"] == "assistant"
