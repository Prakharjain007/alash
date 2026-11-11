"""The studio's WhatsApp, social and custom links reach the pages clients and guests see."""

from tests.conftest import ClientFactory
from tests.helpers import owner_with_studio
from tests.integration.test_gallery import _gallery_with_photos


async def test_links_with_kinds_on_the_client_gallery(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    saved = await owner.patch(
        "/api/v1/studios/current",
        json={
            "whatsapp": "9876543210",
            "instagram": "https://instagram.com/kesar",
            "other_links": [{"label": "Pinterest", "url": "https://pinterest.com/kesar"}],
        },
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["other_links"] == [{"label": "Pinterest", "url": "https://pinterest.com/kesar"}]
    too_many = [{"label": f"L{i}", "url": f"https://x.com/{i}"} for i in range(6)]
    assert (await owner.patch("/api/v1/studios/current", json={"other_links": too_many})).status_code == 422

    gallery, _ = await _gallery_with_photos(owner)
    visitor = await make_client()
    meta = (await visitor.get(f"/api/v1/g/{gallery['code']}")).json()
    assert [(x["kind"], x["url"]) for x in meta["studio_links"]] == [
        ("whatsapp", "https://wa.me/919876543210"),
        ("instagram", "https://instagram.com/kesar"),
        ("other", "https://pinterest.com/kesar"),
    ]
