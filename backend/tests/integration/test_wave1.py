"""Wave 1 (docs/research/pixaconnect-gap-plan.md): best first and highlights, love score,
download sizes, the delivered upload lock, VIP people, the studio QR and quotation accept."""

import base64
import json
from urllib.parse import parse_qs, urlparse

from PIL import Image, ImageDraw, ImageFilter

from app.features.media.processing import sharpness
from tests.conftest import Api, ClientFactory
from tests.helpers import add_member, booking_payload, create_client_record, owner_with_studio
from tests.integration.test_gallery import _gallery_with_photos
from tests.integration.test_media import jpeg, upload
from tests.integration.test_quotations import _upload


def _token_payload(url: str) -> dict[str, object]:
    token = url.rsplit("/", 1)[1].removesuffix(".webp")
    encoded = token.rsplit(".", 1)[0]
    return json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))  # type: ignore[no-any-return]


def test_sharpness_ranks_crisp_above_soft() -> None:
    image = Image.new("RGB", (1600, 1200), "white")
    draw = ImageDraw.Draw(image)
    for x in range(0, 1600, 14):
        draw.line([(x, 0), (x, 1200)], fill="black", width=2)
    crisp, soft = sharpness(image), sharpness(image.filter(ImageFilter.GaussianBlur(6)))
    assert crisp > 0.6 > 0.3 > soft
    assert sharpness(Image.new("RGB", (640, 480), "grey")) == 0.0


async def _couple(make_client: ClientFactory, gallery: dict) -> tuple[Api, str]:  # type: ignore[type-arg]
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    couple = await make_client()
    code = gallery["code"]
    assert (
        await couple.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    ).status_code == 204
    return couple, code


