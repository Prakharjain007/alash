"""Payment screenshots and photos: decoded, size-checked and re-encoded as a JPEG of at most 1600px."""

import base64
import binascii
import io

from PIL import Image, UnidentifiedImageError

from app.core.errors import UnprocessableError


def screenshot_bytes(encoded: str | None) -> bytes | None:
    if not encoded:
        return None
    try:
        raw = base64.b64decode(encoded, validate=True)
        with Image.open(io.BytesIO(raw), formats=["PNG", "JPEG"]) as image:
            if image.width * image.height > 8_000_000:
                raise ValueError("Image is too large")
            image.thumbnail((1600, 1600))
            out = io.BytesIO()
            image.convert("RGB").save(out, "JPEG", quality=85)
            return out.getvalue()
    except (ValueError, OSError, Image.DecompressionBombError, UnidentifiedImageError, binascii.Error) as exc:
        raise UnprocessableError("Choose a smaller PNG or JPEG screenshot.", code="bad_proof_image") from exc
