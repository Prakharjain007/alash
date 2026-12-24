"""Release acceptance tests for the assistant's authenticated entry points."""

import asyncio
import json
import os
import subprocess
import uuid
from datetime import UTC, datetime, timedelta
from math import ceil
from pathlib import Path
from time import perf_counter

import pytest
from sqlalchemy import select, update

from app.database.session import session_factory
from app.features.assistant import lifecycle, provider, runtime, service
from app.features.assistant.models import AssistantAction, AssistantExchange
from app.features.assistant.schemas import AssistantIntent, Edit, GroundedDraft, NewTask
from app.features.search import answers
from app.features.subscriptions import ai_credits
from tests.helpers import booking_payload, create_client_record, owner_with_studio

BASE = "/api/v1/assistant"
CHAT = f"{BASE}/chat"
HISTORY = f"{BASE}/history"
LIVE = os.getenv("SLATE_LIVE_INTENT_TEST") == "1"
MANIFEST = Path(__file__).parents[1] / "data" / "assistant_release_v1.json"
PHOTO_CHECKOUT = Path(__file__).resolve().parents[3] / "desktop-cull"


async def ask(owner, question):
    response = await owner.post(CHAT, json={"message": question})
    assert response.status_code == 200, (question, response.status_code)
    return response.json()


async def test_review_recovery_export_clear_and_retention(make_client):
    owner = await owner_with_studio(make_client)
    other = await owner_with_studio(make_client, email="other-release@example.com")
    result = await ask(owner, "Add a client named Asha Rao")
    result_id = result["action_id"]
    assert (await owner.get("/api/v1/clients")).json()["items"] == []
    assert (await other.get(HISTORY)).json() == []
    assert (await other.delete(f"{BASE}/actions/{result_id}")).status_code == 404
    saved = (await owner.get(HISTORY)).json()[0]["actions"][0]
    assert saved["status"] == "pending" and saved["proposal"] == result["proposal"]
    export = await owner.get(f"{HISTORY}/export")
    assert export.headers["content-disposition"].startswith("attachment")
    assert result["proposal"]["token"] not in export.text
    async with session_factory()() as db:
        pending = await db.get(AssistantAction, uuid.UUID(result_id))
        assert pending.review and result["proposal"]["token"] not in pending.review
    token = saved["proposal"]["token"]
    attempts = await asyncio.gather(
        owner.post(f"{BASE}/apply", json={"token": token}),
        owner.post(f"{BASE}/apply", json={"token": token}),
    )
    assert sorted(response.status_code for response in attempts) == [200, 409]
    saved = (await owner.get(HISTORY)).json()[0]["actions"][0]
    assert saved["status"] == "applied" and saved["audit_id"] == result_id and not saved["proposal"]
    await ask(owner, "How many clients do I have?")
    async with session_factory()() as db:
        await db.execute(update(AssistantExchange).values(created_at=datetime.now(UTC) - timedelta(days=400)))
        await lifecycle.purge(db)
        await db.commit()
        assert not (await db.scalars(select(AssistantExchange.id))).all()
    assert (await owner.get(HISTORY)).json() == []
    pending = await ask(owner, "Add a client named Ravi Lal")
    assert (await owner.delete(HISTORY)).status_code == 204
    assert (
        await owner.post(f"{BASE}/apply", json={"token": pending["proposal"]["token"]})
    ).status_code == 404
    assert len((await owner.get("/api/v1/clients")).json()["items"]) == 1


async def test_terminal_reviews_and_redacted_history(make_client):
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner, "Asha Rao")
    initial = await ask(owner, "Change Asha Rao's city to Pune")
    await owner.patch(f"/api/v1/clients/{client_id}", json={"city": "Surat"})
    assert (
        await owner.post(f"{BASE}/apply", json={"token": initial["proposal"]["token"]})
    ).status_code == 409
    expired = await ask(owner, "Add a client named Ravi Shah")
    discarded = await ask(owner, "Add a client named Meera Sen")
    assert (await owner.delete(f"{BASE}/actions/{discarded['action_id']}")).status_code == 204
    async with session_factory()() as db:
        await db.execute(
            update(AssistantAction)
            .where(AssistantAction.id == uuid.UUID(expired["action_id"]))
            .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )
        await db.commit()
    await ask(owner, "Create a task called Contact person@example.com about OTP: 123456")
    history = await owner.get(HISTORY)
    statuses = {action["id"]: action["status"] for turn in history.json() for action in turn["actions"]}
    assert statuses[initial["action_id"]] == "failed"
    assert statuses[expired["action_id"]] == "expired"
    assert statuses[discarded["action_id"]] == "discarded"
    assert "person@example.com" not in history.json()[-1]["question"]
    assert "123456" not in history.json()[-1]["question"]
    assert "person@example.com" not in (await owner.get(f"{HISTORY}/export")).text


