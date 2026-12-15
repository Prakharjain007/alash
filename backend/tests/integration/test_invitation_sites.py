"""Invitation websites: signature designs keep the couple, story and program, and RSVPs keep events."""

import uuid

from tests.conftest import ClientFactory
from tests.helpers import owner_with_studio
from tests.integration.test_gallery import _gallery_with_photos
from tests.integration.test_media import jpeg

BASE = "/api/v1/invitation-sites"


async def test_booking_invitation_shares_only_selected_gallery_photos_and_uploads(
    make_client: ClientFactory,
) -> None:
    owner = await owner_with_studio(make_client)
    outsider = await owner_with_studio(make_client, "different@example.com", "Other Studio")
    guest = await make_client()
    gallery, photos = await _gallery_with_photos(owner, 2)
    booking_id = gallery["order_id"]
    listed = await owner.get(f"{BASE}/booking-photos/{booking_id}")
    assert listed.status_code == 200
    picked, unpicked = (f"gallery:{photo['id']}" for photo in photos)
    assert {p["ref"] for p in listed.json()["items"]} == {picked, unpicked}
    assert (await outsider.get(f"{BASE}/booking-photos/{booking_id}")).status_code == 404

    cover = await owner.post(
        f"{BASE}/photo-upload", files={"file": ("wedding.jpg", jpeg(color="red"), "image/jpeg")}
    )
    assert cover.status_code == 200, cover.text
    uploaded = cover.json()["ref"]
    design = {
        "template": 0,
        "bookingId": booking_id,
        "names": "Priya & Arjun",
        "date": "2027-02-18",
        "venue": "Rose Hall",
        "address": "",
        "note": "",
        "phone": "",
        "coverPhoto": uploaded,
        "photos": [picked],
        "schedule": [],
    }
    assert (await owner.post(BASE, json={"design": {**design, "bookingId": None}})).status_code == 404
    assert (await outsider.post(BASE, json={"design": design})).status_code == 404
    published = await owner.post(BASE, json={"design": design})
    assert published.status_code == 200, published.text
    url = f"{BASE}/{published.json()['id']}/public"
    public_design = (await guest.get(url)).json()
    assert public_design["date"] == design["date"]
    assert "bookingId" not in public_design
    assert (await guest.get(f"{url}/photo/{unpicked}", follow_redirects=False)).status_code == 404
    for ref in [picked, uploaded]:
        redirect = await guest.get(f"{url}/photo/{ref}", follow_redirects=False)
        assert redirect.status_code == 307
        image = await guest.get(redirect.headers["location"])
        assert image.status_code == 200 and image.headers["content-type"] == "image/webp"

    saved = await owner.put(url.removesuffix("/public"), json={"design": {**design, "photos": []}})
    assert saved.status_code == 200
    assert (await guest.get(f"{url}/photo/{picked}", follow_redirects=False)).status_code == 404


