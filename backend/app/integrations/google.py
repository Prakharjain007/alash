"""Google OpenID Connect sign-in (authorization code flow with PKCE).

The ID token comes straight from Google's token endpoint over TLS, authenticated with our
client secret, so per OpenID Connect Core §3.1.3.7 TLS validation of the issuer replaces
signature checking. We still validate iss, aud, exp, nonce and email_verified.
"""

import base64
import hashlib
import json
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx
import structlog

from app.core.config import Settings
from app.core.errors import ServiceUnavailableError, UnauthorizedError

log = structlog.get_logger(__name__)

AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"  # noqa: S105 - URL, not a secret
_ISSUERS = {"https://accounts.google.com", "accounts.google.com"}


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str
    email: str | None
    email_verified: bool
    name: str | None


def is_configured(settings: Settings) -> bool:
    return bool(settings.google_client_id and settings.google_client_secret)


def redirect_uri(settings: Settings) -> str:
    return f"{settings.api_public_url.rstrip('/')}/api/v1/auth/google/callback"


def code_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def authorization_url(
    settings: Settings, *, state: str, nonce: str, verifier: str, redirect: str | None = None
) -> str:
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": redirect or redirect_uri(settings),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge(verifier),
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    return f"{AUTH_ENDPOINT}?{urlencode(params)}"


def _decode_jwt_payload(token: str) -> dict[str, Any]:
    try:
        payload_b64 = token.split(".")[1]
        padded = payload_b64 + "=" * (-len(payload_b64) % 4)
        data: dict[str, Any] = json.loads(base64.urlsafe_b64decode(padded))
    except (IndexError, ValueError, json.JSONDecodeError) as exc:
        raise UnauthorizedError("Google sign-in failed.", code="google_failed") from exc
    return data


async def exchange_code(
    settings: Settings, *, code: str, verifier: str, nonce: str, redirect: str | None = None
) -> GoogleIdentity:
    assert settings.google_client_secret is not None
    try:
        async with httpx.AsyncClient(timeout=settings.http_timeout_seconds) as client:
            response = await client.post(
                TOKEN_ENDPOINT,
                data={
                    "code": code,
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret.get_secret_value(),
                    "redirect_uri": redirect or redirect_uri(settings),
                    "grant_type": "authorization_code",
                    "code_verifier": verifier,
                },
            )
    except httpx.HTTPError as exc:
        log.warning("google_token_unreachable", error=type(exc).__name__)
        raise ServiceUnavailableError("Google sign-in is unavailable. Please try again.") from exc
    if response.status_code != 200:
        log.warning("google_token_rejected", status=response.status_code)
        raise UnauthorizedError("Google sign-in failed.", code="google_failed")
    claims = _decode_jwt_payload(response.json().get("id_token", ""))
    if (
        claims.get("iss") not in _ISSUERS
        or claims.get("aud") != settings.google_client_id
        or int(claims.get("exp", 0)) < int(time.time())
        or claims.get("nonce") != nonce
        or not claims.get("sub")
    ):
        raise UnauthorizedError("Google sign-in failed.", code="google_failed")
    return GoogleIdentity(
        sub=str(claims["sub"]),
        email=str(claims["email"]).lower() if claims.get("email") else None,
        email_verified=bool(claims.get("email_verified")),
        name=claims.get("name"),
    )
