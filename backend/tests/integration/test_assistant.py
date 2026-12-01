"""Exercise assistant edit guardrails without sending studio records to a provider."""

import asyncio
import uuid

import pytest
from pydantic import SecretStr

from app.core import security
from app.features.assistant import service as assistant
from app.features.assistant.schemas import Draft, Edit
from tests.helpers import ClientFactory, add_member, create_client_record, owner_with_studio

APPLY = "/api/v1/assistant/apply"
CHAT = "/api/v1/assistant/chat"
MESSAGE = {"message": "Change Priya Sharma's city to Jaipur"}


@pytest.fixture
def enable_assistant(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = assistant.get_settings().model_copy(
        update={"ai_provider": "anthropic", "anthropic_api_key": SecretStr("test-key")}
    )
    monkeypatch.setattr(assistant, "get_settings", lambda: settings)


def mock_edit(monkeypatch: pytest.MonkeyPatch, client_id: str, *, visible: bool = True) -> None:
    async def draft(message, context, allow_edit, language=None):
        assert any(row["id"] == client_id for row in context.get("clients", [])) == visible
        assert all("phone" not in row and "email" not in row for row in context.get("clients", []))
        return Draft(
            answer="Review the change.",
            edit=Edit(client_id=uuid.UUID(client_id), field="city", value="Jaipur"),
        )

    monkeypatch.setattr(assistant, "draft_response", draft)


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