async def test_best_first_highlights_love_score_and_sizes(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _gallery_with_photos(owner)
    couple, code = await _couple(make_client, gallery)
    meta = (await couple.get(f"/api/v1/g/{code}")).json()
    assert meta["highlights"] == []  # off until the studio turns it on
    folder_id = meta["folders"][0]["id"]
    page = (await couple.get(f"/api/v1/g/{code}/folders/{folder_id}/photos")).json()
    ids = [p["id"] for p in page["items"]]
    await couple.put(f"/api/v1/g/{code}/picks/{ids[2]}", json={"mark": "important", "comment": "Cover"})
    await couple.put(f"/api/v1/g/{code}/picks/{ids[1]}", json={"mark": "removed"})

    order_id = gallery["order_id"]
    updated = (await owner.patch(f"/api/v1/galleries/orders/{order_id}", json={"best_first": True})).json()
    assert updated["best_first"] is True
    page = (await couple.get(f"/api/v1/g/{code}/folders/{folder_id}/photos")).json()
    # Folder pages order by sharpness only, so the order doesn't move while the family picks.
    # Highlights follow the love score: loved first, removed last.
    order = [p["id"] for p in page["items"]]
    assert sorted(order) == sorted(ids)
    await couple.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": "selected"})
    page = (await couple.get(f"/api/v1/g/{code}/folders/{folder_id}/photos")).json()
    assert [p["id"] for p in page["items"]] == order
    await couple.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": None})
    highlights = (await couple.get(f"/api/v1/g/{code}")).json()["highlights"]
    assert [h["id"] for h in highlights] == [ids[2], ids[0], ids[1]]

    loved = (await owner.get(f"/api/v1/analytics/orders/{order_id}")).json()["most_loved"]
    assert loved[0]["filename"] == "IMG_2.jpg" and loved[0]["important"] == 1 and loved[0]["comments"] == 1
    assert all(row["score"] > 0 for row in loved)  # the removed photo isn't listed

    social = (
        await couple.get(f"/api/v1/g/{code}/photos/{ids[0]}/download", params={"size": "social"})
    ).json()
    assert _token_payload(social["url"])["s"] == 1080
    web = (await couple.get(f"/api/v1/g/{code}/photos/{ids[0]}/download", params={"size": "web"})).json()
    assert "s" not in _token_payload(web["url"])
    loved = (await owner.get(f"/api/v1/analytics/orders/{order_id}")).json()["most_loved"]
    assert any(row["downloads"] == 2 for row in loved)

    # An expired gallery shows no folders, highlights or cover, even to a visitor already in.
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import update

    from app.database.session import session_factory
    from app.features.gallery.models import Gallery

    async with session_factory()() as db:
        await db.execute(
            update(Gallery)
            .where(Gallery.code == code)
            .values(expires_at=datetime.now(UTC) - timedelta(days=1))
        )
        await db.commit()
    expired = (await couple.get(f"/api/v1/g/{code}")).json()
    assert expired["expired"] and expired["folders"] == [] and expired["highlights"] == []
    assert expired["cover_url"] is None and expired["me"]["kind"] == "selector"


async def test_delivered_lock_stops_staff_uploads_only(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    photographer, membership_id = await add_member(owner, make_client, "p@example.com", "photographer", "P")
    payload = booking_payload(await create_client_record(owner))
    payload["functions"][0]["staff_ids"] = [membership_id]
    booking = (await owner.post("/api/v1/bookings", json=payload)).json()
    folder = (await photographer.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]
    locked = await owner.patch(f"/api/v1/galleries/orders/{booking['id']}", json={"uploads_locked": True})
    assert locked.json()["uploads_locked"] is True
    blocked = await photographer.post(
        f"/api/v1/media/folders/{folder['id']}/uploads",
        json={"files": [{"filename": "IMG_9.jpg", "size_bytes": 10, "content_type": "image/jpeg"}]},
    )
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "uploads_locked"
    assert (await upload(owner, folder["id"], jpeg(), "IMG_OWNER.jpg"))["status"] == "ready"
    # staff can't change gallery settings, so they can't unlock it themselves
    unlock = await photographer.patch(
        f"/api/v1/galleries/orders/{booking['id']}", json={"uploads_locked": False}
    )
    assert unlock.status_code in (403, 404)


async def test_studio_qr_lists_only_opted_in_live_events(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    qr = (await owner.get("/api/v1/studio-qr")).json()
    assert len(qr["code"]) == 8 and qr["url"].endswith(f"/s/{qr['code']}") and qr["events_listed"] == 0
    assert (await owner.get("/api/v1/studio-qr")).json()["code"] == qr["code"]  # stable
    svg = await owner.get("/api/v1/studio-qr/qr.svg")
    assert svg.headers["content-type"].startswith("image/svg+xml")

    gallery, _ = await _gallery_with_photos(owner, 1)
    order_id = gallery["order_id"]
    visitor = await make_client()
    url = f"/api/v1/s/{qr['code']}"
    arjun = {"q": "arj"}  # the test booking is "Priya & Arjun wedding"
    assert (await visitor.get(url, params=arjun)).json()["events"] == []  # not opted in
    await owner.patch(f"/api/v1/galleries/orders/{order_id}", json={"on_studio_qr": True})
    assert (await visitor.get(url, params=arjun)).json()["events"] == []  # face search still off
    await owner.patch(f"/api/v1/galleries/orders/{order_id}", json={"ai_enabled": True})
    # Couples' names are never listed: no search, or under 3 letters, shows nothing.
    page = (await visitor.get(f"/api/v1/s/{qr['code'].lower()}")).json()
    assert page["studio_name"] and page["events"] == []
    assert (await visitor.get(url, params={"q": "ar"})).json()["events"] == []
    found = (await visitor.get(url, params=arjun)).json()["events"]
    assert [e["guest_code"] for e in found] == [gallery["guest_code"]]
    assert (await visitor.get(url, params={"q": "riy"})).json()["events"] == []  # word starts only
    assert (await visitor.get(url, params={"q": "a%_"})).json()["events"] == []  # wildcards are literal
    assert (await owner.get("/api/v1/studio-qr")).json()["events_listed"] == 1
    missing = await visitor.get("/api/v1/s/ZZZZZZZZ")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "studio_qr_not_found"


async def test_vip_people_flag(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _gallery_with_photos(owner, 1)
    from sqlalchemy import select

    from app.database.session import session_factory
    from app.features.faces.models import Person

    async with session_factory()() as db:
        people = [Person(order_id=gallery["order_id"], photo_count=n) for n in (9, 2)]
        db.add_all(people)
        await db.commit()
        small = people[1].id
    order_id = gallery["order_id"]
    renamed = await owner.patch(
        f"/api/v1/galleries/orders/{order_id}/people/{small}", json={"is_vip": True, "name": "Bride's mother"}
    )
    assert renamed.status_code == 204
    listed = (await owner.get(f"/api/v1/galleries/orders/{order_id}/people")).json()
    assert listed[0]["id"] == str(small) and listed[0]["is_vip"] and listed[0]["name"] == "Bride's mother"
    # sending only the VIP flag keeps the name
    await owner.patch(f"/api/v1/galleries/orders/{order_id}/people/{small}", json={"is_vip": False})
    async with session_factory()() as db:
        person = await db.scalar(select(Person).where(Person.id == small))
        assert person is not None and person.name == "Bride's mother" and person.is_vip is False


async def test_family_accepts_a_quotation_online(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    key = await _upload(owner, b"%PDF-1.7 our quotation", "application/pdf")
    quote = (
        await owner.post(
            "/api/v1/billing/quotations",
            json={"client_id": client_id, "order_id": booking["id"], "title": "Wedding quote", "key": key},
        )
    ).json()
    share = (
        await owner.post(
            "/api/v1/billing/shares", json={"document_type": "quotation", "document_id": quote["id"]}
        )
    ).json()
    token = share["url"].rsplit("/", 1)[1]
    assert "/q/" in share["url"]  # quotations open the page with the Accept button

    family = await make_client()
    # A newer draft made after sending is not what the family accepts.
    await owner.post("/api/v1/billing/quotations/build", json={"order_id": booking["id"]})
    info = (await family.get(f"/api/v1/share/{token}/info")).json()
    assert info["document_type"] == "quotation" and info["can_accept"] and info["version"] == 1
    assert info["pdf_url"].endswith(f"/api/v1/share/{token}?version=1")
    pdf = await family.get(info["pdf_url"].replace("http://testserver", ""), follow_redirects=True)
    assert pdf.status_code == 200
    draft_by_number = await family.get(f"/api/v1/share/{token}", params={"version": 2})
    assert draft_by_number.status_code == 404
    accepted = (await family.post(f"/api/v1/share/{token}/accept", json={"name": "Priya Sharma"})).json()
    assert accepted["accepted_version"] == 1 and accepted["can_accept"] is False
    assert accepted["accepted_name"] == "Priya Sharma"
    again = await family.post(f"/api/v1/share/{token}/accept", json={"name": "Someone else"})
    assert again.json()["accepted_name"] == "Priya Sharma"  # accepting twice changes nothing

    studio_view = (await owner.get(f"/api/v1/billing/quotations/{quote['id']}")).json()
    assert studio_view["client_accepted_version"] == 1 and studio_view["current_version"] == 2
    invoice_lines = await owner.get(f"/api/v1/billing/quotations/{quote['id']}/invoice-lines")
    assert invoice_lines.status_code == 422
    assert invoice_lines.json()["error"]["code"] == "quotation_not_itemised"
    alerts = (await owner.get("/api/v1/notifications")).json()["items"]
    assert any(a["kind"] == "quotation_accepted" for a in alerts)
    assert (await family.get("/api/v1/share/not-a-real-token/info")).status_code == 404
    # The link itself never shows the draft (version 2): it opens the latest sent version.
    latest = await family.get(f"/api/v1/share/{token}", follow_redirects=True)
    assert latest.status_code == 200

    # The family asks for a change; the studio is told and sees it on the quotation.
    asked = (
        await family.post(
            f"/api/v1/share/{token}/comments",
            json={"name": "Priya Sharma", "body": "Add a drone for the sangeet"},
        )
    ).json()
    assert [c["body"] for c in asked["comments"]] == ["Add a drone for the sangeet"]
    assert asked["comments"][0]["version"] == 1
    alerts = (await owner.get("/api/v1/notifications")).json()["items"]
    assert any(a["kind"] == "quotation_comment" for a in alerts)
    studio_view = (await owner.get(f"/api/v1/billing/quotations/{quote['id']}")).json()
    assert studio_view["client_comments"][0]["name"] == "Priya Sharma"

    # The studio's final step: confirm the accepted version as agreed. A draft can't be agreed.
    draft = await owner.post(f"/api/v1/billing/quotations/{quote['id']}/agree", json={"version": 2})
    assert draft.status_code == 422 and draft.json()["error"]["code"] == "quotation_not_sent"
    agreed = (await owner.post(f"/api/v1/billing/quotations/{quote['id']}/agree", json={"version": 1})).json()
    assert agreed["accepted_version"] == 1
