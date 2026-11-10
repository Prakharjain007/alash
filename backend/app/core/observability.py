"""Optional error reporting to Sentry (DEPLOYMENT.md, Operations). Off unless SENTRY_DSN is set.

Privacy (DPDP, SECURITY.md): no request bodies (selfies, photos, form data), no cookies or headers
with credentials, no user IPs, no local variables and no log breadcrumbs (logs can hold phone
numbers) are sent. Gallery codes, guest codes and signed tokens are cut out of URLs. Only the
exception, its stack and the route name leave the server.
"""

import re
from typing import Any

from app.core.config import Settings

_SCRUB_HEADERS = {"cookie", "authorization", "x-csrf-token", "x-razorpay-signature", "referer"}
# Path segments that are secrets or access codes: /g/{code}, /guest/{code}, /img/{token}, ...
_SECRET_PATH = re.compile(r"/(g|guest|img|share|invitations|storage/local)/[^/?#]+")
_initialised = False


def _redact_url(url: str) -> str:
    return _SECRET_PATH.sub(lambda m: f"/{m.group(1)}/[redacted]", url.split("?", 1)[0])


def _scrub(event: Any, _hint: Any) -> Any:
    request = event.get("request") or {}
    request.pop("data", None)
    request.pop("cookies", None)
    request.pop("query_string", None)
    if isinstance(request.get("url"), str):
        request["url"] = _redact_url(request["url"])
    headers = request.get("headers") or {}
    for name in list(headers):
        if name.lower() in _SCRUB_HEADERS:
            headers[name] = "[removed]"
    if isinstance(event.get("transaction"), str):
        event["transaction"] = _redact_url(event["transaction"])
    event.pop("user", None)
    event.pop("breadcrumbs", None)
    return event


def init_sentry(settings: Settings, component: str) -> bool:
    """Initialises once per process; a later call (the API importing the job app) is a no-op."""
    global _initialised
    if _initialised or not settings.sentry_dsn:
        return _initialised
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    from sentry_sdk.integrations.starlette import StarletteIntegration

    sentry_sdk.init(
        dsn=settings.sentry_dsn.get_secret_value(),
        environment=settings.env,
        server_name=component,
        send_default_pii=False,
        include_local_variables=False,
        max_request_body_size="never",
        max_breadcrumbs=0,
        traces_sample_rate=0.0,  # errors only: stays inside the free tier
        # route function names, not URLs that contain codes and tokens
        integrations=[
            StarletteIntegration(transaction_style="endpoint"),
            FastApiIntegration(transaction_style="endpoint"),
        ],
        before_send=_scrub,
    )
    _initialised = True
    return True
