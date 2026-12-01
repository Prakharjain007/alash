"""Letterhead extras: the signature image on documents, quotation numbering, the default quotation
validity and the terms library (picked per quotation, frozen when sent, scoped to the studio)."""

from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import Any

from PIL import Image

from tests.conftest import Api, ClientFactory
from tests.helpers import booking_payload, create_client_record, manual_invoicing, owner_with_studio


def _png(width: int = 240, height: int = 80) -> bytes:
    """A plain synthetic image standing in for a scanned signature."""
    buf = BytesIO()
    Image.new("RGB", (width, height), (40, 36, 33)).save(buf, "PNG")
    return buf.getvalue()


async def _profile(owner: Api) -> dict[str, Any]:
    return dict((await owner.get("/api/v1/billing/profiles")).json()[0])


def _profile_body(profile: dict[str, Any], **changes: Any) -> dict[str, Any]:
    keys = (
        "name",
        "invoice_prefix",
        "next_invoice_number",
        "receipt_prefix",
        "next_receipt_number",
        "quote_prefix",
        "next_quote_number",
        "quote_valid_days",
        "is_default",
    )
    return {**{k: profile[k] for k in keys}, **changes}


async def _upload_signature(owner: Api, profile_id: str, data: bytes, content_type: str = "image/png") -> Any:
    ticket = await owner.post(
        f"/api/v1/billing/profiles/{profile_id}/signature/upload",
        json={"content_type": content_type, "size_bytes": len(data)},
    )
    assert ticket.status_code == 200, ticket.text
    body = ticket.json()
    put = await owner.put(
        body["upload_url"].replace("http://testserver", ""), content=data, headers=body["headers"]
    )
    assert put.status_code == 204, put.text
    return await owner.put(f"/api/v1/billing/profiles/{profile_id}/signature", json={"key": body["key"]})


async def _upload_quote(owner: Api, client_id: str, title: str = "Quote") -> dict[str, Any]:
    data = b"%PDF-1.7 made elsewhere"
    ticket = (
        await owner.post(
            "/api/v1/billing/quotations/upload",
            json={"size_bytes": len(data), "content_type": "application/pdf"},
        )
    ).json()
    await owner.put(
        ticket["upload_url"].replace("http://testserver", ""), content=data, headers=ticket["headers"]
    )
    created = await owner.post(
        "/api/v1/billing/quotations", json={"client_id": client_id, "title": title, "key": ticket["key"]}
    )
    assert created.status_code == 201, created.text
    return dict(created.json())


def _has_image(pdf: bytes) -> bool:
    return b"/Subtype /Image" in pdf


