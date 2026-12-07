import json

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
