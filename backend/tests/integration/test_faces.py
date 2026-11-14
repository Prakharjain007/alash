import io

from PIL import Image

from app.integrations import messaging
from tests.conftest import Api, ClientFactory
from tests.helpers import booking_payload, create_client_record, owner_with_studio
from tests.integration.test_media import upload

RED, NEAR_RED, BLUE, GREEN, WHITE = (
    (255, 0, 0),
    (200, 30, 30),
    (0, 0, 255),
    (0, 160, 0),
    (255, 255, 255),
)


def quad(*colors: tuple[int, int, int]) -> bytes:
    """A 2x2 'photo'; each non-white quadrant is one mock face."""
    image = Image.new("RGB", (400, 400), WHITE)
    for i, color in enumerate(colors):
        image.paste(color, ((i % 2) * 200, (i // 2) * 200, (i % 2) * 200 + 200, (i // 2) * 200 + 200))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=95)
    return out.getvalue()


async def _event(owner: Api) -> tuple[dict, dict]:  # type: ignore[type-arg]
    booking = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()
    folder = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]
    photos = {
        "red_alone": await upload(owner, folder["id"], quad(RED), "a.jpg"),
        "red_blue": await upload(owner, folder["id"], quad(RED, BLUE), "b.jpg"),
        "near_red": await upload(owner, folder["id"], quad(NEAR_RED), "c.jpg"),
        "green": await upload(owner, folder["id"], quad(GREEN), "d.jpg"),
    }
    gallery = (
        await owner.patch(
            f"/api/v1/galleries/orders/{booking['id']}",
            json={"pin": "135724", "published": True, "guest_downloads": True, "ai_enabled": True},
        )
    ).json()
    return gallery, photos


async def test_guest_finds_their_photos(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, photos = await _event(owner)
    guest = await make_client()
    code = gallery["guest_code"]
    assert (await guest.get(f"/api/v1/guest/{code}")).json()["signed_in"] is False
    await guest.post(f"/api/v1/guest/{code}/otp", json={"phone": "9876500001"})
    otp = next(m for m in reversed(messaging.OUTBOX) if m.channel == "whatsapp").body.split()[-1]
    assert (
        await guest.post(
            f"/api/v1/guest/{code}/verify",
            json={"phone": "9876500001", "code": otp, "name": "Ravi"},
        )
    ).status_code == 204
    no_consent = await guest.post(
        f"/api/v1/guest/{code}/match",
        data={"liveness": "passed"},
        files={"selfie_front": ("s.jpg", quad(RED), "image/jpeg")},
    )
    assert no_consent.status_code == 403
    await guest.post(f"/api/v1/guest/{code}/consent", json={"accept": True})
    no_blink = await guest.post(
        f"/api/v1/guest/{code}/match",
        data={"liveness": "failed"},
        files={"selfie_front": ("s.jpg", quad(RED), "image/jpeg")},
    )
    assert no_blink.status_code == 422
    found = await guest.post(
        f"/api/v1/guest/{code}/match",
        data={"liveness": "passed"},
        files={
            "selfie_front": ("s.jpg", quad(RED), "image/jpeg"),
            "selfie_turn": ("t.jpg", quad(RED), "image/jpeg"),
        },
    )
    assert found.status_code == 200 and found.json()["found"] == 3
    results = (await guest.get(f"/api/v1/guest/{code}/photos")).json()
    yours = {p["id"] for p in results["yours"]}
    assert yours == {photos["red_alone"]["id"], photos["red_blue"]["id"]}
    assert [p["id"] for p in results["maybe"]] == [photos["near_red"]["id"]]
    assert results["yours"][0]["download_url"]
    # "This is me" moves the borderline photo into Your photos.
    await guest.post(f"/api/v1/guest/{code}/confirm", json={"confirmed": [photos["near_red"]["id"]]})
    results = (await guest.get(f"/api/v1/guest/{code}/photos")).json()
    assert len(results["yours"]) == 3 and results["maybe"] == []
    assert (await guest.post(f"/api/v1/guest/{code}/whatsapp")).status_code == 202
    assert "Ravi" in messaging.OUTBOX[-1].body
    sent = len(messaging.OUTBOX)
    assert (await guest.post(f"/api/v1/guest/{code}/whatsapp")).status_code == 202
    assert len(messaging.OUTBOX) == sent  # once per guest: each send is a paid template
    assert (await guest.post(f"/api/v1/guest/{code}/forget")).status_code == 204
    assert (await guest.get(f"/api/v1/guest/{code}/photos")).status_code == 401


async def test_guest_page_enquiry_creates_a_lead(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _event(owner)
    visitor = await make_client()
    sent = await visitor.post(
        f"/api/v1/guest/{gallery['guest_code']}/enquire",
        json={"name": "Aarti", "phone": "9800054321", "message": "My sister's wedding in March"},
    )
    assert sent.status_code == 202
    leads = (await owner.get("/api/v1/leads")).json()
    assert [(lead["name"], lead["source"]) for lead in leads] == [("Aarti", "guest")]
    missing = await visitor.post("/api/v1/guest/000000/enquire", json={"name": "X", "phone": "9800054321"})
    assert missing.status_code == 404


async def test_people_view_and_qr(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _event(owner)
    people = (await owner.post(f"/api/v1/galleries/orders/{gallery['order_id']}/people/refresh")).json()
    assert [p["photo_count"] for p in people] == [2]  # red appears in two photos; others once
    qr = await owner.get(f"/api/v1/galleries/orders/{gallery['order_id']}/qr.svg")
    assert qr.status_code == 200 and b"<svg" in qr.content


async def test_guest_codes_cannot_be_enumerated(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _event(owner)
    code = gallery["guest_code"]
    guesser = await make_client()
    wrong = [f"{n:06d}" for n in range(100_000, 100_110) if f"{n:06d}" != code][:100]
    for guess in wrong:
        assert (await guesser.get(f"/api/v1/guest/{guess}")).status_code == 404
    # after 100 wrong codes even the right one is refused, so a hit can't be told from a miss
    blocked = await guesser.get(f"/api/v1/guest/{code}")
    assert blocked.status_code == 429 and blocked.json()["error"]["code"] == "rate_limited"


async def test_whatsapp_off_hides_guest_whatsapp(make_client: ClientFactory, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.core.config import get_settings
    from app.features.notifications import service as notifications

    monkeypatch.setattr(get_settings(), "whatsapp_provider", "off")
    owner = await owner_with_studio(make_client)
    gallery, _ = await _event(owner)
    guest = await make_client()
    code = gallery["guest_code"]
    assert (await guest.get(f"/api/v1/guest/{code}")).json()["whatsapp_enabled"] is False
    refused = await guest.post(f"/api/v1/guest/{code}/otp", json={"phone": "9876500002"})
    assert refused.status_code == 503 and refused.json()["error"]["code"] == "whatsapp_off"
    before = len(messaging.OUTBOX)
    await notifications.send("whatsapp", "+919876500002", "guest_photos", ["A", "B", "C"])
    assert len(messaging.OUTBOX) == before  # skipped, never queued
