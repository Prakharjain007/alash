"""Invitation websites: signature designs keep the couple, story and program, and RSVPs keep events."""

import uuid

from tests.conftest import ClientFactory
from tests.helpers import owner_with_studio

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
