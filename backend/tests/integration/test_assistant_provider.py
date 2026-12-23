import json
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx
import pytest
from pydantic import SecretStr

from app.core.errors import ServiceUnavailableError
from app.features.assistant import provider as assistant


async def test_sarvam_provider_preserves_indic_text(monkeypatch):
    settings = assistant.get_settings().model_copy(
        update={
            "assistant_provider": "sarvam",
            "sarvam_api_key": SecretStr("test-key"),
        }
    )
    monkeypatch.setattr(assistant, "get_settings", lambda: settings)
    client_type = httpx.AsyncClient

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://api.sarvam.ai/v1/chat/completions"
        assert request.headers["api-subscription-key"] == "test-key"
        body = json.loads(request.content)
        assert body["model"] == "sarvam-105b-conversations"
        assert "Tamil" in body["messages"][0]["content"]
        assert "வணக்கம்" in body["messages"][1]["content"]
        content = json.dumps({"answer": "வணக்கம்", "edit": None}, ensure_ascii=False)
        return httpx.Response(
            200, json={"choices": [{"finish_reason": "stop", "message": {"content": content}}]}
        )

    monkeypatch.setattr(
        assistant.httpx,
        "AsyncClient",
        lambda **kwargs: client_type(transport=httpx.MockTransport(respond), **kwargs),
    )
    draft = await assistant.draft_response("வணக்கம்", {}, False, "ta")
    assert draft.answer == "வணக்கம்" and draft.edit is None


@pytest.mark.parametrize("done_reason", ["stop", "length"])
async def test_ollama_structured_multilingual_reply(monkeypatch, done_reason):
    settings = assistant.get_settings().model_copy(
        update={"assistant_provider": "ollama", "ollama_assistant_model": "qwen3.5:4b"}
    )
    monkeypatch.setattr(assistant, "get_settings", lambda: settings)
    client_type = httpx.AsyncClient
    client_id = "7f131d00-a596-498a-bd9a-9a9a68ac21c5"

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url == "http://127.0.0.1:11434/api/chat"
        body = json.loads(request.content)
        assert body["model"] == "qwen3.5:4b"
        assert body["stream"] is False and body["think"] is False
        assert body["format"]["$defs"]["Edit"]["properties"]["field"]["enum"] == ["city", "company"]
        assert "Hindi" in body["messages"][0]["content"]
        assert "मुंबई" in body["messages"][1]["content"]
        content = json.dumps(
            {"answer": "बदलाव की पुष्टि करें।", "edit": {"client_id": client_id, "field": "city", "value": "मुंबई"}}
        )
        return httpx.Response(
            200, json={"done": True, "done_reason": done_reason, "message": {"content": content}}
        )

    monkeypatch.setattr(
        assistant.httpx,
        "AsyncClient",
        lambda **kwargs: client_type(transport=httpx.MockTransport(respond), **kwargs),
    )
    records = {"clients": [{"id": client_id, "title": "Alina", "city": "Pune"}]}
    if done_reason == "length":
        with pytest.raises(ServiceUnavailableError) as error:
            await assistant.draft_response("Alina का शहर मुंबई करें।", records, True, "hi")
        assert error.value.code == "assistant_unavailable"
    else:
        draft = await assistant.draft_response("Alina का शहर मुंबई करें।", records, True, "hi")
        assert draft.answer == "बदलाव की पुष्टि करें।"
        assert draft.edit and draft.edit.value == "मुंबई"


async def test_ollama_stream_delivers_only_answer_text(monkeypatch):
    settings = assistant.get_settings().model_copy(update={"assistant_provider": "ollama"})
    monkeypatch.setattr(assistant, "get_settings", lambda: settings)
    real_client = httpx.AsyncClient
    chunks = [
        {"done": False, "message": {"content": '{"answer":"आपके '}},
        {"done": False, "message": {"content": 'क्लाइंट पुणे में हैं।","edit":null}'}},
        {"done": True, "done_reason": "stop", "message": {"content": ""}},
    ]

    def respond(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content)["stream"] is True
        return httpx.Response(200, text="\n".join(json.dumps(chunk) for chunk in chunks))

    monkeypatch.setattr(
        assistant.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(respond), **kwargs),
    )
    deltas = []

    async def capture(text: str) -> None:
        deltas.append(text)

    draft = await assistant.draft_response("शहर बताओ", {}, False, "hi", on_answer=capture)
    assert len(deltas) == 2
    assert "".join(deltas) == draft.answer == "आपके क्लाइंट पुणे में हैं।"
    assert draft.edit is None


class _FakeStream:
    """Stands in for the SDK's beta message stream: yields text pieces, then the final message."""

    def __init__(self, pieces: list[str], stop_reason: str) -> None:
        self.pieces, self.stop_reason = pieces, stop_reason

    async def __aenter__(self) -> _FakeStream:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    @property
    async def text_stream(self) -> AsyncIterator[str]:
        for piece in self.pieces:
            yield piece

    async def get_final_message(self) -> SimpleNamespace:
        text = SimpleNamespace(type="text", text="".join(self.pieces))
        return SimpleNamespace(stop_reason=self.stop_reason, content=[text])


