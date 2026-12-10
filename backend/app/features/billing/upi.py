"""UPI payments for studios in India: a pay link and QR for an exact amount, paid straight into the
studio's own bank account. No gateway, no fee, nothing passes through Studio Slate."""

import base64
import io
from urllib.parse import quote

import segno

# A UPI ID (VPA) looks like name@bank: letters, digits, dot, dash or underscore before the @.
VPA_PATTERN = r"^[A-Za-z0-9._-]{2,256}@[A-Za-z][A-Za-z0-9.-]{1,63}$"


def pay_uri(vpa: str, payee: str, amount_paise: int, note: str) -> str:
    """The standard `upi://pay` link every UPI app opens, for exactly this amount in rupees."""
    rupees = f"{amount_paise // 100}.{amount_paise % 100:02d}"
    params = {"pa": vpa, "pn": payee[:50], "am": rupees, "cu": "INR", "tn": note[:50]}
    return "upi://pay?" + "&".join(f"{k}={quote(v, safe='@.')}" for k, v in params.items())


def qr_png(uri: str, scale: int = 6) -> bytes:
    out = io.BytesIO()
    segno.make(uri, error="m").save(out, kind="png", scale=scale, border=2)
    return out.getvalue()


def qr_data_uri(uri: str, scale: int = 6) -> str:
    """The QR as a PNG data URI, for pages that show it inline."""
    return f"data:image/png;base64,{base64.b64encode(qr_png(uri, scale)).decode()}"
