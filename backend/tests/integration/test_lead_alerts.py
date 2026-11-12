"""New enquiries can also reach the studio's own WhatsApp (studio setting, off by default)."""

from app.integrations import messaging
from tests.conftest import ClientFactory
from tests.helpers import last_message, owner_with_studio
from tests.integration.test_gallery import _gallery_with_photos

STUDIO_WHATSAPP = "+919876543210"


async def test_enquiry_is_sent_to_the_studio_whatsapp_only_when_turned_on(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    saved = await owner.patch("/api/v1/studios/current", json={"whatsapp": "9876543210"})
    assert saved.status_code == 200 and saved.json()["lead_whatsapp_alerts"] is False  # off by default
    gallery, _ = await _gallery_with_photos(owner)
    visitor = await make_client()

    # Off: the enquiry lands in Leads and the bell, but no paid WhatsApp message goes out.
    await visitor.post(f"/api/v1/g/{gallery['code']}/enquire", json={"name": "Asha", "phone": "9800011111"})
    assert not [m for m in messaging.OUTBOX if m.to == STUDIO_WHATSAPP]
    on = await owner.patch("/api/v1/studios/current", json={"lead_whatsapp_alerts": True})
    assert on.json()["lead_whatsapp_alerts"] is True

    sent = await visitor.post(
        f"/api/v1/g/{gallery['code']}/enquire",
        json={
            "name": "Neha",
            "phone": "9800012345",
            "event_date": "2027-12-14",
            "message": "Wedding in Indore,\nthree functions",
        },
    )
    assert sent.status_code == 202, sent.text
    alert = last_message(STUDIO_WHATSAPP)
    assert alert.channel == "whatsapp" and alert.subject == "new_lead"
    assert "from Neha (+919800012345)" in alert.body
    assert "Event 14 Dec 2027." in alert.body
    assert '"Wedding in Indore, three functions"' in alert.body  # one line, as WhatsApp requires
    assert alert.body.endswith("/leads")

    # Turned off: the enquiry still lands in Leads and the bell, but nothing goes to WhatsApp.
    off = await owner.patch("/api/v1/studios/current", json={"lead_whatsapp_alerts": False})
    assert off.json()["lead_whatsapp_alerts"] is False
    before = len([m for m in messaging.OUTBOX if m.to == STUDIO_WHATSAPP])
    await visitor.post(
        f"/api/v1/g/{gallery['code']}/enquire", json={"name": "Ravi", "email": "ravi@example.com"}
    )
    assert len([m for m in messaging.OUTBOX if m.to == STUDIO_WHATSAPP]) == before
    leads = (await owner.get("/api/v1/leads")).json()
    assert [lead["name"] for lead in leads] == ["Ravi", "Neha", "Asha"]
