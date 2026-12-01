"""Gallery image delivery: signed, expiring, cacheable URLs; watermark applied on the fly.

The backend decides who may see a photo and encodes that in an HMAC-signed token (key, size,
watermark text, expiry). `GET /api/v1/img/{token}.webp` checks the signature only, so Cloudflare can
cache the response at the edge (ADR 0007, revised: no separate Worker in V1). The `.webp` ending
matters: Cloudflare caches by file extension unless a cache rule says otherwise, so with it every
image is cached at the edge by default and repeat views never reach our servers.

Sizes: the stored 400 px thumbnail and 2048 px display copy, plus a 1280 px "screen" size made on
the fly from the display copy (and then cached at the edge) for phones and small laptops.
"""

import asyncio
import io
import json
import time
from functools import lru_cache
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Response
from PIL import Image, ImageDraw, ImageFont

from app.core import security
from app.core.config import get_settings
from app.core.errors import ForbiddenError, NotFoundError
from app.integrations.storage import get_storage

router = APIRouter(tags=["images"], include_in_schema=False)

URL_TTL = 2 * 86_400
SCREEN_EDGE = 1280  # full view on phones: sharp at 3x on a 390 px-wide screen
SOCIAL_EDGE = 1080  # "social" downloads: Instagram's and WhatsApp's own size


def _expiry() -> int:
    # Round to the day so the same photo keeps the same URL (and cache entry) for a day.
    now = int(time.time())
    return now - now % 86_400 + URL_TTL


def image_url(
    key: str | None,
    *,
    watermark: str | None = None,
    download: str | None = None,
    width: int | None = None,
) -> str | None:
    """A signed link to a stored WebP copy; `width` scales it down on delivery (never up)."""
    if not key:
        return None
    payload: dict[str, object] = {"k": key}
    if width:
        payload["s"] = width
    if watermark:
        payload["w"] = watermark[:400]
    if download:
        payload["d"] = download[:120]
    secret = get_settings().secret_key.get_secret_value()
    body = dict(payload, exp=_expiry())
    import base64
    import json

    encoded = base64.urlsafe_b64encode(json.dumps(body, separators=(",", ":")).encode()).decode().rstrip("=")
    token = f"{encoded}.{security.hmac_digest(secret, 'img:' + encoded)}"
    return f"{get_settings().api_public_url.rstrip('/')}/api/v1/img/{token}.webp"


def _verify(token: str) -> dict[str, object] | None:
    import base64
    import json

    token = token.removesuffix(".webp")  # links from before the extension still work
    try:
        encoded, signature = token.rsplit(".", 1)
    except ValueError:
        return None
    secret = get_settings().secret_key.get_secret_value()
    if not security.constant_time_equals(signature, security.hmac_digest(secret, "img:" + encoded)):
        return None
    try:
        payload: dict[str, object] = json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))
    except ValueError:
        return None
    if int(str(payload.get("exp", 0))) < int(time.time()):
        return None
    return payload


@lru_cache(maxsize=8)
def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    return ImageFont.load_default(size=size)


# The studio's watermark style travels inside the signed token as a compact JSON "spec":
#   t: text, l: storage key of a logo (used instead of text), p: position (e.g. "bottom_right"),
#   z: width as % of the photo's width, o: opacity %, m: margin as % of the photo's shorter side.
# Links signed before styles existed carry plain text; they render with the default style.
DEFAULT_SPEC: dict[str, Any] = {"p": "bottom_right", "z": 22, "o": 60, "m": 3}


def parse_spec(watermark: str) -> dict[str, Any]:
    if watermark.startswith("{"):
        try:
            spec = json.loads(watermark)
        except ValueError:
            spec = None
        if isinstance(spec, dict):
            return {**DEFAULT_SPEC, **spec}
    return {**DEFAULT_SPEC, "t": watermark}


def render(
    data: bytes, *, text: str | None = None, width: int | None = None, logo: bytes | None = None
) -> bytes:
    """Scales the copy down to `width` and/or draws the watermark (`text` is its spec), in one decode
    and encode."""
    with Image.open(io.BytesIO(data)) as source:
        resize = bool(width and max(source.size) > width)
        if not text and not resize:
            return data  # already small enough: send the stored copy as it is
        if resize:
            source.thumbnail((width, width), Image.Resampling.LANCZOS)  # type: ignore[arg-type]
        if not text:
            out = io.BytesIO()
            source.convert("RGB").save(out, "WEBP", quality=80, method=4)
            return out.getvalue()
        image = source.convert("RGBA")
    return _draw_watermark(image, parse_spec(text), logo)


