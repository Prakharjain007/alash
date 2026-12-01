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


def _bright_box(data: bytes) -> tuple[int, int, int, int] | None:
    """Where the (white) watermark landed on a black photo."""
    with Image.open(io.BytesIO(data)) as im:
        return im.convert("L").point(lambda v: 255 if v > 128 else 0).getbbox()


def test_watermark_style_sets_position_size_and_strength() -> None:
    black = io.BytesIO()
    Image.new("RGB", (1000, 600), "black").save(black, "WEBP")
    photo = black.getvalue()
    spec = '{"t":"Aangan Studio","p":"top_left","z":30,"o":100,"m":5}'
    box = _bright_box(render(photo, text=spec))
    assert box is not None
    left, top, right, _ = box
    assert left < 60 and top < 60  # top left, about 30 px (5% of 600) in
    assert 230 < right - left < 330  # about 30% of the width
    bottom = _bright_box(render(photo, text='{"t":"Aangan Studio","p":"bottom_right","z":30,"o":100,"m":5}'))
    assert bottom is not None and bottom[2] > 900 and bottom[3] > 540
    faint = _bright_box(render(photo, text='{"t":"Aangan Studio","p":"center","z":30,"o":10,"m":0}'))
    assert faint is None  # 10% white on black stays under the threshold
    # a logo replaces the text and keeps its proportions
    logo = io.BytesIO()
    Image.new("RGBA", (200, 100), (255, 255, 255, 255)).save(logo, "PNG")
    marked = _bright_box(
        render(photo, text='{"l":"x","p":"center","z":20,"o":100,"m":0}', logo=logo.getvalue())
    )
    assert (
        marked is not None
        and abs((marked[2] - marked[0]) - 200) <= 2
        and abs((marked[3] - marked[1]) - 100) <= 2
    )
    # links signed before styles existed (plain text) still render
    assert _bright_box(render(photo, text="Old Studio")) is not None


async def test_saved_watermark_style_reaches_viewer_links(make_client: ClientFactory) -> None:
    import base64
    import json

    owner = await owner_with_studio(make_client)
    gallery, _ = await _gallery_with_photos(owner, 1)
    saved = await owner.put(
        "/api/v1/galleries/watermark",
        json={
            "mode": "text",
            "text": "AS Films",
            "position": "top_left",
            "size": 30,
            "opacity": 80,
            "margin": 4,
        },
    )
    assert saved.status_code == 200 and saved.json()["style"]["position"] == "top_left"
    assert (await owner.put("/api/v1/galleries/watermark", json={"size": 99})).status_code == 422
    viewer = await make_client()
    code = gallery["code"]
    await viewer.post(f"/api/v1/g/{code}/access", json={"pin": "246813"})
    meta = (await viewer.get(f"/api/v1/g/{code}")).json()
    item = (await viewer.get(f"/api/v1/g/{code}/folders/{meta['folders'][0]['id']}/photos")).json()["items"][
        0
    ]
    token = item["display_url"].rsplit("/", 1)[1].removesuffix(".webp").split(".")[0]
    payload = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
    spec = json.loads(payload["w"])
    assert spec == {"p": "top_left", "z": 30, "o": 80, "m": 4, "t": "AS Films"}
    image = await viewer.get(item["display_url"].replace("http://testserver", ""))
    assert image.status_code == 200
    # logo mode without a logo falls back to the text
    await owner.put("/api/v1/galleries/watermark", json={"mode": "logo"})
    assert (await owner.get("/api/v1/galleries/watermark")).json()["logo_url"] is None