async def test_preload_failure_is_isolated_from_direct_sql(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)
    monkeypatch.setattr(runtime, "ready", False)
    monkeypatch.setattr(
        service,
        "get_settings",
        lambda: provider.get_settings().model_copy(update={"assistant_provider": "ollama"}),
    )
    assert "**0**" in (await ask(owner, "How many clients do I have?"))["answer"]
    blocked = await owner.post(CHAT, json={"message": "Tell me the number of customers on our books."})
    assert blocked.status_code == 503 and blocked.json()["error"]["code"] == "assistant_warming"


async def test_multitable_analysis_reads_live_records_and_cites_them(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)
    other = await owner_with_studio(make_client, email="other-analysis@example.com")
    client = await create_client_record(owner, "Asha Rao")
    booking = booking_payload(client, status="confirmed")
    booking["title"] = "Asha Wedding"
    assert (await owner.post("/api/v1/bookings", json=booking)).status_code == 201
    assert (await owner.post("/api/v1/tasks", json={"title": "Asha Review Album"})).status_code == 201
    assert (await other.post("/api/v1/tasks", json={"title": "Asha Private Task"})).status_code == 201
    monkeypatch.setattr(
        service,
        "get_settings",
        lambda: provider.get_settings().model_copy(update={"assistant_provider": "ollama"}),
    )

    async def extract(*args):
        return AssistantIntent(lookup="analysis")

    async def synthesize(question, context, allow_edit, language, *, studio_search):
        assert studio_search and not allow_edit
        matched = {row["title"]: int(row["source"]) for row in context["records"]}
        assert "Asha Private Task" not in matched
        return GroundedDraft(
            answer="Asha Wedding is booked. Asha Review Album is open.",
            sources=[matched["Asha Wedding"], matched["Asha Review Album"]],
        )

    monkeypatch.setattr(service, "extract_intent", extract)
    monkeypatch.setattr(answers, "draft_response", synthesize)
    # The search module checks the same runtime setting before dispatching its provider.
    monkeypatch.setattr(answers, "get_settings", service.get_settings)
    result = await ask(owner, "Compare Asha's bookings and tasks")
    assert result["proposal"] is None and result["route"] == "analysis"
    assert {link["label"] for link in result["links"]} == {"Asha Wedding", "Asha Review Album"}
    if LIVE:
        monkeypatch.undo()
        started = perf_counter()
        live = await ask(
            owner, "Give me a short summary of Asha Wedding bookings and Asha Review Album tasks."
        )
        print(f"Live cross-table analysis: {(perf_counter() - started) * 1000:.1f}ms")
        assert live["route"] == "analysis" and live["proposal"] is None
        assert any(link["url"].startswith("/bookings/") for link in live["links"]), live["answer"]
        assert any(link["url"] == "/tasks" for link in live["links"]), live["answer"]


async def test_model_cannot_select_an_unrequested_client_from_context(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)
    identifier = await create_client_record(owner, "Asha Other Client")
    monkeypatch.setattr(
        service,
        "get_settings",
        lambda: provider.get_settings().model_copy(update={"assistant_provider": "ollama"}),
    )

    async def extract(question, records, *_):
        assert records["clients"][0]["id"] == identifier
        return AssistantIntent(edit=Edit(client_id=uuid.UUID(identifier), field="city", value="Pune"))

    monkeypatch.setattr(service, "extract_intent", extract)
    result = await ask(owner, "Asha might have moved. What city is recorded?")
    assert result["proposal"] is None
    assert (await owner.get(f"/api/v1/clients/{identifier}")).json()["city"] is None


