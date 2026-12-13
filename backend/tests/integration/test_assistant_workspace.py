"""Authenticated checks for assistant chats and contextual page entry points."""

from tests.helpers import booking_payload, create_client_record, owner_with_studio

BASE = "/api/v1/assistant"


async def test_chat_threads_scope_messages_feedback_and_reviews(make_client):
    owner = await owner_with_studio(make_client)
    other = await owner_with_studio(make_client, email="other-workspace@example.com")
    first = (await owner.post(f"{BASE}/threads")).json()["id"]
    second = (await owner.post(f"{BASE}/threads")).json()["id"]
    thread_path = f"{BASE}/threads/{first}"
    history_path = f"{BASE}/history"

    renamed = await owner.patch(thread_path, json={"title": "December bookings", "pinned": True})
    assert (renamed.json()["title"], renamed.json()["pinned"]) == ("December bookings", True)
    assert (await owner.get(f"{BASE}/threads")).json()[0]["id"] == first
    assert (await other.get(f"{BASE}/threads")).json() == []
    assert (await other.get(history_path, params={"thread_id": first})).status_code == 404
    assert (await other.patch(thread_path, json={"title": "Changed"})).status_code == 404
    assert (await other.delete(thread_path)).status_code == 404
    assert (
        await other.post(f"{BASE}/chat", json={"message": "How many clients do I have?", "thread_id": first})
    ).status_code == 404

    result = await owner.post(
        f"{BASE}/chat", json={"message": "Add a client named Asha Rao", "thread_id": first}
    )
    assert result.status_code == 200
    saved = result.json()
    token = saved["proposal"]["token"]
    assert (await owner.get("/api/v1/clients")).json()["items"] == []
    assert (await owner.get(history_path)).json() == []
    assert (await owner.get(history_path, params={"thread_id": second})).json() == []
    feedback = f"{history_path}/{saved['exchange_id']}/feedback"
    assert (await other.put(feedback, json={"value": "unhelpful"})).status_code == 404
    assert (await owner.put(feedback, json={"value": "unhelpful"})).status_code == 204
    assert (await owner.put(feedback, json={"value": "helpful"})).status_code == 204
    (exchange,) = (await owner.get(history_path, params={"thread_id": first})).json()
    assert exchange["feedback"] == "helpful"
    assert exchange["actions"][0]["status"] == "pending"

    archived = await owner.patch(thread_path, json={"archived": True})
    assert archived.json()["archived"] and not archived.json()["pinned"]
    assert (await owner.delete(thread_path)).status_code == 204
    assert (await owner.post(f"{BASE}/apply", json={"token": token})).status_code == 404
    assert (await owner.get("/api/v1/clients")).json()["items"] == []


async def test_attached_record_scopes_answer_and_preserves_source(make_client):
    owner = await owner_with_studio(make_client)
    other = await owner_with_studio(make_client, email="other-record@example.com")
    own_id = await create_client_record(owner, "Asha Rao")
    foreign_id = await create_client_record(other, "Asha Rao")
    body = {"message": "Summarize this client", "record": {"kind": "client", "id": own_id}}
    response = await owner.post(f"{BASE}/chat", json=body)
    assert response.status_code == 200
    reply = response.json()
    assert "Asha Rao" in reply["answer"]
    assert reply["links"][0]["url"] == f"/clients/{own_id}"
    history = (await owner.get(f"{BASE}/history")).json()
    assert history[-1]["links"] == reply["links"]
    body["record"]["id"] = foreign_id
    assert (await owner.post(f"{BASE}/chat", json=body)).status_code == 404


async def test_documentation_and_chart_use_deterministic_tools(make_client):
    owner = await owner_with_studio(make_client)
    help_result = await owner.post(f"{BASE}/chat", json={"message": "Explain the photo selection policy"})
    assert help_result.status_code == 200
    assert help_result.json()["links"][0]["url"] == "/faq#photos"
    result = await owner.post(f"{BASE}/chat", json={"message": "Compare revenue across six months"})
    assert result.status_code == 200
    reply = result.json()
    assert reply["route"] == "direct"
    assert [point["value"] for point in reply["chart"]["points"]] == [0] * 6
    assert reply["exchange_id"] is None


async def test_booking_and_invoice_entry_points_keep_private_fields_out_of_chat(make_client):
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    booking = await owner.post("/api/v1/bookings", json=booking_payload(client_id))
    assert booking.status_code == 201, booking.text
    booking_id = booking.json()["id"]
    summary = await owner.post(
        f"{BASE}/chat",
        json={"message": "Summarize this booking", "record": {"kind": "booking", "id": booking_id}},
    )
    assert summary.status_code == 200, summary.text
    assert "Wedding" in summary.json()["answer"]
    assert "+919811111111" not in summary.text
    assert summary.json()["links"][0]["url"] == f"/bookings/{booking_id}"

    invoice = await owner.post(
        "/api/v1/billing/invoices",
        json={
            "client_id": client_id,
            "issue_date": "2026-11-10",
            "tax_mode": "none",
            "lines": [{"description": "Wedding photography", "unit_price_paise": 200_000}],
        },
    )
    assert invoice.status_code == 201, invoice.text
    invoice_id = invoice.json()["id"]
    body = {"message": "Summarize this invoice", "record": {"kind": "invoice", "id": invoice_id}}
    assert (await owner.put("/api/v1/billing/lock/passcode", json={"passcode": "4321"})).status_code == 200
    await owner.post("/api/v1/billing/lock/lock")
    locked = await owner.post(f"{BASE}/chat", json=body)
    assert locked.status_code == 403 and locked.json()["error"]["code"] == "billing_locked"
    await owner.post("/api/v1/billing/lock/unlock", json={"passcode": "4321"})
    opened = await owner.post(f"{BASE}/chat", json=body)
    assert opened.status_code == 200, opened.text
    assert opened.json()["links"][0]["url"] == f"/billing/invoices/{invoice_id}"
    assert opened.json()["exchange_id"] is None
