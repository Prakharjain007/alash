"""Razorpay REST API (orders, subscriptions with UPI AutoPay, refunds) and signature checks.

Test-mode keys in development and CI; live keys only from the production secret store
(ADR 0011). The browser only ever receives the public key id.
"""

import hashlib
import hmac
from typing import Any

import httpx
import structlog

from app.core.config import get_settings
from app.core.errors import ServiceUnavailableError

log = structlog.get_logger(__name__)
API = "https://api.razorpay.com/v1"


def configured() -> bool:
    s = get_settings()
    return bool(s.razorpay_key_id and s.razorpay_key_secret)


def _auth() -> tuple[str, str]:
    s = get_settings()
    if not (s.razorpay_key_id and s.razorpay_key_secret):
        raise ServiceUnavailableError("Payments aren't set up yet.", code="payments_not_configured")
    return s.razorpay_key_id, s.razorpay_key_secret.get_secret_value()


async def _post(path: str, body: dict[str, Any]) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=get_settings().http_timeout_seconds, auth=_auth()) as client:
        response = await client.post(f"{API}{path}", json=body)
    if response.status_code >= 400:
        log.error("razorpay_error", path=path, status=response.status_code, body=response.text[:300])
        raise ServiceUnavailableError(
            "The payment provider didn't respond. Try again.", code="payment_provider"
        )
    data: dict[str, Any] = response.json()
    return data


async def create_order(amount_paise: int, receipt: str, notes: dict[str, str]) -> dict[str, Any]:
    return await _post(
        "/orders",
        {"amount": amount_paise, "currency": "INR", "receipt": receipt[:40], "notes": notes},
    )


async def create_subscription(plan_id: str, total_count: int, notes: dict[str, str]) -> dict[str, Any]:
    # Razorpay subscriptions support cards and UPI AutoPay mandates.
    return await _post(
        "/subscriptions",
        {"plan_id": plan_id, "total_count": total_count, "customer_notify": 1, "notes": notes},
    )


async def refund(payment_id: str, amount_paise: int) -> dict[str, Any]:
    return await _post(f"/payments/{payment_id}/refund", {"amount": amount_paise})


def _hmac(secret: str, message: str) -> str:
    return hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()


def verify_order_signature(order_id: str, payment_id: str, signature: str) -> bool:
    _, secret = _auth()
    return hmac.compare_digest(_hmac(secret, f"{order_id}|{payment_id}"), signature)


def verify_subscription_signature(payment_id: str, subscription_id: str, signature: str) -> bool:
    _, secret = _auth()
    return hmac.compare_digest(_hmac(secret, f"{payment_id}|{subscription_id}"), signature)


def verify_webhook(body: bytes, signature: str) -> bool:
    secret = get_settings().razorpay_webhook_secret
    if not secret:
        return False
    expected = hmac.new(secret.get_secret_value().encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)
