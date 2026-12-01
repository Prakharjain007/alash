import json

import httpx
from pydantic import SecretStr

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