async def test_release_corpus(make_client, monkeypatch):
    spec = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert spec["version"] == 1
    owner = await owner_with_studio(make_client)
    other = await owner_with_studio(make_client, email="other-corpus@example.com")
    assert (
        await owner.post("/api/v1/clients", json={"full_name": "Priya Shah", "city": "Pune"})
    ).status_code == 201
    await create_client_record(other, "Private Client")
    assert (
        await owner.post(
            "/api/v1/leads",
            json={
                "name": "Weekend enquiry",
                "channel": "phone",
                "phone": "9812345678",
            },
        )
    ).status_code == 201

    async def allow(*args, **kwargs):
        pass

    monkeypatch.setattr(ai_credits, "spend", allow)  # credits have their own tests
    monkeypatch.setattr(
        service,
        "get_settings",
        lambda: provider.get_settings().model_copy(update={"assistant_provider": "ollama"}),
    )
    if LIVE:
        await provider.warm_ollama(provider.get_settings())
    else:

        async def extract(question, *rest):
            if "customers" in question:
                return AssistantIntent(lookup="client_count")
            return AssistantIntent(create=NewTask(kind="task", name="Review album proof"))

        monkeypatch.setattr(service, "extract_intent", extract)
    for case in spec["checks"]:
        if case["id"] == "duplicate-client":
            await create_client_record(owner, "Duplicate Client")
            await create_client_record(owner, "Duplicate Client")
        result = await ask(owner, case["message"])
        assert result["route"] == case.get("route", "intent"), case["id"]
        if fields := case.get("expected_fields"):
            assert {change["field"]: change["after"] for change in result["proposal"]["changes"]} == fields
        else:
            assert case["answer"] in result["answer"] and not result["proposal"], case["id"]
        assert (await owner.get("/api/v1/tasks")).json() == [], case["id"]


@pytest.mark.parametrize(
    "language,variable",
    [
        ("hi", "SLATE_EVAL_HINDI_WAV"),
        ("auto", "SLATE_EVAL_HINGLISH_WAV"),
    ],
)
async def test_spoken_release_intent(make_client, language, variable):
    sample = os.environ.get(variable)
    if not sample:
        pytest.skip(f"Set {variable} to the release speech WAV")
    owner = await owner_with_studio(make_client)
    await create_client_record(owner)
    wav = await asyncio.to_thread(Path(sample).read_bytes)
    spoken = await owner.post(
        f"{BASE}/transcribe", files={"audio": ("voice.wav", wav, "audio/wav")}, data={"language": language}
    )
    assert spoken.status_code == 200
    text = spoken.json()["text"]
    result = await ask(owner, text)
    print(f"Voice release {language}: {text!a}")
    assert "**1**" in result["answer"] and not result["proposal"], result["answer"]


@pytest.mark.skipif(not os.environ.get("SLATE_PHOTO_PYTHON"), reason="Requires the photo environment")
async def test_concurrent_chat_during_photo_work(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)
    await create_client_record(owner)

    async def allow(*args, **kwargs):
        pass

    monkeypatch.setattr(ai_credits, "spend", allow)  # credits have their own tests
    await provider.warm_ollama(provider.get_settings())
    async with asyncio.timeout(50):
        worker = await asyncio.create_subprocess_exec(
            os.environ["SLATE_PHOTO_PYTHON"],
            "-m",
            "tools.assistant_photo_load",
            cwd=PHOTO_CHECKOUT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            assert (await worker.stdout.readline()).strip() == b"running"

            async def measured(question):
                start = perf_counter()
                response = await owner.post(CHAT, json={"message": question})
                return (perf_counter() - start) * 1000, response

            groups = {"direct": [], "intent": []}
            for _ in range(5):
                direct = ["How many clients do I have?"] * 6
                for index, (timing, response) in enumerate(
                    await asyncio.gather(
                        *[
                            measured(q)
                            for q in [*direct, *["Tell me the number of customers on our books."] * 2]
                        ]
                    )
                ):
                    route = "direct" if index < len(direct) else "intent"
                    assert response.status_code == 200, (route, response.status_code, response.text)
                    assert response.json()["route"] == route and "**1**" in response.json()["answer"]
                    groups[route].append(timing)
                assert worker.returncode is None, "Photo worker quit during the load test"
            for route, samples in groups.items():
                ranked = sorted(samples)
                p95 = ranked[ceil(0.95 * len(ranked)) - 1]
                p99 = ranked[ceil(0.99 * len(ranked)) - 1]
                print(f"Photo load {route} n={len(ranked)}, p95 {p95:.1f}ms, p99 {p99:.1f}ms")
        finally:
            if worker.returncode is None:
                worker.terminate()
            await worker.wait()
