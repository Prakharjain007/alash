from tests.conftest import ClientFactory
from tests.helpers import (
    add_member,
    booking_payload,
    create_client_record,
    manual_invoicing,
    owner_with_studio,
)


async def _studio_with_records(owner, staff_id: str | None = None, *, with_gallery: bool = True) -> dict:  # type: ignore[no-untyped-def]
    await manual_invoicing(owner)
    profile = (await owner.get("/api/v1/billing/profiles")).json()[0]
    body = {
        **{k: profile[k] for k in ("name", "invoice_prefix", "receipt_prefix")},
        "state_code": "23",
        "is_default": True,
    }
    assert (await owner.put(f"/api/v1/billing/profiles/{profile['id']}", json=body)).status_code == 200
    client_id = await create_client_record(owner, "Priya Sharma")
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    if staff_id:  # a second booking the staff member works on
        payload = booking_payload(client_id, title="Priya & Kabir reception")
        payload["functions"][0]["staff_ids"] = [staff_id]
        assigned = await owner.post("/api/v1/bookings", json={**payload, "acknowledge_clashes": True})
        assert assigned.status_code == 201, assigned.text
        booking["assigned_id"] = assigned.json()["id"]
    invoice = (
        await owner.post(
            "/api/v1/billing/invoices",
            json={
                "client_id": client_id,
                "order_id": booking["id"],
                "issue_date": "2026-11-10",
                "lines": [{"description": "Wedding photography", "unit_price_paise": 1000000}],
            },
        )
    ).json()
    if with_gallery:
        await owner.get(f"/api/v1/galleries/orders/{booking['id']}")
    return {"client_id": client_id, "booking": booking, "invoice": invoice}


