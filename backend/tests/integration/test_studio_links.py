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


async def test_selection_link_opens_as_that_person(make_client: ClientFactory) -> None:
    from urllib.parse import parse_qs, urlparse

    owner = await owner_with_studio(make_client)
    gallery, _ = await _gallery_with_photos(owner)
    code = gallery["code"]
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    browser = await make_client()
    # This browser first opened the view-only link.
    await browser.post(f"/api/v1/g/{code}/access", json={"pin": "246813"})
    assert (await browser.get(f"/api/v1/g/{code}")).json()["has_access"] is True
    # The personal selection link asks for the PIN again so it opens as the couple, not a viewer.
    assert (await browser.get(f"/api/v1/g/{code}", params={"s": token})).json()["has_access"] is False
    await browser.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    meta = (await browser.get(f"/api/v1/g/{code}", params={"s": token})).json()
    assert meta["has_access"] is True and meta["me"]["kind"] == "selector"
