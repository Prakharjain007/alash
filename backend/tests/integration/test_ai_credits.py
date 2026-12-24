"""AI credits: one per model call, monthly credits first, then add-on credits; refunds on failure;
a calendar-month reset in the studio's time zone; no per-minute cap; one answer in flight per user."""

import asyncio
import uuid
from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import SecretStr

from app.core.errors import AppError, ServiceUnavailableError
from app.features.ai_entry import service as ai_entry
from app.features.assistant import service as assistant
from app.features.assistant.schemas import Draft
from app.features.subscriptions import ai_credits, entitlements
from tests.conftest import Api, ClientFactory
from tests.helpers import plan_entitlements
from tests.integration.test_entitlements import _admin, _on_plan

EXTRACT = "/api/v1/ai/extract"
BODY = {"kind": "client", "text": "Priya Sharma 9812345678"}
CREDITS = "/api/v1/subscription/ai-credits"


async def _credits(owner: Api) -> dict[str, Any]:
    res = await owner.get(CREDITS)
    assert res.status_code == 200, res.text
    return dict(res.json())


async def test_monthly_credits_then_add_on_credits_then_refused(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "basic")
    async with plan_entitlements("basic", limits={"ai_fill_per_month": 2}):
        start = await _credits(owner)
        assert start["used"] == 0 and start["monthly_limit"] == 2 and start["addon_balance"] == 0
        assert start["can_buy_addon"] is True and start["addon_pack"]["code"] == "assistant_500"
        assert start["addon_pack"]["events"] == 500 and start["addon_pack"]["price_paise"] is None

        admin = await _admin(make_client)
        studio_id = (await owner.get("/api/v1/studios/current")).json()["id"]
        given = await admin.patch(f"/api/v1/admin/studios/{studio_id}", json={"add_assistant_credits": 1})
        assert given.status_code == 200 and given.json()["ai_addon_credits"] == 1

        for _ in range(2):
            assert (await owner.post(EXTRACT, json=BODY)).status_code == 200
        mid = await _credits(owner)
        assert mid["used"] == 2 and mid["addon_balance"] == 1  # monthly credits go first
        assert (await owner.post(EXTRACT, json=BODY)).status_code == 200
        assert (await _credits(owner))["addon_balance"] == 0

        refused = await owner.post(EXTRACT, json=BODY)
        assert refused.status_code == 409, refused.text
        error = refused.json()["error"]
        assert error["code"] == "ai_credits_exhausted"
        assert error["details"]["resets_on"] == mid["resets_on"]
        assert error["details"]["addon_pack"]["code"] == "assistant_500"


async def test_starter_is_pointed_to_an_upgrade_not_an_add_on(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "starter")
    async with plan_entitlements("starter", limits={"ai_fill_per_month": 0}):
        info = await _credits(owner)
        assert info["can_buy_addon"] is False and info["addon_pack"] is None
        assert info["upgrade_to"]["code"] == "basic"
        refused = await owner.post(EXTRACT, json=BODY)
        assert refused.status_code == 409
        details = refused.json()["error"]["details"]
        assert details["addon_pack"] is None and details["upgrade_to"]["code"] == "basic"
        bought = await owner.post(
            "/api/v1/subscription/ai-packs/checkout", json={"pack_code": "assistant_500"}
        )
        assert bought.status_code in (403, 422)  # never sold to Starter (and unpriced here anyway)


async def test_a_failed_model_call_gives_the_credit_back(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await _on_plan(make_client, "basic")

    def broken(kind: str) -> Any:
        raise ServiceUnavailableError("The model couldn't answer.", code="ai_unavailable")

    monkeypatch.setattr(ai_entry, "_fake", broken)
    failed = await owner.post(EXTRACT, json=BODY)
    assert failed.status_code == 503
    assert (await _credits(owner))["used"] == 0


async def test_credits_start_again_each_calendar_month(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await _on_plan(make_client, "basic")
    async with plan_entitlements("basic", limits={"ai_fill_per_month": 1}):
        assert (await owner.post(EXTRACT, json=BODY)).status_code == 200
        assert (await owner.post(EXTRACT, json=BODY)).status_code == 409
        # Next month (a date far ahead, so it's never the real one): the counter is new.
        monkeypatch.setattr(entitlements, "_now", lambda: datetime(2031, 2, 3, 6, tzinfo=UTC))
        assert (await owner.post(EXTRACT, json=BODY)).status_code == 200
        assert (await _credits(owner))["used"] == 1


def test_reset_date_follows_the_studio_time_zone() -> None:
    # 20:00 UTC on 31 Dec is already 1 Jan in India, so its credits reset on 1 Feb.
    late = datetime(2026, 12, 31, 20, 0, tzinfo=UTC)
    assert ai_credits.resets_on("Asia/Kolkata", late) == date(2027, 2, 1)
    assert ai_credits.resets_on("America/New_York", late) == date(2027, 1, 1)


@pytest.fixture
def enable_assistant(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = assistant.get_settings().model_copy(
        update={"assistant_provider": "anthropic", "anthropic_api_key": SecretStr("test-provider-key")}
    )
    monkeypatch.setattr(assistant, "get_settings", lambda: settings)

    async def draft(*_: Any, **__: Any) -> Draft:
        return Draft(answer="Here is what I found.")

    monkeypatch.setattr(assistant, "draft_response", draft)


@pytest.mark.usefixtures("enable_assistant")
async def test_chat_has_no_per_minute_cap_and_spends_credits(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "premium")
    for _ in range(20):  # the old cap was 15 a minute
        res = await owner.post("/api/v1/assistant/chat", json={"message": "Summarize my week"})
        assert res.status_code == 200, res.text
    assert (await _credits(owner))["used"] == 20


@pytest.mark.usefixtures("enable_assistant")
async def test_chat_without_credits_says_so_by_code(make_client: ClientFactory) -> None:
    owner = await _on_plan(make_client, "basic")
    async with plan_entitlements("basic", limits={"ai_fill_per_month": 0}):
        res = await owner.post("/api/v1/assistant/chat", json={"message": "Summarize my week"})
        assert res.status_code == 409 and res.json()["error"]["code"] == "ai_credits_exhausted"


async def test_one_model_answer_in_flight_per_user() -> None:
    ctx: Any = SimpleNamespace(user=SimpleNamespace(id=uuid.uuid4()))
    started = asyncio.Event()
    release = asyncio.Event()

    async def first() -> None:
        async with ai_credits.answering(ctx):
            started.set()
            await release.wait()

    task = asyncio.create_task(first())
    await started.wait()
    with pytest.raises(AppError) as busy:
        async with ai_credits.answering(ctx):
            pass
    assert busy.value.code == "assistant_busy"
    release.set()
    await task
    async with ai_credits.answering(ctx):  # free again once the first answer is done
        pass