def _fake_anthropic(
    monkeypatch: pytest.MonkeyPatch, pieces: list[str], stop_reason: str = "end_turn"
) -> list[dict[str, Any]]:
    """Replaces the Anthropic client with one that streams `pieces`; returns the captured requests."""
    calls: list[dict[str, Any]] = []

    class Messages:
        def stream(self, **kwargs: Any) -> _FakeStream:
            calls.append(kwargs)
            return _FakeStream(pieces, stop_reason)

    class Client:
        def __init__(self, **kwargs: Any) -> None:
            self.beta = SimpleNamespace(messages=Messages())

        async def __aenter__(self) -> Client:
            return self

        async def __aexit__(self, *exc: object) -> None:
            return None

    monkeypatch.setattr(anthropic, "AsyncAnthropic", Client)
    settings = assistant.get_settings().model_copy(
        update={"assistant_provider": "anthropic", "anthropic_api_key": SecretStr("test-key")}
    )
    monkeypatch.setattr(assistant, "get_settings", lambda: settings)
    return calls


async def test_anthropic_streams_the_answer_and_sends_earlier_turns(monkeypatch):
    reply = json.dumps({"answer": "Her Haldi is on 12 Dec.", "edit": None, "create": None})
    calls = _fake_anthropic(monkeypatch, [reply[:14], reply[14:20], reply[20:]])
    pieces: list[str] = []

    async def on_answer(text: str) -> None:
        pieces.append(text)

    draft = await assistant.draft_response(
        "When is her Haldi?",
        {},
        False,
        history=[("Show Priya's booking", "Priya has a booking in December.")],
        on_answer=on_answer,
    )
    assert draft.answer == "Her Haldi is on 12 Dec."
    assert "".join(pieces) == draft.answer and len(pieces) > 1
    (request,) = calls
    assert request["model"] == "claude-haiku-5-5"
    assert request["betas"] == ["server-side-fallback-2026-07-01"]
    assert request["fallbacks"] == "default"
    assert request["output_config"] == {"effort": "low"}
    assert [message["role"] for message in request["messages"]] == ["user", "assistant", "user"]
    assert json.loads(request["messages"][0]["content"]) == {"question": "Show Priya's booking"}
    assert json.loads(request["messages"][-1]["content"])["question"] == "When is her Haldi?"


async def test_anthropic_incomplete_stream_is_unavailable(monkeypatch):
    _fake_anthropic(monkeypatch, ['{"answer": "Half'], stop_reason="max_tokens")
    with pytest.raises(ServiceUnavailableError) as error:
        await assistant.draft_response("Summarize", {}, False)
    assert error.value.code == "assistant_unavailable"


def _broken_ollama(monkeypatch) -> list[str]:
    """Makes every Ollama call fail with a 500; returns the URLs it was asked for."""
    seen: list[str] = []
    client_type = httpx.AsyncClient

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(500, json={"error": "model crashed"})

    monkeypatch.setattr(
        assistant.httpx,
        "AsyncClient",
        lambda **kwargs: client_type(transport=httpx.MockTransport(respond), **kwargs),
    )
    return seen


async def test_qwen_first_then_the_cloud_fallback(monkeypatch):
    reply = json.dumps({"answer": "Two bookings this week.", "edit": None, "create": None})
    calls = _fake_anthropic(monkeypatch, [reply])
    settings = assistant.get_settings().model_copy(
        update={
            "assistant_provider": "ollama",
            "assistant_cloud_fallback_model": "claude-haiku-5-5",
            "anthropic_api_key": SecretStr("test-key"),
        }
    )
    monkeypatch.setattr(assistant, "get_settings", lambda: settings)
    seen = _broken_ollama(monkeypatch)
    draft = await assistant.draft_response("Summarize my week", {}, False)
    assert draft.answer == "Two bookings this week."
    assert seen and seen[0].endswith("/api/chat")  # Qwen was asked first
    (request,) = calls
    assert request["model"] == "claude-haiku-5-5"


async def test_qwen_alone_without_a_fallback(monkeypatch):
    calls = _fake_anthropic(monkeypatch, ["{}"])
    settings = assistant.get_settings().model_copy(
        update={"assistant_provider": "ollama", "anthropic_api_key": SecretStr("test-key")}
    )
    monkeypatch.setattr(assistant, "get_settings", lambda: settings)
    _broken_ollama(monkeypatch)
    with pytest.raises(ServiceUnavailableError):
        await assistant.draft_response("Summarize my week", {}, False)
    assert calls == []
    assert assistant.cloud_fallback(settings) is None