async def test_search_finds_each_kind(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    made = await _studio_with_records(owner)
    res = await owner.get("/api/v1/search", params={"q": "priya"})
    assert res.status_code == 200, res.text
    hits = res.json()
    assert [c["id"] for c in hits["clients"]] == [made["client_id"]]
    assert [b["id"] for b in hits["bookings"]] == [made["booking"]["id"]]
    assert hits["invoices"][0]["id"] == made["invoice"]["id"]  # by client name
    assert hits["galleries"][0]["order_id"] == made["booking"]["id"]

    unrelated_title = await owner.post(
        "/api/v1/bookings",
        json={**booking_payload(made["client_id"], title="Evening reception"), "acknowledge_clashes": True},
    )
    assert unrelated_title.status_code == 201, unrelated_title.text
    by_client = (await owner.get("/api/v1/search", params={"q": "Priya Sharma"})).json()
    assert unrelated_title.json()["id"] in {booking["id"] for booking in by_client["bookings"]}

    by_number = (await owner.get("/api/v1/search", params={"q": made["invoice"]["number"]})).json()
    assert [i["title"] for i in by_number["invoices"]] == [made["invoice"]["number"]]
    by_phone = (await owner.get("/api/v1/search", params={"q": "98123 45678"})).json()
    assert [c["id"] for c in by_phone["clients"]] == [made["client_id"]]
    # LIKE wildcards are matched literally.
    assert (await owner.get("/api/v1/search", params={"q": "%%"})).json()["clients"] == []
    short = await owner.get("/api/v1/search", params={"q": "p"})
    assert short.status_code == 422 and short.json()["error"]["code"] == "query_too_short"


async def test_search_permissions_and_isolation(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    staff, membership_id = await add_member(owner, make_client, "photo@example.com", "photographer", "Aman")
    made = await _studio_with_records(owner, membership_id)
    seen = (await staff.get("/api/v1/search", params={"q": "priya"})).json()
    assert seen["clients"] == [] and seen["invoices"] == [] and seen["quotations"] == []
    assert seen["galleries"] == []
    # Only the booking they are assigned to, without the client's details.
    assert [b["id"] for b in seen["bookings"]] == [made["booking"]["assigned_id"]]
    assert seen["bookings"][0]["subtitle"] is None and seen["bookings"][0]["client_id"] is None
    assert len((await owner.get("/api/v1/search", params={"q": "priya"})).json()["bookings"]) == 2

    # A locked billing passcode hides invoices, even from the owner.
    assert (await owner.put("/api/v1/billing/lock/passcode", json={"passcode": "4321"})).status_code == 200
    await owner.post("/api/v1/billing/lock/lock")
    locked = (await owner.get("/api/v1/search", params={"q": "priya"})).json()
    assert locked["invoices"] == [] and locked["clients"] != []

    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    theirs = (await other.get("/api/v1/search", params={"q": "priya"})).json()
    assert all(theirs[k] == [] for k in ("clients", "bookings", "invoices", "quotations", "galleries"))


async def test_ai_search_sources_are_scoped_and_selected(make_client, monkeypatch):
    from app.core.config import get_settings
    from app.features.assistant.schemas import GroundedDraft
    from app.features.search import answers

    owner = await owner_with_studio(make_client)
    own = await create_client_record(owner, "Maya Orchid")
    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    await create_client_record(other, "Maya Secret")
    monkeypatch.setattr(get_settings(), "assistant_provider", "ollama")

    async def draft(_question, context, allow_edit, _language, *, studio_search):
        assert studio_search and not allow_edit
        records = context["records"]
        assert all("Maya Secret" not in row["details"] for row in records)
        chosen = next(row for row in records if row["title"] == "Maya Orchid")
        return GroundedDraft(answer="Maya Orchid is a client.", sources=[int(chosen["source"])])

    monkeypatch.setattr(answers, "draft_response", draft)
    res = await owner.post("/api/v1/search/answer", json={"message": "What client records mention Maya?"})
    assert res.status_code == 200, res.text
    assert res.json()["sources"] == [{"title": "Maya Orchid", "href": f"/clients/{own}"}]


async def test_ai_search_finance_checks_live_billing_lock(make_client):
    owner = await owner_with_studio(make_client)
    made = await _studio_with_records(owner, with_gallery=False)
    payment = await owner.post(
        "/api/v1/billing/payments",
        json={
            "invoice_id": made["invoice"]["id"],
            "amount_paise": 500000,
            "method": "cash",
            "paid_on": "2026-11-12",
        },
    )
    assert payment.status_code == 201, payment.text
    expense = await owner.post(
        "/api/v1/billing/expenses",
        json={
            "category": "travel",
            "amount_paise": 150000,
            "spent_on": "2026-11-15",
        },
    )
    assert expense.status_code == 201, expense.text
    question = {"message": "What was our cash flow from 2026-11-01 to 2026-11-30?"}
    res = await owner.post("/api/v1/search/answer", json=question)
    assert res.status_code == 200, res.text
    assert "11,800.00" in res.json()["answer"]
    assert "3,500.00" in res.json()["answer"]
    assert res.json()["sources"][0]["href"] == "/billing"

    assert (await owner.put("/api/v1/billing/lock/passcode", json={"passcode": "4321"})).status_code == 200
    await owner.post("/api/v1/billing/lock/lock")
    res = await owner.post("/api/v1/search/answer", json=question)
    assert "unlock" in res.json()["answer"]
    assert res.json()["sources"] == []


async def test_ai_search_lists_who_still_owes(make_client):
    owner = await owner_with_studio(make_client)
    made = await _studio_with_records(owner, with_gallery=False)
    other = await owner_with_studio(make_client, email="dues-other@example.com")
    await _studio_with_records(other, with_gallery=False)  # another studio's debtor never shows
    paid = await owner.post(
        "/api/v1/billing/payments",
        json={
            "invoice_id": made["invoice"]["id"],
            "amount_paise": 500000,
            "method": "cash",
            "paid_on": "2026-11-12",
        },
    )
    assert paid.status_code == 201, paid.text

    res = await owner.post("/api/v1/search/answer", json={"message": "Who still owes us money?"})

    assert res.status_code == 200, res.text
    answer = res.json()["answer"]
    assert "1 client owes" in answer and "Priya Sharma" in answer and "6,800.00" in answer
    assert res.json()["sources"][0]["href"] == f"/clients/{made['client_id']}"


async def test_pgvector_retrieval_scopes_and_invalidates_embeddings(make_client, monkeypatch):
    import pytest
    from pydantic import AnyHttpUrl
    from sqlalchemy import text

    from app.core.config import get_settings
    from app.database.session import session_factory
    from app.features.search import retrieval

    owner = await owner_with_studio(make_client)
    own = await create_client_record(owner, "Ada Violet")
    other = await owner_with_studio(make_client, "vector-other@example.com", "Other Studio")
    await create_client_record(other, "Cross Tenant")
    settings = get_settings()
    monkeypatch.setattr(settings, "assistant_provider", "off")
    monkeypatch.setattr(settings, "search_embedding_url", AnyHttpUrl("http://127.0.0.1:11434"))

    async def embed(inputs):
        return [
            ([1.0, 0.0] if "Ada " in item or "watermelon" in item or "Cross Tenant" in item else [0.0, 1.0])
            + [0.0] * (retrieval.DIMENSIONS - 2)
            for item in inputs
        ]

    monkeypatch.setattr(retrieval, "embeddings", embed)
    async with session_factory()() as db:
        if not await retrieval.vectors_ready(db):
            pytest.skip("PostgreSQL server has no pgvector extension")
        assert await retrieval.refresh_vectors(db) >= 2

    question = {"message": "What studio records mention watermelon?"}
    result = await owner.post("/api/v1/search/answer", json=question)
    assert result.status_code == 200, result.text
    assert result.json()["sources"] == [{"title": "Ada Violet", "href": f"/clients/{own}"}]

    async with session_factory()() as db:
        await db.execute(text("UPDATE clients SET full_name = 'Ada Indigo' WHERE id = :id"), {"id": own})
        await db.commit()
        stale = await owner.post("/api/v1/search/answer", json=question)
        assert stale.json()["sources"] == []
        assert await retrieval.refresh_vectors(db) >= 1
    refreshed = await owner.post("/api/v1/search/answer", json=question)
    assert refreshed.json()["sources"][0]["title"] == "Ada Indigo"


async def test_ai_search_never_retrieves_unassigned_event_functions(make_client, monkeypatch):
    from app.core.config import get_settings

    owner = await owner_with_studio(make_client)
    staff, member = await add_member(owner, make_client, "crew-search@example.com", "photographer", "Aman")
    client = await create_client_record(owner, "Privacy Fixture")
    booking = booking_payload(client)
    booking["functions"][0]["staff_ids"] = [member]
    booking["functions"][0]["venue"] = "Assigned Oak Hall"
    booking["functions"][1]["venue"] = "Restricted Juniper Hall"
    res = await owner.post("/api/v1/bookings", json=booking)
    assert res.status_code == 201, res.text
    monkeypatch.setattr(get_settings(), "assistant_provider", "off")

    visible = await staff.post("/api/v1/search/answer", json={"message": "Which event is in Oak Hall?"})
    hidden = await staff.post("/api/v1/search/answer", json={"message": "Which event is in Juniper?"})
    assert visible.status_code == hidden.status_code == 200
    assert visible.json()["sources"]
    assert hidden.json()["sources"]  # The shared word 'event' can match the one visible function.
    assert all(source in visible.json()["sources"] for source in hidden.json()["sources"])
