"""Quotations: itemised or total-only prices (Q4), validity with an expiry reminder and renewal (Q9),
and copying a quotation into another booking (Q12)."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, update

from app.database.session import session_factory
from app.features.billing.documents import expiry_reminders
from app.features.billing.models import Quotation
from app.features.notifications.models import Notification
from tests.conftest import Api, ClientFactory
from tests.helpers import booking_payload, create_client_record, owner_with_studio


def _today() -> date:
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


async def _booking(
    owner: Api, name: str = "Priya Sharma", title: str = "Priya & Arjun wedding"
) -> dict[str, Any]:
    client_id = await create_client_record(owner, name)
    created = await owner.post(
        "/api/v1/bookings", json=booking_payload(client_id, title=title, status="quoted", advance_paise=0)
    )
    assert created.status_code == 201, created.text
    return dict(created.json())


async def _ready_quote(owner: Api, order_id: str, **changes: Any) -> dict[str, Any]:
    """A complete draft: every program lists what's included, a discount and a chosen add-on."""
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": order_id})).json()
    content = q["content"]
    for prog in content["programs"]:
        prog["services"] = [{"count": 1, "name": "Candid Photographer"}]
    content["add_ons"] = [
        {"name": "Drone", "price_paise": 1_000_000, "included": True},
        {"name": "Photobook", "price_paise": 40_000, "unit": "per sheet"},
    ]
    content["notes"] = ["Travel by the host."]
    content.update(discount_mode="amount", discount_paise=1_000_000, gst_rate=18, tax_mode="exclusive")
    content.update(changes)
    saved = await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    assert saved.status_code == 200, saved.text
    return dict(saved.json())


async def _share(owner: Api, quotation_id: str) -> dict[str, Any]:
    res = await owner.post(
        "/api/v1/billing/shares", json={"document_type": "quotation", "document_id": quotation_id}
    )
    assert res.status_code == 200, res.text
    return dict(res.json())


def _token(share: dict[str, Any]) -> str:
    return str(share["url"].rsplit("/", 1)[1])


