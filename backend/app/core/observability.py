"""Optional error reporting to Sentry (DEPLOYMENT.md, Operations). Off unless SENTRY_DSN is set.

Privacy (DPDP, SECURITY.md): no request bodies (selfies, photos, form data), no cookies or headers,
no user IPs and no local variables are sent; only the exception, its stack and the route.
"""

from typing import Any

from app.core.config import Settings

_SCRUB_HEADERS = {"cookie", "authorization", "x-csrf-token", "x-razorpay-signature"}


def _scrub(event: Any, _hint: Any) -> Any:
    request = event.get("request") or {}
    request.pop("data", None)
    request.pop("cookies", None)
    request.pop("query_string", None)  # gallery codes and signed image tokens live here
    headers = request.get("headers") or {}
    for name in list(headers):
        if name.lower() in _SCRUB_HEADERS:
            headers[name] = "[removed]"
    event.pop("user", None)
    return event


def init_sentry(settings: Settings, component: str) -> bool:
    if not settings.sentry_dsn:
        return False
    import sentry_sdk

    sentry_sdk.init(
        dsn=settings.sentry_dsn.get_secret_value(),
        environment=settings.env,
        server_name=component,
        send_default_pii=False,
        include_local_variables=False,
        max_request_body_size="never",
        traces_sample_rate=0.0,  # errors only: stays inside the free tier
        before_send=_scrub,
    )
    return True
