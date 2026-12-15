import io
import zipfile
from urllib.parse import parse_qs, urlparse

import pytest

from tests.conftest import Api, ClientFactory
from tests.helpers import add_member, booking_payload, create_client_record, owner_with_studio
from tests.integration.test_media import jpeg, upload


async def _gallery_with_photos(owner: Api, n: int = 3) -> tuple[dict, list[dict]]:  # type: ignore[type-arg]
    booking = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()
    folder = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]
    photos = [
        await upload(owner, folder["id"], jpeg(color=c), f"IMG_{i}.jpg")
        for i, c in enumerate(["red", "green", "blue"][:n])
    ]
    gallery = (
        await owner.patch(
            f"/api/v1/galleries/orders/{booking['id']}",
            json={"pin": "246813", "published": True, "pick_limit": 2},
        )
    ).json()
    return gallery, photos


async def test_selection_flow(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _photos = await _gallery_with_photos(owner)
    couple = gallery["selectors"][0]
    assert couple["is_primary"]
    token = parse_qs(urlparse(couple["link"]).query)["s"][0]
    client = await make_client()
    code = gallery["code"]
    meta = (await client.get(f"/api/v1/g/{code}")).json()
    assert meta["has_access"] is False and meta["folders"] == []
    wrong = await client.post(f"/api/v1/g/{code}/access", json={"pin": "111111", "selector_token": token})
    assert wrong.status_code == 401
    assert (
        await client.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    ).status_code == 204
    meta = (await client.get(f"/api/v1/g/{code}")).json()
    assert (
        meta["me"]["kind"] == "selector" and meta["selection_open"] and meta["folders"][0]["photo_count"] == 3
    )
    page = (await client.get(f"/api/v1/g/{code}/folders/{meta['folders'][0]['id']}/photos")).json()
    ids = [p["id"] for p in page["items"]]
    image = await client.get(page["items"][0]["display_url"].replace("http://testserver", ""))
    assert image.status_code == 200 and image.headers["content-type"] == "image/webp"
    assert (await client.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": "selected"})).json()[
        "picked"
    ] == 1
    await client.put(f"/api/v1/g/{code}/picks/{ids[1]}", json={"mark": "important", "comment": "Album cover"})
    over = await client.put(f"/api/v1/g/{code}/picks/{ids[2]}", json={"mark": "selected"})
    assert over.status_code == 409 and over.json()["error"]["code"] == "pick_limit"
    assert (await client.put(f"/api/v1/g/{code}/picks/{ids[2]}", json={"mark": "removed"})).status_code == 200
    assert (await client.post(f"/api/v1/g/{code}/submit")).json()["submitted"] is True
    closed = await client.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": None})
    assert closed.status_code == 409
    studio_view = (await owner.get(f"/api/v1/galleries/orders/{gallery['order_id']}")).json()
    assert studio_view["selectors"][0]["selected"] == 1 and studio_view["selectors"][0]["submitted_at"]
    assert (await owner.get("/api/v1/notifications")).json()["unread"] == 1
    # assigned-only staff never see studio-wide alerts, and can't mark the owner's as read
    staff, _ = await add_member(owner, make_client, "p@example.com", "photographer", "P")
    assert (await staff.get("/api/v1/notifications")).json() == {"unread": 0, "items": []}
    assert (await staff.post("/api/v1/notifications/read")).status_code == 204
    assert (await owner.get("/api/v1/notifications")).json()["unread"] == 1
    report = await owner.get(f"/api/v1/galleries/orders/{gallery['order_id']}/report")
    assert report.content.startswith(b"%PDF-")
    # the ZIP is built by a job (inline in tests) and downloaded from storage, not from the API
    zipped = (await client.get(f"/api/v1/g/{code}/zip", params={"marked": True})).json()
    assert zipped["ready"] is True and zipped["photo_count"] >= 1
    archive = await client.get("/api/v1/" + zipped["url"].split("/api/v1/", 1)[1])
    assert archive.status_code == 200 and archive.content[:2] == b"PK"
    assert f"{code}.zip" in archive.headers["content-disposition"]
    names = zipfile.ZipFile(io.BytesIO(archive.content)).namelist()
    assert len(names) == zipped["photo_count"]
    # the same photos reuse the same archive
    again = (await client.get(f"/api/v1/g/{code}/zip", params={"marked": True})).json()
    assert (
        again["url"].split("/api/v1/storage/local/", 1)[0]
        == zipped["url"].split("/api/v1/storage/local/", 1)[0]
    )


async def test_viewer_is_view_only_and_watermarked(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _gallery_with_photos(owner, 1)
    viewer = await make_client()
    code = gallery["code"]
    await viewer.post(f"/api/v1/g/{code}/access", json={"pin": "246813"})
    meta = (await viewer.get(f"/api/v1/g/{code}")).json()
    assert (
        meta["me"]["kind"] == "viewer" and meta["selection_open"] is False and meta["can_download"] is False
    )
    page = (await viewer.get(f"/api/v1/g/{code}/folders/{meta['folders'][0]['id']}/photos")).json()
    photo_id = page["items"][0]["id"]
    assert (
        await viewer.put(f"/api/v1/g/{code}/picks/{photo_id}", json={"mark": "selected"})
    ).status_code == 403
    assert (await viewer.get(f"/api/v1/g/{code}/photos/{photo_id}/download")).status_code == 403
    tampered = page["items"][0]["display_url"].replace("http://testserver", "")[:-4] + "abcd"
    assert (await viewer.get(tampered)).status_code == 403


async def test_album_id_and_date_access(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _gallery_with_photos(owner, 1)
    await owner.patch(f"/api/v1/galleries/orders/{gallery['order_id']}", json={"access_mode": "album_date"})
    visitor = await make_client()
    code, album_id = gallery["code"], gallery["album_id"]
    assert album_id != code  # the album ID is never the code in the link
    bad = await visitor.post(
        f"/api/v1/g/{code}/access", json={"album_code": album_id, "shoot_date": "2026-01-01"}
    )
    assert bad.status_code == 401
    # the link's own code plus the right date isn't enough
    link_only = await visitor.post(
        f"/api/v1/g/{code}/access", json={"album_code": code, "shoot_date": "2026-12-10"}
    )
    assert link_only.status_code == 401
    ok = await visitor.post(
        f"/api/v1/g/{code}/access", json={"album_code": album_id.lower(), "shoot_date": "2026-12-10"}
    )
    assert ok.status_code == 204


async def test_wrong_tries_pause_a_gallery_across_ips(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core import rate_limit
    from app.features.gallery import public

    monkeypatch.setattr(public, "WRONG_LIMIT", 3)
    owner = await owner_with_studio(make_client)
    gallery, _ = await _gallery_with_photos(owner, 1)
    code = gallery["code"]
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    for i in range(3):  # each guess from a different address
        monkeypatch.setattr(rate_limit, "client_ip", lambda _r, i=i: f"203.0.113.{i}")
        guess = await (await make_client()).post(f"/api/v1/g/{code}/access", json={"pin": "000000"})
        assert guess.status_code == 401
    monkeypatch.setattr(rate_limit, "client_ip", lambda _r: "203.0.113.99")
    paused = await (await make_client()).post(f"/api/v1/g/{code}/access", json={"pin": "246813"})
    assert paused.status_code == 429  # even the right PIN waits, from a new address
    # the family's own selection link still opens it
    family = await (await make_client()).post(
        f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token}
    )
    assert family.status_code == 204
    alerts = (await owner.get("/api/v1/notifications")).json()["items"]
    assert any(a["kind"] == "gallery_locked" for a in alerts)


async def test_hourly_maintenance_and_insights(make_client: ClientFactory) -> None:
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import select

    from app.database.session import session_factory
    from app.features import maintenance
    from app.features.crm.service import task_reminders
    from app.features.faces.models import Face
    from app.features.media.models import Photo
    from app.integrations import messaging

    owner = await owner_with_studio(make_client)
    gallery, photos = await _gallery_with_photos(owner)
    code, order_id = gallery["code"], gallery["order_id"]
    couple = gallery["selectors"][0]
    token = parse_qs(urlparse(couple["link"]).query)["s"][0]

    # Reminders: only inside 10:00-19:00 IST, then on days 2, 6, 13 and 20, and never more than 5.
    morning = datetime(2026, 11, 10, 5, 0, tzinfo=UTC)  # 10:30 IST
    night = datetime(2026, 11, 10, 17, 0, tzinfo=UTC)  # 22:30 IST
    assert await maintenance.selection_reminders(night) == 0
    assert await maintenance.selection_reminders(morning) == 1
    assert messaging.OUTBOX[-1].channel == "whatsapp" and token in messaging.OUTBOX[-1].body
    assert await maintenance.selection_reminders(morning + timedelta(hours=2)) == 0
    sent_days = [0]
    for day in range(1, 40):
        if await maintenance.selection_reminders(morning + timedelta(days=day)):
            sent_days.append(day)
    assert sent_days == [0, 2, 6, 13, 20]

    # The couple removes one photo and submits; its display copy is pruned, the others stay.
    client = await make_client()
    await client.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    await client.put(f"/api/v1/g/{code}/picks/{photos[0]['id']}", json={"mark": "removed"})
    await client.put(f"/api/v1/g/{code}/picks/{photos[1]['id']}", json={"mark": "selected"})
    await client.post(f"/api/v1/g/{code}/submit")
    assert await maintenance.prune_removed_copies() == 1
    assert await maintenance.prune_removed_copies() == 0
    async with session_factory()() as db:
        keys = {str(p.id): p.display_key for p in await db.scalars(select(Photo))}
    assert keys[photos[0]["id"]] is None and keys[photos[1]["id"]] is not None

    insights = (await owner.get(f"/api/v1/analytics/orders/{order_id}")).json()
    assert insights["views"] >= 1 and insights["picks"] == 2
    assert insights["selectors_submitted"] == 1

    # A task due within the hour raises one in-app reminder.
    await owner.post(
        "/api/v1/tasks",
        json={"title": "Call about album", "due_at": (datetime.now(UTC) + timedelta(minutes=30)).isoformat()},
    )
    assert await task_reminders() == 1
    assert await task_reminders() == 0
    titles = [n["title"] for n in (await owner.get("/api/v1/notifications")).json()["items"]]
    assert any("Call about album" in t for t in titles)

    # On expiry the gallery is unpublished and its faceprints deleted.
    assert await maintenance.expire_galleries(datetime.now(UTC) + timedelta(days=800)) == 1
    async with session_factory()() as db:
        assert (await db.scalars(select(Face))).first() is None
    assert (await owner.get(f"/api/v1/galleries/orders/{order_id}")).json()["published"] is False


async def test_couple_link_uses_the_couples_own_number(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)  # the parent who booked
    booking = (
        await owner.post("/api/v1/bookings", json=booking_payload(client_id, couple_phone="9876500001"))
    ).json()
    assert booking["couple_phone"] == "+919876500001"
    gallery = (await owner.get(f"/api/v1/galleries/orders/{booking['id']}")).json()
    couple = next(s for s in gallery["selectors"] if s["is_primary"])
    assert couple["phone"] == "+919876500001"

    # Changing the couple's number on the booking moves their album link with it.
    await owner.patch(f"/api/v1/bookings/{booking['id']}", json={"couple_phone": "9876500002"})
    gallery = (await owner.get(f"/api/v1/galleries/orders/{booking['id']}")).json()
    assert next(s for s in gallery["selectors"] if s["is_primary"])["phone"] == "+919876500002"


async def test_two_selectors_merge_reopen_and_deadline(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, photos = await _gallery_with_photos(owner)
    order = gallery["order_id"]
    code = gallery["code"]
    with_sister = (
        await owner.post(
            f"/api/v1/galleries/orders/{order}/selectors",
            json={"name": "Sister", "phone": "9811122233", "pick_limit": 1},
        )
    ).json()
    sister = next(s for s in with_sister["selectors"] if s["name"] == "Sister")
    couple = next(s for s in with_sister["selectors"] if s["is_primary"])

    async def open_as(selector: dict) -> Api:  # type: ignore[type-arg]
        token = parse_qs(urlparse(selector["link"]).query)["s"][0]
        c = await make_client()
        r = await c.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
        assert r.status_code == 204, r.text
        return c

    a, b = await open_as(couple), await open_as(sister)
    ids = [p["id"] for p in photos]
    assert (await a.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": "selected"})).status_code == 200
    assert (
        await a.put(f"/api/v1/g/{code}/picks/{ids[1]}", json={"mark": "important", "comment": "Cover"})
    ).status_code == 200
    assert (await b.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": "selected"})).status_code == 200
    # the sister's own limit (1) applies, not the gallery's (2)
    over = await b.put(f"/api/v1/g/{code}/picks/{ids[2]}", json={"mark": "selected"})
    assert over.status_code == 409 and over.json()["error"]["code"] == "pick_limit"

    merged = {m["photo_id"]: m for m in (await owner.get(f"/api/v1/galleries/orders/{order}/picks")).json()}
    assert {p["selector_name"] for p in merged[ids[0]]["picks"]} == {couple["name"], "Sister"}
    cover = next(p for p in merged[ids[1]]["picks"] if p["selector_name"] == couple["name"])
    assert cover["mark"] == "important" and cover["comment"] == "Cover"

    # submit, then the studio reopens it for one more change
    assert (await b.post(f"/api/v1/g/{code}/submit")).json()["submitted"] is True
    assert (await b.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": None})).status_code == 409
    await owner.put(
        f"/api/v1/galleries/orders/{order}/selectors/{sister['id']}",
        params={"reopen": True},
        json={"name": "Sister", "phone": "9811122233", "pick_limit": 1},
    )
    assert (await b.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": None})).status_code == 200

    # a new link locks out the old one
    reset = (await owner.post(f"/api/v1/galleries/orders/{order}/selectors/{sister['id']}/reset-link")).json()
    new_sister = next(s for s in reset["selectors"] if s["id"] == sister["id"])
    assert new_sister["link"] != sister["link"]
    old = await make_client()
    old_token = parse_qs(urlparse(sister["link"]).query)["s"][0]
    assert (
        await old.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": old_token})
    ).status_code in (401, 403, 404)

    # past the deadline nobody can change picks
    await owner.patch(
        f"/api/v1/galleries/orders/{order}", json={"selection_deadline": "2020-01-01T00:00:00Z"}
    )
    assert (await a.get(f"/api/v1/g/{code}")).json()["selection_open"] is False
    assert (await a.put(f"/api/v1/g/{code}/picks/{ids[2]}", json={"mark": "selected"})).status_code == 409

    # originals go straight to Drive on upload, so none is left out of the export
    export = (await owner.post(f"/api/v1/galleries/orders/{order}/export")).json()
    assert export["skipped_not_in_drive"] == 0


async def test_select_favourites_keeps_important_and_stops_at_the_limit(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, photos = await _gallery_with_photos(owner)  # pick limit 2
    code = gallery["code"]
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    couple = await make_client()
    await couple.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    ids = [p["id"] for p in photos]
    for pid in ids:
        await couple.put(f"/api/v1/g/{code}/favourites/{pid}", json={"on": True})
    # the last favourite is already Important: it stays Important and counts towards the limit
    await couple.put(f"/api/v1/g/{code}/picks/{ids[2]}", json={"mark": "important"})
    picked = (await couple.post(f"/api/v1/g/{code}/favourites/select")).json()
    assert picked == {"picked": 2, "skipped": 1}
    folder = (await couple.get(f"/api/v1/g/{code}")).json()["folders"][0]["id"]
    items = (await couple.get(f"/api/v1/g/{code}/folders/{folder}/photos")).json()["items"]
    marks = {p["id"]: p["my_mark"] for p in items}
    assert marks == {ids[0]: "selected", ids[1]: None, ids[2]: "important"}
    assert (await couple.get(f"/api/v1/g/{code}")).json()["me"]["picked"] == 2

    # the couple's family list counts each member's own picks (Remove doesn't count)
    [mum] = (await couple.post(f"/api/v1/g/{code}/family", json={"name": "Mummy"})).json()
    mum_client = await make_client()
    mum_token = parse_qs(urlparse(mum["link"]).query)["s"][0]
    await mum_client.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": mum_token})
    await mum_client.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": "important"})
    await mum_client.put(f"/api/v1/g/{code}/picks/{ids[1]}", json={"mark": "removed"})
    assert [m["picked"] for m in (await couple.get(f"/api/v1/g/{code}/family")).json()] == [1]


async def test_couple_invites_family_and_studio_sees_stalled(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _photos = await _gallery_with_photos(owner)
    code = gallery["code"]
    couple_token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    couple = await make_client()
    await couple.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": couple_token})

    assert (await couple.get(f"/api/v1/g/{code}/family")).json() == []
    family = await couple.post(f"/api/v1/g/{code}/family", json={"name": "Mummy", "phone": "9876543210"})
    assert family.status_code == 201
    [mum] = family.json()
    assert mum["name"] == "Mummy" and mum["picked"] == 0 and "?s=" in mum["link"]
    # the studio sees the new selector and gets an alert
    studio_view = (await owner.get(f"/api/v1/galleries/orders/{gallery['order_id']}")).json()
    assert [s["name"] for s in studio_view["selectors"]][-1] == "Mummy"
    assert (await owner.get("/api/v1/notifications")).json()["unread"] == 1

    # the family member's own link can pick, but can't invite more people
    mum_client = await make_client()
    mum_token = parse_qs(urlparse(mum["link"]).query)["s"][0]
    await mum_client.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": mum_token})
    denied = await mum_client.post(f"/api/v1/g/{code}/family", json={"name": "Chachu"})
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "not_primary"
    viewer = await make_client()
    await viewer.post(f"/api/v1/g/{code}/access", json={"pin": "246813"})
    assert (await viewer.get(f"/api/v1/g/{code}/family")).status_code == 403

    # nobody has picked: not stalled yet, then stalled once the links are over a week old
    assert (await owner.get("/api/v1/galleries/stalled")).json() == []
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import update

    from app.database.session import session_factory
    from app.features.gallery.models import Selector

    async with session_factory()() as db:
        await db.execute(update(Selector).values(created_at=datetime.now(UTC) - timedelta(days=8)))
        await db.commit()
    stalled = (await owner.get("/api/v1/galleries/stalled")).json()
    assert {s["selector_name"] for s in stalled} == {gallery["selectors"][0]["name"], "Mummy"}
    assert all(s["picked"] == 0 for s in stalled)
    # a submitted selection is not stalled
    await couple.post(f"/api/v1/g/{code}/submit")
    assert [s["selector_name"] for s in (await owner.get("/api/v1/galleries/stalled")).json()] == ["Mummy"]


async def test_google_review_link_reaches_the_gallery(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    bad = await owner.patch("/api/v1/studios/current", json={"google_review_url": "not a link"})
    assert bad.status_code == 422
    link = "https://g.page/r/lens-and-light/review"
    saved = await owner.patch("/api/v1/studios/current", json={"google_review_url": link})
    assert saved.json()["google_review_url"] == link
    gallery, _photos = await _gallery_with_photos(owner, 1)
    visitor = await make_client()
    meta = (await visitor.get(f"/api/v1/g/{gallery['code']}")).json()
    assert meta["review_url"] == link  # shown before any PIN: it's a card, never a gate
    guest = (await visitor.get(f"/api/v1/guest/{gallery['guest_code']}")).json()
    assert guest["review_url"] == link


async def test_new_galleries_start_from_the_studio_defaults(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    assert (await owner.get("/api/v1/galleries/defaults")).json()["watermark"] is True
    first = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()
    before = (await owner.get(f"/api/v1/galleries/orders/{first['id']}")).json()

    saved = await owner.put(
        "/api/v1/galleries/defaults",
        json={
            "watermark": False,
            "guest_downloads": True,
            "access_mode": "album_date",
            "selection_days": 10,
            "validity_days": 90,
            "pick_limit": 300,
            "theme": "night",
        },
    )
    assert saved.status_code == 200 and saved.json()["validity_days"] == 90
    assert (await owner.put("/api/v1/galleries/defaults", json={"validity_days": 2})).status_code == 422

    second = (
        await owner.post(
            "/api/v1/bookings",
            json=booking_payload(
                await create_client_record(owner, name="Asha Rao"), acknowledge_clashes=True
            ),
        )
    ).json()
    g = (await owner.get(f"/api/v1/galleries/orders/{second['id']}")).json()
    assert g["watermark"] is False and g["guest_downloads"] is True
    assert g["access_mode"] == "album_date" and g["theme"] == "night" and g["pick_limit"] == 300
    assert g["selection_deadline"] is not None
    # galleries made earlier keep their own settings
    again = (await owner.get(f"/api/v1/galleries/orders/{first['id']}")).json()
    assert again["watermark"] is before["watermark"] is True and again["access_mode"] == "pin"

    # staff without studio settings rights can read the defaults but not change them
    staff, _ = await add_member(owner, make_client, "m@example.com", "photographer", "P")
    assert (await staff.put("/api/v1/galleries/defaults", json={})).status_code == 403


async def test_gallery_offers_only_the_chosen_buttons(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, photos = await _gallery_with_photos(owner)
    order_id = gallery["order_id"]
    changed = await owner.patch(f"/api/v1/galleries/orders/{order_id}", json={"selection_marks": "selected"})
    assert changed.json()["selection_marks"] == "selected"
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    client = await make_client()
    code = gallery["code"]
    await client.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    assert (await client.get(f"/api/v1/g/{code}")).json()["marks"] == ["selected"]
    refused = await client.put(f"/api/v1/g/{code}/picks/{photos[0]['id']}", json={"mark": "important"})
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "mark_not_offered"
    assert (await client.put(f"/api/v1/g/{code}/picks/{photos[0]['id']}", json={"mark": "selected"})).json()[
        "picked"
    ] == 1
    # clearing a mark always works
    assert (
        await client.put(f"/api/v1/g/{code}/picks/{photos[0]['id']}", json={"mark": None})
    ).status_code == 200


async def test_reminders_are_kept_when_whatsapp_is_off(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With WhatsApp switched off nothing is sent, so no reminder is used up; the studio is told once."""
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import select

    from app.core.config import get_settings
    from app.database.session import session_factory
    from app.features import maintenance
    from app.features.gallery.models import Selector

    owner = await owner_with_studio(make_client)
    gallery, _photos = await _gallery_with_photos(owner)
    morning = datetime(2026, 11, 10, 5, 0, tzinfo=UTC)  # 10:30 IST
    monkeypatch.setattr(get_settings(), "whatsapp_provider", "off")
    assert await maintenance.selection_reminders(morning) == 0
    assert await maintenance.selection_reminders(morning + timedelta(hours=1)) == 0
    async with session_factory()() as db:
        counts = list(
            await db.scalars(select(Selector.reminders_sent).where(Selector.gallery_id == gallery["id"]))
        )
    assert counts and all(c == 0 for c in counts)
    alerts = [
        a for a in (await owner.get("/api/v1/notifications")).json()["items"] if a["kind"] == "reminders_off"
    ]
    assert len(alerts) == 1 and alerts[0]["link"] == f"/bookings/{gallery['order_id']}?tab=photos"

    monkeypatch.setattr(get_settings(), "whatsapp_provider", "console")
    assert await maintenance.selection_reminders(morning + timedelta(hours=2)) == 1


async def test_family_only_gallery_drops_unpicked_web_copies(make_client: ClientFactory) -> None:
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import select, update

    from app.database.session import session_factory
    from app.features import maintenance
    from app.features.gallery.models import Gallery, Visibility
    from app.features.media.models import Photo

    owner = await owner_with_studio(make_client)
    gallery, photos = await _gallery_with_photos(owner)
    code = gallery["code"]
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    client = await make_client()
    await client.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    await client.put(f"/api/v1/g/{code}/picks/{photos[1]['id']}", json={"mark": "selected"})
    await client.post(f"/api/v1/g/{code}/submit")
    later = datetime.now(UTC) + timedelta(days=15)

    async def keys() -> dict[str, str | None]:
        async with session_factory()() as db:
            return {str(p.id): p.display_key for p in await db.scalars(select(Photo))}

    async def set_gallery(**values: object) -> None:
        async with session_factory()() as db:
            await db.execute(update(Gallery).where(Gallery.code == code).values(**values))
            await db.commit()

    # Viewers can see every photo (private) or Find Me is on: nothing is trimmed.
    assert await maintenance.prune_unpicked_copies(later) == 0
    await set_gallery(visibility=Visibility.FACE_ONLY, ai_enabled=True)
    assert await maintenance.prune_unpicked_copies(later) == 0

    # Family only: not before the grace days, then every unpicked copy but the cover goes.
    await set_gallery(ai_enabled=False, cover_photo_id=photos[2]["id"])
    assert await maintenance.prune_unpicked_copies() == 0
    assert await maintenance.prune_unpicked_copies(later) == 1
    assert await maintenance.prune_unpicked_copies(later) == 0
    after = await keys()
    assert after[photos[0]["id"]] is None
    assert after[photos[1]["id"]] is not None and after[photos[2]["id"]] is not None