async def test_invoice_uses_family_accepted_price_after_a_newer_revision(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    settings = await owner.put("/api/v1/billing/settings", json={"auto_invoice_on_booking": False})
    assert settings.status_code == 200
    booking = await _booking(owner)
    quote = await _ready_quote(
        owner,
        booking["id"],
        package_price_paise=2_000_000,
        discount_paise=0,
        discount_mode="amount",
        tax_mode="none",
        gst_rate=0,
        add_ons=[],
    )
    quote_url = f"/api/v1/billing/quotations/{quote['id']}"
    first_share = await _share(owner, quote["id"])
    guest = await make_client()
    accepted = await guest.post(f"/api/v1/share/{_token(first_share)}/accept", json={"name": "Priya"})
    assert accepted.status_code == 200, accepted.text

    revised = await owner.post(quote_url + "/revise", json={"note": "Alternative package"})
    assert revised.status_code == 200, revised.text
    alternative = {**revised.json()["content"], "package_price_paise": 3_000_000}
    saved = await owner.put(quote_url + "/draft", json={"content": alternative})
    assert saved.status_code == 200, saved.text
    await _share(owner, quote["id"])
    lines = (await owner.get(quote_url + "/invoice-lines")).json()
    assert lines["lines"][0]["unit_price_paise"] == 2_000_000

    confirmed = await owner.post(f"/api/v1/bookings/{booking['id']}/confirm", json={})
    assert confirmed.status_code == 200, confirmed.text
    agreed = (await owner.get(quote_url)).json()
    assert agreed["accepted_version"] == 1
    invoice = await owner.post(
        "/api/v1/billing/invoices",
        json={
            "client_id": booking["client"]["id"],
            "order_id": booking["id"],
            "quotation_id": quote["id"],
            "issue_date": "2026-12-13",
            "tax_mode": lines["tax_mode"],
            "lines": lines["lines"],
        },
    )
    assert invoice.status_code == 201, invoice.text
    assert invoice.json()["total_paise"] == 2_000_000


async def test_total_only_default_follows_pdf_message_and_invoice_lines(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    settings = (await owner.get("/api/v1/billing/settings")).json()
    assert settings["quote_price_display"] == "itemised"
    # An older client that only sends the invoice switch keeps the price display.
    saved = await owner.put(
        "/api/v1/billing/settings",
        json={"auto_invoice_on_booking": True, "quote_price_display": "total_only"},
    )
    assert saved.status_code == 200 and saved.json()["quote_price_display"] == "total_only"
    kept = (await owner.put("/api/v1/billing/settings", json={"auto_invoice_on_booking": True})).json()
    assert kept["quote_price_display"] == "total_only"

    booking = await _booking(owner)
    q = await _ready_quote(owner, booking["id"])
    assert q["price_display"] == "total_only" and q["content"]["price_display"] is None
    preview = await owner.get(f"/api/v1/billing/quotations/{q['id']}/versions/1/file")
    assert preview.status_code == 200 and preview.content.startswith(b"%PDF-")

    share = await _share(owner, q["id"])
    message = share["message"]
    assert "Total: ₹2,95,000" in message and "Package" not in message and "Drone" not in message
    assert share["url"] in message

    # Sending froze the choice: changing the setting later doesn't change the sent version.
    await owner.put(
        "/api/v1/billing/settings", json={"auto_invoice_on_booking": True, "quote_price_display": "itemised"}
    )
    sent = (await owner.get(f"/api/v1/billing/quotations/{q['id']}")).json()
    assert sent["content"]["price_display"] == "total_only" and sent["price_display"] == "total_only"
    # The invoice gets one line for the whole amount: ₹2,50,000 - ₹10,000 + ₹10,000 add-on.
    lines = (await owner.get(f"/api/v1/billing/quotations/{q['id']}/invoice-lines")).json()
    assert [li["unit_price_paise"] for li in lines["lines"]] == [25_000_000]
    # The family's web page shows the same total (the web quote is drawn when the plan allows it).
    info = (await (await make_client()).get(f"/api/v1/share/{_token(share)}/info")).json()
    assert info["can_accept"] and not info["expired"]


async def test_quote_override_itemises_under_a_total_only_studio(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await owner.put(
        "/api/v1/billing/settings",
        json={"auto_invoice_on_booking": True, "quote_price_display": "total_only"},
    )
    booking = await _booking(owner)
    q = await _ready_quote(owner, booking["id"], price_display="itemised")
    assert q["price_display"] == "itemised"
    message = (await _share(owner, q["id"]))["message"]
    assert "- Package: ₹2,50,000" in message
    assert "- Discount: -₹10,000" in message and "- Drone: ₹10,000" in message
    assert "- GST 18%: ₹45,000" in message and "Total: ₹2,95,000" in message
    lines = (await owner.get(f"/api/v1/billing/quotations/{q['id']}/invoice-lines")).json()
    assert [li["unit_price_paise"] for li in lines["lines"]] == [24_000_000, 1_000_000]


async def test_validity_reminder_expiry_and_extend(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    booking = await _booking(owner)
    q = await _ready_quote(owner, booking["id"])
    # A draft's validity is set in the maker; it can't be extended before it is sent.
    early = await owner.post(
        f"/api/v1/billing/quotations/{q['id']}/extend", json={"valid_until": _today().isoformat()}
    )
    assert early.status_code == 422 and early.json()["error"]["code"] == "quotation_not_sent"
    share = await _share(owner, q["id"])
    sent = (await owner.get(f"/api/v1/billing/quotations/{q['id']}")).json()
    assert sent["valid_until"] == sent["content"]["valid_until"] and not sent["expired"]

    # Two days before the end, the studio is told once (the hourly job is idempotent).
    async with session_factory()() as db:
        await db.execute(
            update(Quotation).where(Quotation.id == q["id"]).values(valid_until=_today() + timedelta(days=2))
        )
        await db.commit()
        assert await expiry_reminders(db) == 1
        assert await expiry_reminders(db) == 0
        alerts = await db.scalar(
            select(func.count()).select_from(Notification).where(Notification.kind == "quotation_expiring")
        )
        assert alerts == 1
    nudge = await owner.post(f"/api/v1/billing/quotations/{q['id']}/expiry-reminder")
    assert nudge.status_code == 200, nudge.text
    body = nudge.json()
    assert body["whatsapp_url"].startswith("https://wa.me/") and "valid until" in body["message"]
    assert body["share_url"] == share["url"]

    # After the date the family sees it expired and can't accept; comments still reach the studio.
    async with session_factory()() as db:
        await db.execute(
            update(Quotation).where(Quotation.id == q["id"]).values(valid_until=_today() - timedelta(days=1))
        )
        await db.commit()
    family = await make_client()
    info = (await family.get(f"/api/v1/share/{_token(share)}/info")).json()
    assert info["expired"] and not info["can_accept"]
    refused = await family.post(f"/api/v1/share/{_token(share)}/accept", json={"name": "Priya"})
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "quotation_expired"
    assert (await owner.get(f"/api/v1/billing/quotations/{q['id']}")).json()["expired"]

    # The studio extends it: the family can accept again and a new reminder may follow.
    past = await owner.post(
        f"/api/v1/billing/quotations/{q['id']}/extend",
        json={"valid_until": (_today() - timedelta(days=3)).isoformat()},
    )
    assert past.status_code == 422
    later = (_today() + timedelta(days=1)).isoformat()
    extended = await owner.post(f"/api/v1/billing/quotations/{q['id']}/extend", json={"valid_until": later})
    assert extended.status_code == 200 and extended.json()["valid_until"] == later
    assert not extended.json()["expired"]
    info = (await family.get(f"/api/v1/share/{_token(share)}/info")).json()
    assert info["can_accept"] and info["valid_until"] == later
    accepted = await family.post(f"/api/v1/share/{_token(share)}/accept", json={"name": "Priya"})
    assert accepted.status_code == 200, accepted.text
    # Accepted quotes are never reminded about.
    async with session_factory()() as db:
        assert await expiry_reminders(db, datetime.now(UTC)) == 0


async def test_duplicate_into_another_booking(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    source_booking = await _booking(owner)
    q = await _ready_quote(owner, source_booking["id"], price_display="total_only")
    share = await _share(owner, q["id"])
    family = await make_client()
    await family.post(
        f"/api/v1/share/{_token(share)}/comments", json={"name": "Priya", "body": "Add a second album please"}
    )
    await family.post(f"/api/v1/share/{_token(share)}/accept", json={"name": "Priya"})

    target = await _booking(owner, "Kavya Rao", "Kavya & Dev wedding")
    copied = await owner.post(
        f"/api/v1/billing/quotations/{q['id']}/duplicate", json={"order_id": target["id"]}
    )
    assert copied.status_code == 201, copied.text
    out = copied.json()
    assert out["id"] != q["id"] and out["order_id"] == target["id"]
    assert out["editable"] and out["current_version"] == 1 and out["versions"][0]["sent_at"] is None
    assert out["client_comments"] == [] and out["client_accepted_version"] is None
    assert out["accepted_version"] is None
    content = out["content"]
    # Names and functions from the target booking; packages, add-ons, notes and design from the quote.
    assert (content["bride_name"], content["groom_name"]) == ("Kavya", "Dev")
    assert content["title"] == "Quotation for Kavya & Dev wedding"
    assert {p["function_id"] for p in content["programs"]} == {f["id"] for f in target["functions"]}
    assert all(p["services"] == [{"count": 1, "name": "Candid Photographer"}] for p in content["programs"])
    assert [a["name"] for a in content["add_ons"]] == ["Drone", "Photobook"]
    assert content["notes"] == ["Travel by the host."] and content["price_display"] == "total_only"
    assert content["layout"] == q["content"]["layout"]

    # The target now has an open draft: copying again is refused rather than overwriting it.
    again = await owner.post(
        f"/api/v1/billing/quotations/{q['id']}/duplicate", json={"order_id": target["id"]}
    )
    assert again.status_code == 409 and again.json()["error"]["code"] == "quotation_draft_open"

    # Another studio's booking or quotation is not found.
    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    theirs = await _booking(other, "Meera Iyer", "Meera & Kabir wedding")
    assert (
        await owner.post(f"/api/v1/billing/quotations/{q['id']}/duplicate", json={"order_id": theirs["id"]})
    ).status_code == 404
    assert (
        await other.post(f"/api/v1/billing/quotations/{q['id']}/duplicate", json={"order_id": theirs["id"]})
    ).status_code == 404