async def test_sections_carry_photos_and_make_rsvp_optional(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    guest = await make_client()
    upload = await owner.post(
        f"{BASE}/photo-upload", files={"file": ("story.jpg", jpeg(color="blue"), "image/jpeg")}
    )
    ref = upload.json()["ref"]
    rsvp = {"id": "r1", "kind": "rsvp", "title": "Will you join us?", "askParty": False}
    design = {
        "template": 3,
        "names": "Meera & Kabir",
        "date": "2027-03-04T18:30",
        "venue": "",
        "address": "",
        "note": "",
        "phone": "",
        "schedule": [],
        "sections": [
            {"id": "t1", "kind": "text", "title": "Our story", "body": "We met at college."},
            {"id": "p1", "kind": "photos", "title": "Us", "layout": "stack", "photos": [ref]},
            {"id": "c1", "kind": "countdown"},
            rsvp,
        ],
    }
    published = await owner.post(BASE, json={"design": design})
    assert published.status_code == 200, published.text
    site = f"{BASE}/{published.json()['id']}"
    public = (await guest.get(f"{site}/public")).json()
    assert [s["kind"] for s in public["sections"]] == ["text", "photos", "countdown", "rsvp"]
    assert public["sections"][3]["askNote"] is True  # defaults are filled in
    photo = await guest.get(f"{site}/public/photo/{ref}", follow_redirects=False)
    assert photo.status_code == 307

    reply = {"guest_id": str(uuid.uuid4()), "name": "Asha", "attendance": "Coming", "party": 1, "note": ""}
    assert (await guest.post(f"{site}/public/reply", json=reply)).status_code == 200

    # A reply-by date that has passed closes the form.
    closed = {**design, "sections": [*design["sections"][:3], {**rsvp, "deadline": "2020-01-01"}]}
    assert (await owner.put(site, json={"design": closed})).status_code == 200
    late = await guest.post(f"{site}/public/reply", json=reply)
    assert late.status_code == 409 and late.json()["error"]["code"] == "rsvp_closed"

    # Without an RSVP section the invitation takes no replies, and dropped photos stop loading.
    without = {**design, "sections": design["sections"][:1]}
    assert (await owner.put(site, json={"design": without})).status_code == 200
    assert (await guest.post(f"{site}/public/reply", json=reply)).status_code == 404
    assert (await guest.get(f"{site}/public/photo/{ref}", follow_redirects=False)).status_code == 404


async def test_sections_are_checked(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    base = {
        "template": 0,
        "names": "A & B",
        "date": "2027-03-04",
        "venue": "",
        "address": "",
        "note": "",
        "phone": "",
        "schedule": [],
    }
    twice = [{"id": "a", "kind": "rsvp"}, {"id": "b", "kind": "rsvp"}]
    same_id = [{"id": "a", "kind": "text"}, {"id": "a", "kind": "photos"}]
    bad_kind = [{"id": "a", "kind": "html", "body": "<script>"}]
    for sections in (twice, same_id, bad_kind):
        response = await owner.post(BASE, json={"design": {**base, "sections": sections}})
        assert response.status_code == 422, sections


DESIGN = {
    "template": 110,
    "names": "Ananya & Arjun",
    "date": "2027-02-14T18:00",
    "venue": "Palace Lawns",
    "address": "Jaipur",
    "note": "",
    "phone": "+91 98765 43210",
    "schedule": [
        {"name": "Haldi", "date": "2027-02-12T10:00", "venue": "Poolside Lawn", "dress": "Yellow & white"},
        {"name": "Wedding", "date": "2027-02-14T18:00", "venue": "Palace Lawns"},
    ],
    "bride": {"name": "Ananya Sharma", "parents": "Mr. Rajesh & Mrs. Meera Sharma", "intro": "Architect"},
    "groom": {"name": "Arjun Mehta", "parents": "Mr. Vikram & Mrs. Kavita Mehta"},
    "story": "We met at a friend's wedding.",
    "hashtag": "#AnArjunStory",
    "contacts": [{"name": "Rahul", "phone": "+91 99999 11111"}],
}


async def test_signature_design_and_event_rsvp(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    made = await owner.post("/api/v1/invitation-sites", json={"design": DESIGN})
    assert made.status_code == 200, made.text
    site_id = made.json()["id"]

    guest = await make_client()
    public = (await guest.get(f"/api/v1/invitation-sites/{site_id}/public")).json()
    assert public["template"] == 110
    assert public["bride"]["parents"] == "Mr. Rajesh & Mrs. Meera Sharma"
    assert public["groom"]["intro"] == ""  # missing fields fill with defaults
    assert public["schedule"][0]["dress"] == "Yellow & white"
    assert public["travel"] == ""

    reply = {
        "guest_id": str(uuid.uuid4()),
        "name": "Kiran",
        "attendance": "Coming",
        "party": 2,
        "note": "",
        "events": ["Haldi", "Wedding"],
        "dietary": "Jain",
    }
    sent = await guest.post(f"/api/v1/invitation-sites/{site_id}/public/reply", json=reply)
    assert sent.status_code == 200, sent.text
    declined = {**reply, "guest_id": str(uuid.uuid4()), "attendance": "Can't come"}
    response = await guest.post(f"/api/v1/invitation-sites/{site_id}/public/reply", json=declined)
    assert response.status_code == 200

    replies = (await owner.get(f"/api/v1/invitation-sites/{site_id}/replies")).json()
    by_party = sorted(replies, key=lambda r: r["party"])
    assert by_party[0]["events"] == [] and by_party[0]["party"] == 0
    assert by_party[1]["events"] == ["Haldi", "Wedding"] and by_party[1]["dietary"] == "Jain"


async def test_template_range_and_old_designs(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    too_far = await owner.post("/api/v1/invitation-sites", json={"design": {**DESIGN, "template": 120}})
    assert too_far.status_code == 422
    old = {k: v for k, v in DESIGN.items() if k not in {"bride", "groom", "story", "hashtag", "contacts"}}
    old["template"] = 3
    old["schedule"] = [{"name": "Haldi", "date": "", "venue": ""}]
    assert (await owner.post("/api/v1/invitation-sites", json={"design": old})).status_code == 200
