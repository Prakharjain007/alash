"""Guest growth tools per gallery (owner decisions 2026-11-29): the Instagram follow step, the guest
details form and download quality. All off by default and never shown to the couple or family."""

from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

from sqlalchemy import select

from app.integrations import messaging
from tests.conftest import Api, ClientFactory
from tests.helpers import add_member, booking_payload, create_client_record, owner_with_studio
from tests.integration.test_faces import RED, _event, quad
from tests.integration.test_gallery import _gallery_with_photos

INSTAGRAM = "https://www.instagram.com/lensandlight/"


def _width(url: str) -> object:
    from app.features.gallery.images import _verify

    payload = _verify(urlparse(url).path.rsplit("/", 1)[-1])
    assert payload is not None
    return payload.get("s")


async def _couple(make_client: ClientFactory, gallery: dict) -> Api:  # type: ignore[type-arg]
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    couple = await make_client()
    await couple.post(f"/api/v1/g/{gallery['code']}/access", json={"pin": "246813", "selector_token": token})
    return couple


async def test_new_galleries_copy_the_growth_defaults(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    built_in = (await owner.get("/api/v1/galleries/defaults")).json()
    assert built_in["instagram_step"] is False
    assert built_in["guest_details"] == {"name": "off", "mobile": "off", "email": "off"}
    assert (built_in["guest_download_size"], built_in["client_download_size"]) == ("web", "original")
    saved = await owner.put(
        "/api/v1/galleries/defaults",
        json={
            "instagram_step": True,
            "guest_details": {"name": "required", "mobile": "optional"},
            "guest_download_size": "social",
            "client_download_size": "web",
        },
    )
    assert saved.status_code == 200
    # guests never get the original, whatever is asked for
    bad = await owner.put("/api/v1/galleries/defaults", json={"guest_download_size": "original"})
    assert bad.status_code == 422
    booking = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()
    g = (await owner.get(f"/api/v1/galleries/orders/{booking['id']}")).json()
    assert g["instagram_step"] is True and g["studio_instagram"] is None
    assert g["guest_details"] == {"name": "required", "mobile": "optional", "email": "off"}
    assert (g["guest_download_size"], g["client_download_size"]) == ("social", "web")


async def test_download_quality_is_enforced(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, photos = await _gallery_with_photos(owner, 1)
    code, order_id, photo = gallery["code"], gallery["order_id"], photos[0]["id"]
    await owner.patch(
        f"/api/v1/galleries/orders/{order_id}",
        json={"guest_downloads": True, "guest_download_size": "social", "client_download_size": "web"},
    )
    viewer = await make_client()
    await viewer.post(f"/api/v1/g/{code}/access", json={"pin": "246813"})
    meta = (await viewer.get(f"/api/v1/g/{code}")).json()
    assert meta["download_sizes"] == ["social"]
    for size in ("web", "original"):
        refused = await viewer.get(f"/api/v1/g/{code}/photos/{photo}/download", params={"size": size})
        assert refused.status_code == 403 and refused.json()["error"]["code"] == "download_size_not_allowed"
    ok = await viewer.get(f"/api/v1/g/{code}/photos/{photo}/download", params={"size": "social"})
    assert ok.status_code == 200 and _width(ok.json()["url"]) == 1080

    couple = await _couple(make_client, gallery)
    meta = (await couple.get(f"/api/v1/g/{code}")).json()
    assert meta["download_sizes"] == ["web", "social"]
    original = await couple.get(f"/api/v1/g/{code}/photos/{photo}/download", params={"size": "original"})
    assert original.status_code == 403
    assert (
        await couple.get(f"/api/v1/g/{code}/photos/{photo}/download", params={"size": "web"})
    ).status_code == 200

    # Default for the family: the original is offered
    await owner.patch(f"/api/v1/galleries/orders/{order_id}", json={"client_download_size": "original"})
    meta = (await couple.get(f"/api/v1/g/{code}")).json()
    assert meta["download_sizes"] == ["original", "web", "social"]
    # a guest-size setting of "original" is refused on the gallery too
    bad = await owner.patch(f"/api/v1/galleries/orders/{order_id}", json={"guest_download_size": "original"})
    assert bad.status_code == 422


async def test_guest_app_downloads_follow_the_guest_size(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _event(owner)
    await owner.patch(
        f"/api/v1/galleries/orders/{gallery['order_id']}", json={"guest_download_size": "social"}
    )
    guest = await make_client()
    code = gallery["guest_code"]
    await guest.post(f"/api/v1/guest/{code}/consent", json={"accept": True})
    assert (await guest.get(f"/api/v1/guest/{code}")).json()["download_size"] == "social"
    await guest.post(
        f"/api/v1/guest/{code}/match",
        data={"liveness": "passed"},
        files={"selfie_front": ("s.jpg", quad(RED), "image/jpeg")},
    )
    yours = (await guest.get(f"/api/v1/guest/{code}/photos")).json()["yours"]
    assert _width(yours[0]["download_url"]) == 1080


async def test_instagram_step_only_for_guests_and_viewers(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _gallery_with_photos(owner, 1)
    order_id, code = gallery["order_id"], gallery["code"]
    missing = await owner.patch(f"/api/v1/galleries/orders/{order_id}", json={"instagram_step": True})
    assert missing.status_code == 422 and missing.json()["error"]["code"] == "instagram_missing"
    await owner.patch("/api/v1/studios/current", json={"instagram": INSTAGRAM})
    on = await owner.patch(f"/api/v1/galleries/orders/{order_id}", json={"instagram_step": True})
    assert on.status_code == 200 and on.json()["instagram_step"] is True

    viewer = await make_client()
    assert (await viewer.get(f"/api/v1/g/{code}")).json()["instagram_step"] is None  # not before the PIN
    await viewer.post(f"/api/v1/g/{code}/access", json={"pin": "246813"})
    step = (await viewer.get(f"/api/v1/g/{code}")).json()["instagram_step"]
    assert step["handle"] == "@lensandlight" and step["url"].startswith("https://www.instagram.com/")

    couple = await _couple(make_client, gallery)
    assert (await couple.get(f"/api/v1/g/{code}")).json()["instagram_step"] is None
    selector_link = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    fresh = await (await make_client()).get(f"/api/v1/g/{code}", params={"s": selector_link})
    assert fresh.json()["instagram_step"] is None

    guest_event = (await (await make_client()).get(f"/api/v1/guest/{gallery['guest_code']}")).json()
    assert guest_event["instagram_step"]["handle"] == "@lensandlight"
    # off: nobody sees it
    await owner.patch(f"/api/v1/galleries/orders/{order_id}", json={"instagram_step": False})
    assert (await viewer.get(f"/api/v1/g/{code}")).json()["instagram_step"] is None


async def test_guest_details_form(make_client: ClientFactory) -> None:
    from app.database.session import session_factory
    from app.features import maintenance
    from app.features.faces.models import Guest

    owner = await owner_with_studio(make_client)
    gallery, _ = await _event(owner)
    order_id, code = gallery["order_id"], gallery["guest_code"]
    guest = await make_client()
    # off by default: search needs no details and no sign-in
    await guest.post(f"/api/v1/guest/{code}/consent", json={"accept": True})
    assert (await guest.get(f"/api/v1/guest/{code}")).json()["details"] is None
    not_asked = await guest.post(f"/api/v1/guest/{code}/details", json={"name": "X"})
    assert not_asked.status_code == 422

    await owner.patch(
        f"/api/v1/galleries/orders/{order_id}",
        json={"guest_details": {"name": "required", "mobile": "required", "email": "optional"}},
    )
    event = (await guest.get(f"/api/v1/guest/{code}")).json()
    assert event["details"] == {"name": "required", "mobile": "required", "email": "optional"}
    assert event["details_done"] is False
    blocked = await guest.post(
        f"/api/v1/guest/{code}/match",
        data={"liveness": "passed"},
        files={"selfie_front": ("s.jpg", quad(RED), "image/jpeg")},
    )
    assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "details_required"
    # a typed mobile isn't enough when it's required: it is checked with the WhatsApp code
    unverified = await guest.post(
        f"/api/v1/guest/{code}/details", json={"name": "Kavya", "mobile": "9876500077"}
    )
    assert unverified.status_code == 422 and unverified.json()["error"]["code"] == "mobile_not_verified"
    await guest.post(f"/api/v1/guest/{code}/otp", json={"phone": "9876500077"})
    otp = next(m for m in reversed(messaging.OUTBOX) if m.channel == "whatsapp").body.split()[-1]
    await guest.post(f"/api/v1/guest/{code}/verify", json={"phone": "9876500077", "code": otp})
    no_name = await guest.post(f"/api/v1/guest/{code}/details", json={"email": "k@example.com"})
    assert no_name.status_code == 422 and no_name.json()["error"]["code"] == "details_required"
    bad_email = await guest.post(f"/api/v1/guest/{code}/details", json={"name": "Kavya", "email": "nope"})
    assert bad_email.status_code == 422
    saved = await guest.post(
        f"/api/v1/guest/{code}/details",
        json={"name": "Kavya", "email": "kavya@example.com", "may_contact": True},
    )
    assert saved.status_code == 204
    event = (await guest.get(f"/api/v1/guest/{code}")).json()
    assert event["details_done"] is True and event["phone_verified"] is True
    found = await guest.post(
        f"/api/v1/guest/{code}/match",
        data={"liveness": "passed"},
        files={"selfie_front": ("s.jpg", quad(RED), "image/jpeg")},
    )
    assert found.status_code == 200

    # an optional mobile is kept as typed, never used to send; unasked fields are ignored
    await owner.patch(
        f"/api/v1/galleries/orders/{order_id}",
        json={"guest_details": {"name": "optional", "mobile": "optional", "email": "off"}},
    )
    other = await make_client()
    await other.post(f"/api/v1/guest/{code}/consent", json={"accept": True})
    assert (
        await other.post(
            f"/api/v1/guest/{code}/details", json={"mobile": "9876500088", "email": "drop@example.com"}
        )
    ).status_code == 204
    assert (await other.post(f"/api/v1/guest/{code}/whatsapp")).json()["error"]["code"] == "no_phone"

    contacts = (await owner.get(f"/api/v1/galleries/orders/{order_id}/guests")).json()
    by_mobile = {c["mobile"]: c for c in contacts}
    kavya = by_mobile["+919876500077"]
    assert kavya["name"] == "Kavya" and kavya["mobile_verified"] is True and kavya["may_contact"] is True
    assert kavya["email"] == "kavya@example.com"
    typed = by_mobile["+919876500088"]
    assert typed["mobile_verified"] is False and typed["may_contact"] is False and typed["email"] is None

    # contact details need the clients permission; other studios get 404
    staff, _ = await add_member(owner, make_client, "p@example.com", "photographer", "P")
    assert (await staff.get(f"/api/v1/galleries/orders/{order_id}/guests")).status_code == 403
    stranger = await owner_with_studio(make_client, email="o2@example.com", studio="Other")
    assert (await stranger.get(f"/api/v1/galleries/orders/{order_id}/guests")).status_code == 404

    # every guest record, details included, goes when the event expires
    assert await maintenance.expire_galleries(datetime.now(UTC) + timedelta(days=800)) == 1
    async with session_factory()() as db:
        assert (await db.scalars(select(Guest))).first() is None
