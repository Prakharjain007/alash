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
