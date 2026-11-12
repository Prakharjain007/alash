"""Gallery image delivery: signed, expiring, cacheable URLs; watermark applied on the fly.

The backend decides who may see a photo and encodes that in an HMAC-signed token (key, size,
watermark text, expiry). `GET /api/v1/img/{token}` checks the signature only, so Cloudflare can
cache the response at the edge (ADR 0007, revised: no separate Worker in V1).
"""

import asyncio
import io
import time
from functools import lru_cache
from urllib.parse import quote

from fastapi import APIRouter, Response
from PIL import Image, ImageDraw, ImageFont

from app.core import security
from app.core.config import get_settings
from app.core.errors import ForbiddenError, NotFoundError
from app.integrations.storage import get_storage

router = APIRouter(tags=["images"], include_in_schema=False)

URL_TTL = 2 * 86_400


def _expiry() -> int:
    # Round to the day so the same photo keeps the same URL (and cache entry) for a day.
    now = int(time.time())
    return now - now % 86_400 + URL_TTL


def image_url(key: str | None, *, watermark: str | None = None, download: str | None = None) -> str | None:
    if not key:
        return None
    payload: dict[str, object] = {"k": key}
    if watermark:
        payload["w"] = watermark[:60]
    if download:
        payload["d"] = download[:120]
    secret = get_settings().secret_key.get_secret_value()
    body = dict(payload, exp=_expiry())
    import base64
    import json

    encoded = base64.urlsafe_b64encode(json.dumps(body, separators=(",", ":")).encode()).decode().rstrip("=")
    token = f"{encoded}.{security.hmac_digest(secret, 'img:' + encoded)}"
    return f"{get_settings().api_public_url.rstrip('/')}/api/v1/img/{token}"


def _verify(token: str) -> dict[str, object] | None:
    import base64
    import json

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


def watermark(data: bytes, text: str) -> bytes:
    with Image.open(io.BytesIO(data)) as source:
        image = source.convert("RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    size = max(14, image.width // 28)
    font = _font(size)
    box = draw.textbbox((0, 0), text, font=font)
    w, h = box[2] - box[0], box[3] - box[1]
    margin = size
    draw.text(
        (image.width - w - margin, image.height - h - margin * 1.4),
        text,
        font=font,
        fill=(255, 255, 255, 150),
        stroke_width=max(1, size // 18),
        stroke_fill=(0, 0, 0, 90),
    )
    out = io.BytesIO()
    Image.alpha_composite(image, overlay).convert("RGB").save(out, "WEBP", quality=82)
    return out.getvalue()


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
    if payload.get("w"):
        # Pillow work takes ~50-150 ms per 2048 px image: keep it off the event loop
        data = await asyncio.to_thread(watermark, data, str(payload["w"]))
    headers = {
        "Cache-Control": "public, max-age=86400, immutable",
        "Content-Security-Policy": "default-src 'none'",
    }
    if payload.get("d"):
        headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(str(payload['d']))}"
    return Response(content=data, media_type="image/webp", headers=headers)