async def test_signature_prints_on_documents_and_can_be_removed(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    profile = await _profile(owner)
    assert profile["signature_url"] is None
    client_id = await create_client_record(owner)
    pay = await owner.post(
        "/api/v1/billing/payments",
        json={"client_id": client_id, "amount_paise": 500000, "method": "cash", "paid_on": "2026-11-20"},
    )
    assert pay.status_code == 201, pay.text
    receipt_url = f"/api/v1/billing/payments/{pay.json()['id']}/receipt"
    before = await owner.get(receipt_url)
    assert before.status_code == 200 and not _has_image(before.content)

    image = _png()
    saved = await _upload_signature(owner, profile["id"], image)
    assert saved.status_code == 200, saved.text
    url = saved.json()["signature_url"]
    assert (await owner.get(url.replace("http://testserver", ""))).content == image

    after = await owner.get(receipt_url)
    assert after.status_code == 200 and _has_image(after.content)

    # Replacing keeps one image; removing takes it off the documents.
    assert (await _upload_signature(owner, profile["id"], _png(300, 100))).status_code == 200
    removed = await owner.delete(f"/api/v1/billing/profiles/{profile['id']}/signature")
    assert removed.status_code == 200 and removed.json()["signature_url"] is None
    assert not _has_image((await owner.get(receipt_url)).content)


async def test_signature_on_invoice_order_and_quotation(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await manual_invoicing(owner)
    profile = await _profile(owner)
    assert (await _upload_signature(owner, profile["id"], _png())).status_code == 200
    client_id = await create_client_record(owner)
    booking = await owner.post("/api/v1/bookings", json=booking_payload(client_id, status="quoted"))
    assert booking.status_code == 201, booking.text
    order_id = booking.json()["id"]
    invoice = await owner.post(
        "/api/v1/billing/invoices",
        json={
            "client_id": client_id,
            "issue_date": "2026-11-20",
            "tax_mode": "none",
            "lines": [{"description": "Wedding coverage", "unit_price_paise": 10000000, "gst_rate": 0}],
        },
    )
    assert invoice.status_code == 201, invoice.text
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": order_id})).json()
    for url in (
        f"/api/v1/billing/invoices/{invoice.json()['id']}/pdf",
        f"/api/v1/billing/orders/{order_id}/pdf",
        f"/api/v1/billing/quotations/{q['id']}/versions/1/file",
    ):
        res = await owner.get(url)
        assert res.status_code == 200 and _has_image(res.content), url


async def test_signature_upload_checks(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    profile = await _profile(owner)
    bad = await _upload_signature(owner, profile["id"], b"<svg onload=alert(1)>" + b" " * 40)
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_image"
    elsewhere = await owner.put(
        f"/api/v1/billing/profiles/{profile['id']}/signature",
        json={"key": f"studios/x/signatures/{profile['id']}/a.png"},
    )
    assert elsewhere.status_code == 422 and elsewhere.json()["error"]["code"] == "invalid_upload"
    too_big = await owner.post(
        f"/api/v1/billing/profiles/{profile['id']}/signature/upload",
        json={"content_type": "image/png", "size_bytes": 2_000_000},
    )
    assert too_big.status_code == 422
    # Another studio's letterhead isn't reachable.
    other = await owner_with_studio(make_client, email="other@example.com")
    foreign = await other.post(
        f"/api/v1/billing/profiles/{profile['id']}/signature/upload",
        json={"content_type": "image/png", "size_bytes": 100},
    )
    assert foreign.status_code == 422 and foreign.json()["error"]["code"] == "invalid_profile"


async def test_quotation_numbers_per_letterhead(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    profile = await _profile(owner)
    assert (profile["quote_prefix"], profile["next_quote_number"]) == ("QT-", 1)
    client_id = await create_client_record(owner)
    first = await _upload_quote(owner, client_id, "First")
    second = await _upload_quote(owner, client_id, "Second")
    assert (first["number"], second["number"]) == ("QT-0001", "QT-0002")
    assert (await _profile(owner))["next_quote_number"] == 3

    changed = await owner.put(
        f"/api/v1/billing/profiles/{profile['id']}",
        json=_profile_body(await _profile(owner), quote_prefix="Q/26-", next_quote_number=10),
    )
    assert changed.status_code == 200, changed.text
    third = await _upload_quote(owner, client_id, "Third")
    assert third["number"] == "Q/26-0010"
    bad = await owner.put(
        f"/api/v1/billing/profiles/{profile['id']}",
        json=_profile_body(await _profile(owner), quote_prefix="QT #"),
    )
    assert bad.status_code == 422

    listed = (await owner.get("/api/v1/billing/quotations", params={"client_id": client_id})).json()
    assert {x["number"] for x in listed} == {"QT-0001", "QT-0002", "Q/26-0010"}
    share = await owner.post(
        "/api/v1/billing/shares", json={"document_type": "quotation", "document_id": third["id"]}
    )
    token = share.json()["url"].rsplit("/", 1)[-1]
    info = await make_client()
    assert (await info.get(f"/api/v1/share/{token}/info")).json()["number"] == "Q/26-0010"

    # Each studio counts on its own letterhead.
    other = await owner_with_studio(make_client, email="other@example.com")
    other_client = await create_client_record(other)
    assert (await _upload_quote(other, other_client))["number"] == "QT-0001"


async def test_quotation_validity_starts_from_letterhead(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    profile = await _profile(owner)
    assert profile["quote_valid_days"] == 30
    for days in (0, 366):
        bad = await owner.put(
            f"/api/v1/billing/profiles/{profile['id']}", json=_profile_body(profile, quote_valid_days=days)
        )
        assert bad.status_code == 422
    ok = await owner.put(
        f"/api/v1/billing/profiles/{profile['id']}", json=_profile_body(profile, quote_valid_days=45)
    )
    assert ok.status_code == 200 and ok.json()["quote_valid_days"] == 45
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id, status="quoted"))).json()
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": booking["id"]})).json()
    today = datetime.now(UTC).date()
    assert q["content"]["valid_until"] == (today + timedelta(days=45)).isoformat()
    assert q["number"] == "QT-0001"


async def _snippet(owner: Api, title: str, body: str) -> dict[str, Any]:
    res = await owner.post("/api/v1/billing/terms", json={"title": title, "body": body})
    assert res.status_code == 201, res.text
    return dict(res.json())


async def test_terms_library_crud_order_and_isolation(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    a = await _snippet(owner, "Cancellation", "Advance is not refundable.")
    b = await _snippet(owner, "Travel", "Outstation travel is extra.")
    c = await _snippet(owner, "Delivery", "Photos within 30 days.")
    listed = (await owner.get("/api/v1/billing/terms")).json()
    assert [x["title"] for x in listed] == ["Cancellation", "Travel", "Delivery"]

    reordered = await owner.put("/api/v1/billing/terms/order", json={"ids": [c["id"], a["id"], b["id"]]})
    assert reordered.status_code == 200 and [x["title"] for x in reordered.json()] == [
        "Delivery",
        "Cancellation",
        "Travel",
    ]
    partial = await owner.put("/api/v1/billing/terms/order", json={"ids": [a["id"], b["id"]]})
    assert partial.status_code == 422 and partial.json()["error"]["code"] == "terms_order_mismatch"

    edited = await owner.put(
        f"/api/v1/billing/terms/{b['id']}", json={"title": "Travel", "body": "Travel is extra."}
    )
    assert edited.status_code == 200 and edited.json()["body"] == "Travel is extra."
    empty = await owner.post("/api/v1/billing/terms", json={"title": " ", "body": "x"})
    assert empty.status_code == 422
    assert (await owner.delete(f"/api/v1/billing/terms/{c['id']}")).status_code == 204
    assert [x["id"] for x in (await owner.get("/api/v1/billing/terms")).json()] == [a["id"], b["id"]]

    # Another studio sees none of it and can't change it.
    other = await owner_with_studio(make_client, email="other@example.com")
    assert (await other.get("/api/v1/billing/terms")).json() == []
    assert (
        await other.put(f"/api/v1/billing/terms/{a['id']}", json={"title": "x", "body": "y"})
    ).status_code == 404
    assert (await other.delete(f"/api/v1/billing/terms/{a['id']}")).status_code == 404
    assert (
        await other.put("/api/v1/billing/terms/order", json={"ids": [a["id"], b["id"]]})
    ).status_code == 422
    assert (await owner.get("/api/v1/billing/terms")).json()[0]["body"] == "Advance is not refundable."


async def _complete(content: dict[str, Any]) -> dict[str, Any]:
    for prog in content["programs"]:
        prog["services"] = [{"count": 1, "name": "Candid Photographer"}]
    content["package_price_paise"] = content["package_price_paise"] or 10_000_000
    return content


async def test_terms_picked_per_quotation_and_frozen_when_sent(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    profile = await _profile(owner)
    await owner.put(
        f"/api/v1/billing/profiles/{profile['id']}",
        json=_profile_body(profile, quote_terms="Letterhead terms."),
    )
    a = await _snippet(owner, "Cancellation", "Advance is not refundable.")
    b = await _snippet(owner, "Travel", "Outstation travel is extra.\nStay is arranged by the host.")
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id, status="quoted"))).json()
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": booking["id"]})).json()
    content = await _complete(q["content"])
    assert content["terms_snippet_ids"] is None  # the letterhead's terms by default

    other = await owner_with_studio(make_client, email="other@example.com")
    foreign = await _snippet(other, "Theirs", "Not yours.")
    bad = await owner.put(
        f"/api/v1/billing/quotations/{q['id']}/draft",
        json={"content": {**content, "terms_snippet_ids": [foreign["id"]]}},
    )
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_terms"
    twice = await owner.put(
        f"/api/v1/billing/quotations/{q['id']}/draft",
        json={"content": {**content, "terms_snippet_ids": [a["id"], a["id"]]}},
    )
    assert twice.status_code == 422

    content["terms_snippet_ids"] = [b["id"], a["id"]]
    saved = await owner.put(f"/api/v1/billing/quotations/{q['id']}/draft", json={"content": content})
    assert saved.status_code == 200, saved.text
    draft_pdf = await owner.get(f"/api/v1/billing/quotations/{q['id']}/versions/1/file")
    assert draft_pdf.status_code == 200

    sent = await owner.post(f"/api/v1/billing/quotations/{q['id']}/sent")
    assert sent.status_code == 200, sent.text
    frozen = sent.json()["content"]
    expected = "Outstation travel is extra.\nStay is arranged by the host.\nAdvance is not refundable."
    assert frozen["terms"] == expected and frozen["terms_snippet_ids"] == [b["id"], a["id"]]

    # Editing or deleting a snippet later never changes what was sent.
    await owner.put(f"/api/v1/billing/terms/{a['id']}", json={"title": "Cancellation", "body": "Changed."})
    await owner.delete(f"/api/v1/billing/terms/{b['id']}")
    again = (await owner.get(f"/api/v1/billing/quotations/{q['id']}")).json()
    assert again["content"]["terms"] == expected
    assert (await owner.get(f"/api/v1/billing/quotations/{q['id']}/versions/1/file")).status_code == 200

    # A revision picks up the library as it is now (the deleted snippet drops out).
    revised = (await owner.post(f"/api/v1/billing/quotations/{q['id']}/revise", json={})).json()
    assert revised["current_version"] == 2
    resent = (await owner.post(f"/api/v1/billing/quotations/{q['id']}/sent")).json()
    assert resent["content"]["terms"] == "Changed."

    # With no snippets picked, the letterhead's terms are frozen, as before.
    client2 = await create_client_record(owner, "Kavya Rao")
    booking2 = (await owner.post("/api/v1/bookings", json=booking_payload(client2, status="quoted"))).json()
    q2 = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": booking2["id"]})).json()
    await owner.put(
        f"/api/v1/billing/quotations/{q2['id']}/draft", json={"content": await _complete(q2["content"])}
    )
    assert (await owner.post(f"/api/v1/billing/quotations/{q2['id']}/sent")).json()["content"][
        "terms"
    ] == "Letterhead terms."
