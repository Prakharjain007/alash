"""Image links end in .webp (so Cloudflare caches them by default), carry long cache headers,
and offer a 1280 px screen size made from the display copy."""

import io
from urllib.parse import parse_qs, urlparse

from PIL import Image

from app.features.gallery.images import SCREEN_EDGE, render
from tests.conftest import ClientFactory
from tests.helpers import owner_with_studio
from tests.integration.test_gallery import _gallery_with_photos


def _webp(width: int, height: int) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), "teal").save(out, "WEBP")
    return out.getvalue()


def test_screen_size_scales_down_never_up() -> None:
    big = _webp(2048, 1365)
    with Image.open(io.BytesIO(render(big, width=SCREEN_EDGE))) as scaled:
        assert scaled.size == (1280, 853) and scaled.format == "WEBP"
    small = _webp(800, 600)
    assert render(small, width=SCREEN_EDGE) == small  # already small: sent as stored
    with Image.open(io.BytesIO(render(big, text="Studio", width=SCREEN_EDGE))) as marked:
        assert marked.size == (1280, 853)


async def test_image_links_are_cacheable_webp(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _gallery_with_photos(owner, 1)
    code = gallery["code"]
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    couple = await make_client()
    await couple.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    meta = (await couple.get(f"/api/v1/g/{code}")).json()
    folder = meta["folders"][0]["id"]
    photo = (await couple.get(f"/api/v1/g/{code}/folders/{folder}/photos")).json()["items"][0]
    for field in ("thumb_url", "display_url", "screen_url"):
        url = photo[field]
        assert url.endswith(".webp")  # Cloudflare caches by extension without a cache rule
        response = await couple.get(url.replace("http://testserver", ""))
        assert response.status_code == 200 and response.headers["content-type"] == "image/webp"
        assert response.headers["cache-control"] == "public, max-age=86400, immutable"
        assert "set-cookie" not in response.headers  # a cookie would stop the edge caching it
    # links issued before the extension still open
    old = photo["thumb_url"].replace("http://testserver", "").removesuffix(".webp")
    assert (await couple.get(old)).status_code == 200