def watermark(data: bytes, text: str, logo: bytes | None = None) -> bytes:
    return render(data, text=text, logo=logo)


def _mark_image(image: Image.Image, spec: dict[str, Any], logo: bytes | None) -> Image.Image | None:
    """The watermark itself (logo or text) at its final size, before opacity."""
    target_w = max(8, round(image.width * min(max(float(spec["z"]), 3), 80) / 100))
    if logo:
        try:
            with Image.open(io.BytesIO(logo)) as raw:
                mark: Image.Image | None = raw.convert("RGBA")
        except OSError, ValueError:
            mark = None
        if mark is not None and mark.width and mark.height:
            scale = min(target_w / mark.width, image.height * 0.5 / mark.height)
            size = (max(1, round(mark.width * scale)), max(1, round(mark.height * scale)))
            return mark.resize(size, Image.Resampling.LANCZOS)
    text = str(spec.get("t") or "").strip()
    if not text:
        return None
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    box = probe.textbbox((0, 0), text, font=_font(100))
    font_size = max(10, min(400, round(100 * target_w / max(1, box[2] - box[0]))))
    font = _font(font_size)
    stroke = max(1, font_size // 18)
    box = probe.textbbox((0, 0), text, font=font, stroke_width=stroke)
    out = Image.new("RGBA", (int(box[2] - box[0]) + 2, int(box[3] - box[1]) + 2), (0, 0, 0, 0))
    ImageDraw.Draw(out).text(
        (-box[0] + 1, -box[1] + 1),
        text,
        font=font,
        fill=(255, 255, 255, 255),
        stroke_width=stroke,
        stroke_fill=(0, 0, 0, 150),
    )
    return out


def _draw_watermark(image: Image.Image, spec: dict[str, Any], logo: bytes | None = None) -> bytes:
    mark = _mark_image(image, spec, logo)
    if mark is not None:
        opacity = min(max(float(spec["o"]), 5), 100) / 100
        mark.putalpha(mark.getchannel("A").point(lambda a: round(a * opacity)))
        margin = round(min(image.size) * min(max(float(spec["m"]), 0), 20) / 100)
        row, _, col = str(spec["p"]).partition("_")
        if not col:  # "center"
            row, col = "center", "center"
        x = {"left": margin, "center": (image.width - mark.width) // 2}.get(
            col, image.width - mark.width - margin
        )
        y = {"top": margin, "center": (image.height - mark.height) // 2}.get(
            row, image.height - mark.height - margin
        )
        overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
        overlay.alpha_composite(mark, (max(0, x), max(0, y)))
        image = Image.alpha_composite(image, overlay)
    out = io.BytesIO()
    image.convert("RGB").save(out, "WEBP", quality=82)
    return out.getvalue()


_logos: dict[str, bytes] = {}


async def logo_bytes(spec_text: str | None) -> bytes | None:
    """The studio logo a spec asks for, kept in memory (a new upload gets a new key)."""
    if not spec_text:
        return None
    key = parse_spec(spec_text).get("l")
    if not key:
        return None
    key = str(key)
    if key not in _logos:
        try:
            data = await get_storage().get(key)
        except FileNotFoundError:
            return None
        if len(_logos) > 64:
            _logos.clear()
        _logos[key] = data
    return _logos[key]


@router.get("/img/{token}")
async def deliver(token: str) -> Response:
    payload = _verify(token)
    if payload is None:
        raise ForbiddenError("This image link has expired. Reload the gallery.", code="image_expired")
    key = str(payload["k"])
    try:
        data = await get_storage().get(key)  # one read; a missing key is a 404
    except FileNotFoundError:
        raise NotFoundError() from None
    text = str(payload["w"]) if payload.get("w") else None
    width = int(str(payload["s"])) if payload.get("s") else None
    if text or width:
        # Pillow work takes ~50-150 ms per 2048 px image: keep it off the event loop. Cloudflare
        # caches the result, so this runs about once per image per day.
        logo = await logo_bytes(text)
        data = await asyncio.to_thread(render, data, text=text, width=width, logo=logo)
    headers = {
        "Cache-Control": "public, max-age=86400, immutable",
        "Content-Security-Policy": "default-src 'none'",
    }
    if payload.get("d"):
        headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(str(payload['d']))}"
    return Response(content=data, media_type="image/webp", headers=headers)
