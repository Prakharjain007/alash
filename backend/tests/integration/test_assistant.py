"""Exercise assistant edit guardrails without sending studio records to a provider."""

import asyncio
import io
import json
import uuid
import wave
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from app.core import security
from app.core.errors import ServiceUnavailableError
from app.features.assistant import service as assistant
from app.features.assistant import speech
from app.features.assistant.provider import PaymentFacts
from app.features.assistant.schemas import (
    Creation,
    Draft,
    Edit,
    NewClient,
    NewLead,
    NewPackage,
    NewService,
    NewTask,
)
from tests.helpers import (
    ClientFactory,
    add_member,
    booking_payload,
    create_client_record,
    create_studio,
    owner_with_studio,
)

APPLY = "/api/v1/assistant/apply"
CHAT = "/api/v1/assistant/chat"
MESSAGE = {"message": "Priya Sharma moved to Jaipur. Please update her city."}


@pytest.fixture
def enable_assistant(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = assistant.get_settings().model_copy(
        update={"assistant_provider": "anthropic", "anthropic_api_key": SecretStr("test-provider-key")}
    )
    monkeypatch.setattr(assistant, "get_settings", lambda: settings)


def mock_edit(monkeypatch: pytest.MonkeyPatch, client_id: str, *, visible: bool = True) -> None:
    async def draft(message, context, allow_edit, language=None, **_):
        assert any(row["id"] == client_id for row in context.get("clients", [])) == visible
        assert all("phone" not in row and "email" not in row for row in context.get("clients", []))
        return Draft(
            answer="The city has been saved.",
            edit=Edit(client_id=uuid.UUID(client_id), field="city", value="Jaipur"),
        )

    monkeypatch.setattr(assistant, "draft_response", draft)


@pytest.mark.parametrize(
    ("action", "path", "field"),
    [
        (NewClient(kind="client", name="Ananya", city="Pune"), "/api/v1/clients", "full_name"),
        (NewTask(kind="task", name="Check album"), "/api/v1/tasks", "title"),
        (NewLead(kind="lead", name="New enquiry"), "/api/v1/leads", "name"),
        (NewPackage(kind="package", name="Gold package", price_paise=100000), "/api/v1/packages", "name"),
        (NewService(operation="service", name="Drone", price_paise=50000), "/api/v1/services", "name"),
    ],
)
@pytest.mark.usefixtures("enable_assistant")
async def test_creation_waits_for_confirmation_and_rejects_replay(
    make_client: ClientFactory,
    monkeypatch: pytest.MonkeyPatch,
    action: Creation,
    path: str,
    field: str,
) -> None:
    owner = await owner_with_studio(make_client)
    unrelated = await owner_with_studio(make_client, email="assistant-create-other@example.com")

    async def draft(*args, **_):
        return Draft(answer="Created.", create=action)

    async def records():
        response = await owner.get(path)
        assert response.status_code == 200
        body = response.json()
        return [
            row for row in (body if isinstance(body, list) else body["items"]) if row[field] == action.name
        ]

    monkeypatch.setattr(assistant, "draft_response", draft)
    kind = assistant.creation_name(action)
    response = await owner.post(CHAT, json={"message": f"Create {kind} {action.name}"})
    assert response.status_code == 200
    proposal = response.json()["proposal"]
    assert proposal["summary"] == f"Create {kind}"
    assert not await records()
    token = {"token": proposal["token"]}
    assert (await unrelated.post(APPLY, json=token)).status_code == 404
    results = await asyncio.gather(owner.post(APPLY, json=token), owner.post(APPLY, json=token))
    assert sorted(result.status_code for result in results) == [200, 409]
    assert [row[field] for row in await records()] == [action.name]


@pytest.mark.parametrize("shruti_mode", ["disabled", "ready", "failed"])
async def test_voice_upload_transcribes_wav_and_rejects_invalid_audio(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch, shruti_mode: str
) -> None:
    owner = await owner_with_studio(make_client)
    model_dir = None if shruti_mode == "disabled" else Path("test-shruti")
    settings = speech.get_settings().model_copy(
        update={
            "assistant_provider": "ollama",
            "shruti_hindi_model_dir": model_dir,
            "whisper_translation_base_url": "http://127.0.0.1:8089",
        }
    )
    monkeypatch.setattr(speech, "get_settings", lambda: settings)
    recording = io.BytesIO()
    with wave.open(recording, "wb") as target:
        target.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        target.writeframes(b"\x00\x00" * 8000)
    requests = []
    shruti_calls = []
    client_type = httpx.AsyncClient

    def transcribe_hindi(path: Path, wav: bytes) -> str:
        shruti_calls.append(path)
        assert wav == recording.getvalue()
        if shruti_mode == "failed":
            raise OSError("Shruti unavailable")
        return "अगली booking कब है?"

    monkeypatch.setattr(speech, "_transcribe_hindi", transcribe_hindi)

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.url.path == "/inference"
        assert recording.getvalue() in request.content
        assert b'name="language"\r\n\r\nhi\r\n' in request.content
        if request.url.port == 8089:
            assert b'name="translate"\r\n\r\ntrue\r\n' in request.content
            text = "  When is the next booking?  " if len(requests) == 1 else "अगली बुकिंग कब है?"
            return httpx.Response(200, json={"text": text})
        return httpx.Response(200, json={"text": "  अगली बुकिंग कब है?  "})

    monkeypatch.setattr(
        speech.httpx,
        "AsyncClient",
        lambda **kwargs: client_type(transport=httpx.MockTransport(respond), **kwargs),
    )
    path = "/api/v1/assistant/transcribe"
    response = await owner.post(
        path, data={"language": "hi"}, files={"audio": ("recording.wav", recording.getvalue(), "audio/wav")}
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"text": "अगली booking कब है?" if shruti_mode == "ready" else "अगली बुकिंग कब है?"}
    assert (await owner.post(path, files={"audio": ("recording.wav", b"invalid")})).status_code == 422
    assert len(requests) == (0 if shruti_mode == "ready" else 1)
    assert shruti_calls == ([] if model_dir is None else [model_dir])
    if shruti_mode == "ready":
        translation = await owner.post(
            path,
            data={"language": "hi-to-en"},
            files={"audio": ("recording.wav", recording.getvalue(), "audio/wav")},
        )
        assert translation.status_code == 200
        assert translation.json() == {"text": "When is the next booking?"}
        untranslated = await owner.post(
            path,
            data={"language": "hi-to-en"},
            files={"audio": ("recording.wav", recording.getvalue(), "audio/wav")},
        )
        assert untranslated.status_code == 422
        assert (
            untranslated.json()["error"]["message"]
            == "No English translation was produced. Try recording again."
        )
        assert shruti_calls == [model_dir]


@pytest.mark.usefixtures("enable_assistant")
async def test_question_can_retrieve_a_client_named_in_hindi(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await owner_with_studio(make_client)
    target = await create_client_record(owner, "सीता देवी")
    await create_client_record(owner, "सुनीता चौधरी")

    async def draft(message, context, allow_edit, language, **_):
        assert language == "hi"
        assert [row["id"] for row in context["clients"]] == [target]
        return Draft(answer="सीता देवी का शहर दर्ज नहीं है।")

    monkeypatch.setattr(assistant, "draft_response", draft)
    response = await owner.post(CHAT, json={"message": "सीता देवी के शहर की जानकारी दें।", "language": "hi"})
    assert response.status_code == 200, response.text
    assert response.json()["answer"] == "सीता देवी का शहर दर्ज नहीं है।"


@pytest.mark.usefixtures("enable_assistant")
async def test_edit_requires_confirmation_and_rejects_replay(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner, "Priya Sharma")
    studio_b = await owner_with_studio(make_client, email="assistant-b@example.com")
    sales, _ = await add_member(owner, make_client, "assistant-sales@example.com", "sales", "Sales")
    mock_edit(monkeypatch, client_id)

    result = await owner.post(CHAT, json=MESSAGE)
    assert result.status_code == 200, result.text
    assert result.json()["answer"] == "I drafted a change for review."
    proposal = result.json()["proposal"]
    token = proposal["token"]
    assert proposal["changes"] == [{"field": "city", "before": None, "after": "Jaipur"}]
    path = f"/api/v1/clients/{client_id}"
    assert (await owner.get(path)).json()["city"] is None

    assert (await studio_b.post(APPLY, json={"token": token})).status_code == 404
    assert (await sales.post(APPLY, json={"token": token})).status_code == 404
    assert (await owner.post(APPLY, json={"token": token + "x"})).status_code == 404
    assert (await owner.post(APPLY, json={"token": token}, headers={"x-csrf-token": ""})).status_code == 403
    assert (await owner.post(APPLY, json={"token": token})).status_code == 200
    assert (await owner.get(path)).json()["city"] == "Jaipur"
    assert (await owner.post(APPLY, json={"token": token})).status_code == 409


@pytest.mark.usefixtures("enable_assistant")
async def test_expired_unsupported_and_stale_proposals(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    mock_edit(monkeypatch, client_id)
    response = await owner.post(CHAT, json=MESSAGE)
    assert response.status_code == 200, response.text
    token = response.json()["proposal"]["token"]
    payload = security.verify_signed_payload(assistant.secret(), token)
    assert payload

    expired = security.sign_payload(assistant.secret(), payload, ttl_seconds=-5)
    assert (await owner.post(APPLY, json={"token": expired})).status_code == 404

    unsupported = security.sign_payload(
        assistant.secret(), {**payload, "edit": {**payload["edit"], "field": "phone"}}, ttl_seconds=300
    )
    assert (await owner.post(APPLY, json={"token": unsupported})).status_code == 404

    path = f"/api/v1/clients/{client_id}"
    update = await owner.patch(path, json={"city": "Pune"})
    assert update.status_code == 200, update.text
    assert (await owner.post(APPLY, json={"token": token})).status_code == 409
    assert (await owner.get(path)).json()["city"] == "Pune"


@pytest.mark.usefixtures("enable_assistant")
async def test_concurrent_confirmation_commits_once(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    mock_edit(monkeypatch, client_id)
    response = await owner.post(CHAT, json=MESSAGE)
    assert response.status_code == 200, response.text
    body = {"token": response.json()["proposal"]["token"]}
    outcomes = await asyncio.gather(owner.post(APPLY, json=body), owner.post(APPLY, json=body))
    assert sorted(result.status_code for result in outcomes) == [200, 409]


@pytest.mark.usefixtures("enable_assistant")
async def test_model_cannot_expand_scope_or_write_after_role_revocation(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await owner_with_studio(make_client)
    own_client = await create_client_record(owner)
    studio_b = await owner_with_studio(make_client, email="unrelated-owner@example.com")
    other_client = await create_client_record(studio_b)
    mock_edit(monkeypatch, other_client, visible=False)
    response = await owner.post(CHAT, json=MESSAGE)
    assert response.status_code == 200 and response.json()["proposal"] is None

    sales, membership_id = await add_member(owner, make_client, "sales@example.com", "sales", "Sales")
    mock_edit(monkeypatch, own_client)
    result = await sales.post(CHAT, json=MESSAGE)
    assert result.status_code == 200, result.text
    token = result.json()["proposal"]["token"]
    changed = await owner.patch(f"/api/v1/team/members/{membership_id}", json={"role": "viewer"})
    assert changed.status_code == 200, changed.text
    assert (await sales.post(APPLY, json={"token": token})).status_code == 403
    result = await sales.post(CHAT, json=MESSAGE)
    assert result.status_code == 200 and result.json()["proposal"] is None
    assert (await owner.get(f"/api/v1/clients/{own_client}")).json()["city"] is None


@pytest.mark.usefixtures("enable_assistant")
async def test_open_tasks_starter_returns_scoped_table_without_provider(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)
    other = await owner_with_studio(make_client, email="assistant-lookup-other@example.com")
    assert (
        await owner.post("/api/v1/tasks", json={"title": "Check | album", "priority": "urgent"})
    ).status_code == 201
    assert (await other.post("/api/v1/tasks", json={"title": "Private task"})).status_code == 201

    async def unexpected_provider(*args):
        pytest.fail("The starter prompt should use a database lookup")

    monkeypatch.setattr(assistant, "draft_response", unexpected_provider)
    response = await owner.post(CHAT, json={"message": "Which studio tasks are still open?"})
    assert response.status_code == 200
    body = response.json()
    assert "| Check &#124; album | urgent |" in body["answer"]
    assert "Private task" not in body["answer"]
    assert body["proposal"] is None


@pytest.mark.usefixtures("enable_assistant")
async def test_monthly_booking_count_deduplicates_functions_and_scopes_studio(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)
    other = await owner_with_studio(make_client, email="assistant-month-other@example.com")
    client_id = await create_client_record(owner)
    other_client = await create_client_record(other)
    for account, client, functions in (
        (owner, client_id, None),
        (owner, client_id, [{"name": "Wedding", "event_date": "2026-11-30"}]),
        (other, other_client, None),
    ):
        booking = booking_payload(client, status="confirmed")
        if functions is not None:
            booking["functions"] = functions
        response = await account.post("/api/v1/bookings", json=booking)
        assert response.status_code == 201, response.text
    monkeypatch.setattr(assistant.clients, "studio_today", lambda ctx: date(2026, 12, 6))

    async def unexpected_provider(*args):
        pytest.fail("The monthly count should use the database without calling the model")

    monkeypatch.setattr(assistant, "draft_response", unexpected_provider)
    for question, expected in (
        ("मेरे इस महीने में कितना बुकिंग था", "इस महीने के लिए **1** पक्की बुकिंग दर्ज हैं।"),
        (
            "How many bookings did we have last month?",
            "Last month has **1** confirmed or completed bookings by event date.",
        ),
    ):
        result = await owner.post(CHAT, json={"message": question})
        assert result.status_code == 200
        assert result.json()["answer"] == expected


@pytest.mark.usefixtures("enable_assistant")
async def test_client_starter_prepares_proposal_without_provider(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)

    async def unexpected_provider(*args):
        pytest.fail("A simple client name should not need the provider")

    monkeypatch.setattr(assistant, "draft_response", unexpected_provider)
    result = await owner.post(CHAT, json={"message": "Add a client named Priya Sharma"})
    assert result.status_code == 200
    proposal = result.json()["proposal"]
    assert proposal["changes"] == [{"field": "name", "before": None, "after": "Priya Sharma"}]
    assert (await owner.get("/api/v1/clients")).json()["items"] == []

    await create_client_record(owner, "Priya Sharma")
    custom = await owner.post(CHAT, json={"message": "Find client Priya Sharma"})
    assert custom.status_code == 200
    assert "| Priya Sharma |" in custom.json()["answer"]


@pytest.mark.usefixtures("enable_assistant")
async def test_hindi_client_count_uses_all_studio_clients(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)
    other = await owner_with_studio(make_client, email="assistant-count-other@example.com")
    for name in ("Asha", "Priya", "Ravi"):
        await create_client_record(owner, name)
    await create_client_record(other, "Other studio")

    async def unexpected_provider(*args):
        pytest.fail("A client count should use the database directly")

    monkeypatch.setattr(assistant, "draft_response", unexpected_provider)
    result = await owner.post(CHAT, json={"message": "मेरे कितने क्लाइंट्स हैं मेरे को नंबर बताओ"})
    assert result.status_code == 200
    assert result.json()["answer"] == "आपके स्टूडियो में **3** क्लाइंट हैं।"


@pytest.mark.usefixtures("enable_assistant")
async def test_history_is_private_to_the_studio_member(make_client):
    owner = await owner_with_studio(make_client)
    other = await owner_with_studio(make_client, email="assistant-history-other@example.com")
    result = await owner.post(CHAT, json={"message": "How many clients do I have?"})
    assert result.status_code == 200
    history = await owner.get("/api/v1/assistant/history")
    assert history.status_code == 200
    assert history.headers["cache-control"] == "private, no-store"
    assert [row["answer"] for row in history.json()] == [result.json()["answer"]]
    assert (await other.get("/api/v1/assistant/history")).json() == []


@pytest.mark.usefixtures("enable_assistant")
async def test_enquiry_to_booking_and_plan_use_existing_services(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)

    async def draft(message, context, *args, **_):
        if message.startswith("Create a lead"):
            return Draft(answer="Review.", create=NewLead(kind="lead", name="Asha Patel"))
        if message.startswith("Convert"):
            lead = context["leads"][0]
            return Draft(
                answer="Review.",
                create=assistant.NewBooking(
                    kind="booking",
                    lead_id=uuid.UUID(lead["id"]),
                    title="Asha Patel wedding",
                    event_date=date(2030, 12, 1),
                    total_amount_paise=150000,
                ),
            )
        order = context["bookings"][0]
        if message.startswith("Mark the album"):
            return Draft(
                answer="Review.",
                create=assistant.UpdateDelivery(
                    kind="delivery status",
                    order_id=uuid.UUID(order["id"]),
                    deliverable_name="Wedding album",
                    status="ready",
                ),
            )
        if message.startswith("Record the advance"):
            assert (
                "payment screenshot shows: amount ₹500; paid on 2026-12-06; by UPI; reference UTR123"
                in message
            )
            return Draft(
                answer="Review.",
                create=assistant.RecordPayment(
                    kind="payment",
                    order_id=uuid.UUID(order["id"]),
                    amount_paise=50000,
                    method="upi",
                    paid_on=date(2026, 12, 6),
                ),
            )
        return Draft(
            answer="Review.",
            create=assistant.AddPaymentPlan(
                kind="payment plan",
                order_id=uuid.UUID(order["id"]),
                items=[
                    assistant.billing_schemas.PlanItemIn(label="Advance", amount_paise=50000),
                    assistant.billing_schemas.PlanItemIn(label="Balance", amount_paise=100000),
                ],
            ),
        )

    monkeypatch.setattr(assistant, "draft_response", draft)

    async def read(jpeg):
        assert jpeg.startswith(b"\xff\xd8")
        return PaymentFacts(
            is_payment=True,
            amount_rupees=500,
            paid_on=date(2026, 12, 6),
            method="upi",
            reference="UTR123",
            payer_name=None,
        )

    monkeypatch.setattr(assistant, "read_payment_image", read)

    async def confirm(message, **extra):
        proposed = await owner.post(CHAT, json={"message": message, **extra})
        assert proposed.status_code == 200, proposed.text
        token = proposed.json()["proposal"]["token"]
        response = await owner.post(APPLY, json={"token": token})
        assert response.status_code == 200, response.text
        return response.json()

    await confirm("Create a lead for Asha Patel")
    booked = await confirm("Convert lead Asha Patel to a booking")
    assert booked["links"][0]["url"].startswith("/bookings/")
    order_id = booked["links"][0]["url"].rsplit("/", 1)[1]
    await confirm("Create a payment plan for booking Asha Patel wedding")
    plan = await owner.get(f"/api/v1/billing/orders/{order_id}/payment-plan")
    assert plan.status_code == 200, plan.text
    assert [item["amount_paise"] for item in plan.json()["items"]] == [50000, 100000]
    paid = await confirm("Record the advance for booking Asha Patel wedding", image=_png())
    proof = await owner.put(f"/api/v1/billing/payments/{paid['payment_id']}/proof", json={"image": _png()})
    assert proof.status_code == 200 and proof.json()["has_proof"] is True
    plan = await owner.get(f"/api/v1/billing/orders/{order_id}/payment-plan")
    assert plan.json()["items"][0]["paid_paise"] == 50000
    path = f"/api/v1/bookings/{order_id}/deliverables"
    assert (await owner.post(path, json={"name": "Wedding album"})).status_code == 201
    await confirm("Mark the album ready on booking Asha Patel wedding")
    assert (await owner.get(path)).json()[0]["status"] == "ready"


@pytest.mark.usefixtures("enable_assistant")
async def test_date_block_and_quote_confirmation(make_client):
    owner = await owner_with_studio(make_client)
    pending = await owner.post(CHAT, json={"message": "Block date 2030-12-15"})
    assert pending.status_code == 200, pending.text
    proposal = pending.json()["proposal"]
    assert proposal["summary"] == "Block date"
    result = await owner.post(APPLY, json={"token": proposal["token"]})
    assert result.status_code == 200, result.text
    availability = await owner.post(CHAT, json={"message": "Check availability on 2030-12-15"})
    assert "1** capacity warnings" in availability.json()["answer"]
    whatsapp = await owner.post(CHAT, json={"message": "Send quote QT-MISSING on WhatsApp"})
    assert whatsapp.json()["proposal"] is None
    assert "couldn't find that document" in whatsapp.json()["answer"]


STREAM = "/api/v1/assistant/chat/stream"


def sse_events(body: str) -> list[tuple[str, dict[str, Any]]]:
    events = []
    for block in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((fields["event"], json.loads(fields["data"])))
    return events


@pytest.mark.usefixtures("enable_assistant")
async def test_stream_sends_the_answer_in_pieces_then_the_final_reply(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)
    seen_history: list[list[tuple[str, str]]] = []

    async def draft(message, context, allow_edit, language=None, *, history=(), on_answer=None, **_):
        seen_history.append(list(history))
        answer = f"Answer to {message}"
        if on_answer:
            for start in range(0, len(answer), 5):
                await on_answer(answer[start : start + 5])
        return Draft(answer=answer)

    monkeypatch.setattr(assistant, "draft_response", draft)
    response = await owner.post(STREAM, json={"message": "Show Priya's booking"})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-store, no-transform"
    events = sse_events(response.text)
    assert [name for name, _ in events[:-1]] == ["delta"] * (len(events) - 1)
    assert "".join(data["text"] for _, data in events[:-1]) == "Answer to Show Priya's booking"
    assert events[-1] == ("done", {**events[-1][1], "answer": "Answer to Show Priya's booking"})

    # The follow-up carries the earlier turn, from the history saved by the streamed reply.
    follow_up = await owner.post(STREAM, json={"message": "When is her Haldi?"})
    assert sse_events(follow_up.text)[-1][0] == "done"
    assert seen_history == [[], [("Show Priya's booking", "Answer to Show Priya's booking")]]
    history = (await owner.get("/api/v1/assistant/history")).json()
    assert [row["question"] for row in history] == ["Show Priya's booking", "When is her Haldi?"]


@pytest.mark.usefixtures("enable_assistant")
async def test_older_questions_go_as_a_summary_and_the_last_four_word_for_word(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)
    seen: list[tuple[list[tuple[str, str]], str | None]] = []

    async def draft(message, context, allow_edit, language=None, *, history=(), earlier=None, **_):
        seen.append((list(history), earlier))
        return Draft(answer=f"Answer to {message}. More detail.")

    monkeypatch.setattr(assistant, "draft_response", draft)
    for n in range(1, 8):
        assert (await owner.post(CHAT, json={"message": f"Question {n}"})).status_code == 200
    # Up to four earlier turns there is nothing older to summarise.
    assert [earlier for _, earlier in seen[:5]] == [None] * 5
    history, earlier = seen[-1]
    assert [q for q, _ in history] == ["Question 3", "Question 4", "Question 5", "Question 6"]
    assert history[-1] == ("Question 6", "Answer to Question 6. More detail.")
    assert earlier == "- Q: Question 1 | A: Answer to Question 1\n- Q: Question 2 | A: Answer to Question 2"


@pytest.mark.usefixtures("enable_assistant")
async def test_memory_stays_in_its_studio(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)
    seen_history: list[list[tuple[str, str]]] = []

    async def draft(message, context, allow_edit, language=None, *, history=(), **_):
        seen_history.append(list(history))
        return Draft(answer=f"Answer to {message}")

    monkeypatch.setattr(assistant, "draft_response", draft)
    assert (await owner.post(CHAT, json={"message": "Private question in studio A"})).status_code == 200
    second = await create_studio(owner, "Second Frame Studio")
    switched = await owner.put("/api/v1/auth/active-studio", json={"studio_id": second["id"]})
    assert switched.status_code == 200, switched.text
    assert (await owner.post(STREAM, json={"message": "Anything in studio B?"})).status_code == 200
    staff, _ = await add_member(owner, make_client, "assistant-memory-staff@example.com", "manager", "Mira")
    assert (await staff.post(CHAT, json={"message": "What about the manager?"})).status_code == 200
    assert seen_history == [[], [], []]


@pytest.mark.usefixtures("enable_assistant")
async def test_stream_errors_before_and_after_the_first_words(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)

    async def unavailable(*args, **_):
        raise ServiceUnavailableError("The assistant couldn't answer just now.", code="assistant_unavailable")

    monkeypatch.setattr(assistant, "draft_response", unavailable)
    before = await owner.post(STREAM, json={"message": "Summarize my week"})
    assert before.status_code == 503
    assert before.json()["error"]["code"] == "assistant_unavailable"

    async def cut_off(message, context, allow_edit, language=None, *, on_answer=None, **_):
        assert on_answer is not None
        await on_answer("Your week has")
        raise ServiceUnavailableError("The assistant couldn't answer just now.", code="assistant_unavailable")

    monkeypatch.setattr(assistant, "draft_response", cut_off)
    after = await owner.post(STREAM, json={"message": "Summarize my week"})
    assert after.status_code == 200
    assert sse_events(after.text) == [
        ("delta", {"text": "Your week has"}),
        (
            "error",
            {
                "status": 503,
                "code": "assistant_unavailable",
                "message": "The assistant couldn't answer just now.",
            },
        ),
    ]
    assert (await owner.get("/api/v1/assistant/history")).json() == []


async def test_stream_answers_database_questions_without_the_model(make_client, monkeypatch):
    owner = await owner_with_studio(make_client)

    async def unexpected(*args, **_):
        pytest.fail("A client count should use the database directly")

    monkeypatch.setattr(assistant, "draft_response", unexpected)
    response = await owner.post(STREAM, json={"message": "How many clients do I have?"})
    assert response.status_code == 200
    [(name, data)] = sse_events(response.text)
    assert name == "done" and "**0**" in data["answer"]


def _png() -> str:
    import base64

    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (40, 30), (20, 120, 90)).save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()
