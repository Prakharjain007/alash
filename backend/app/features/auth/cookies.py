"""Session and CSRF cookies (ADR 0004).

The CSRF token is an HMAC of the session token, so it can't be forged or "tossed" in from a
sibling subdomain, and it changes whenever the session does.
"""

from fastapi import Response

from app.core import security
from app.core.config import get_settings


def csrf_for(session_token: str) -> str:
    return security.hmac_digest(get_settings().secret_key.get_secret_value(), f"csrf:{session_token}")


def set_auth_cookies(response: Response, session_token: str) -> None:
    settings = get_settings()
    max_age = settings.session_max_age_days * 86_400
    response.set_cookie(
        settings.session_cookie_name,
        session_token,
        max_age=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        domain=settings.cookie_domain,
        path="/",
    )
    response.set_cookie(
        settings.csrf_cookie_name,
        csrf_for(session_token),
        max_age=max_age,
        httponly=False,  # the frontend reads it and echoes it in X-CSRF-Token
        secure=settings.cookie_secure,
        samesite="lax",
        domain=settings.cookie_domain,
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    settings = get_settings()
    for name in (settings.session_cookie_name, settings.csrf_cookie_name):
        response.delete_cookie(
            name,
            domain=settings.cookie_domain,
            path="/",
            secure=settings.cookie_secure,
            samesite="lax",
        )
