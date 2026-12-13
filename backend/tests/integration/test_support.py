"""Help & FAQ: a studio member asks, the Studio Slate team answers from the admin area."""

from sqlalchemy import update

from app.database.session import session_factory
from app.features.auth.models import User
from tests.conftest import ClientFactory
from tests.helpers import owner_with_studio, pass_admin_mfa, register


async def test_a_question_reaches_the_admin_and_the_answer_comes_back(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    short = await owner.post("/api/v1/support/questions", json={"question": "help"})
    assert short.status_code == 422
    asked = await owner.post(
        "/api/v1/support/questions",
        json={"topic": "billing", "question": "How do I add GST to an old invoice?", "page": "/billing"},
    )
    assert asked.status_code == 201, asked.text
    assert asked.json()["status"] == "open" and asked.json()["answer"] is None

    other = await owner_with_studio(make_client, "other@example.com")
    assert (await other.get("/api/v1/support/questions")).json() == []
    # Studios can't reach the admin side; it looks like it doesn't exist.
    assert (await owner.get("/api/v1/admin/support")).status_code == 404

    admin = await make_client()
    await register(admin, "admin@example.com")
    async with session_factory()() as db:
        await db.execute(update(User).where(User.email == "admin@example.com").values(is_superadmin=True))
        await db.commit()
    await pass_admin_mfa(admin)
    (row,) = (await admin.get("/api/v1/admin/support", params={"status": "open"})).json()
    assert row["topic"] == "billing" and row["page"] == "/billing" and row["studio_name"]
    answered = await admin.post(
        f"/api/v1/admin/support/{row['id']}/answer",
        json={"answer": "Open the invoice and make a new version."},
    )
    assert answered.status_code == 200 and answered.json()["status"] == "answered"
    assert (await admin.get("/api/v1/admin/support", params={"status": "open"})).json() == []

    (mine,) = (await owner.get("/api/v1/support/questions")).json()
    assert mine["answer"].startswith("Open the invoice")
    alerts = (await owner.get("/api/v1/notifications")).json()
    assert any(n["kind"] == "support_answered" for n in alerts["items"])
    closed = await admin.patch(f"/api/v1/admin/support/{row['id']}", json={"status": "closed"})
    assert closed.json()["status"] == "closed"

    insights = (await admin.get("/api/v1/admin/insights")).json()
    assert len(insights["revenue_by_month"]) == 12 and insights["open_questions"] == 0
    assert sum(m["value"] for m in insights["signups_by_month"]) >= 2
    assert {s["name"] for s in insights["top_studios"]} >= {"Lens & Light Studio"}
    assert insights["least_active"] == []  # both studios are new: too early to call them inactive
    assert {"assistant_questions_30d", "faces_indexed_30d"} <= set(insights["ai"])
    assert (await owner.get("/api/v1/admin/insights")).status_code == 404
