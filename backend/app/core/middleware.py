"""Pure-ASGI middleware: request IDs + access logs, security headers, body size limit,
and Origin checking for state-changing requests."""

import re
import time
import uuid
from collections.abc import Iterable

import structlog
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core import rate_limit

log = structlog.get_logger("access")

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9\-_.]{8,64}$")
_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _json_error(
    status: int, code: str, message: str, request_id: str | None
) -> tuple[bytes, list[tuple[bytes, bytes]]]:
    import json

    body = json.dumps(
        {"error": {"code": code, "message": message, "details": None, "request_id": request_id}}
    ).encode()
    return body, [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(body)).encode()),
    ]


class RequestContextMiddleware:
    """Assigns a request ID (or accepts a well-formed inbound one) and logs each request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        inbound = Headers(scope=scope).get("x-request-id", "")
        request_id = inbound if _REQUEST_ID_RE.match(inbound) else uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        ip = rate_limit.ip_from_scope(scope)
        scope["state"]["client_ip"] = ip
        rate_limit.current_ip.set(ip)
        start = time.perf_counter()
        status_holder = {"status": 500}

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                status_holder["status"] = message["status"]
                MutableHeaders(scope=message).append("X-Request-ID", request_id)
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            log.info(
                "request",
                method=scope["method"],
                path=scope["path"],
                status=status_holder["status"],
                duration_ms=round((time.perf_counter() - start) * 1000, 1),
            )


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp, *, hsts: bool) -> None:
        self.app = app
        self.hsts = hsts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        is_docs = scope["path"].startswith(("/docs", "/redoc", "/openapi.json"))

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("X-Content-Type-Options", "nosniff")
                headers.setdefault("X-Frame-Options", "DENY")
                headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
                headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
                headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
                if not is_docs:
                    headers.setdefault(
                        "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
                    )
                headers.setdefault("Cache-Control", "no-store")
                if self.hsts:
                    headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains")
            await send(message)

        await self.app(scope, receive, send_wrapper)


class BodySizeLimitMiddleware:
    """Rejects bodies larger than `max_bytes`, by Content-Length and while streaming."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        max_bytes: int,
        exempt_prefixes: Iterable[str] = (),
        path_limits: dict[str, int] | None = None,
    ) -> None:
        self.app = app
        self.max_bytes = max_bytes
        self.exempt = tuple(exempt_prefixes)
        self.path_limits = path_limits or {}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"].startswith(self.exempt):
            await self.app(scope, receive, send)
            return
        request_id = scope.get("state", {}).get("request_id")
        max_bytes = self.path_limits.get(scope["path"], self.max_bytes)
        length = Headers(scope=scope).get("content-length")
        if length and length.isdigit() and int(length) > max_bytes:
            await self._reject(send, request_id)
            return
        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > max_bytes:
                    raise _TooLarge
            return message

        try:
            await self.app(scope, limited_receive, send)
        except _TooLarge:
            await self._reject(send, request_id)

    async def _reject(self, send: Send, request_id: str | None) -> None:
        body, headers = _json_error(413, "payload_too_large", "The request body is too large.", request_id)
        await send({"type": "http.response.start", "status": 413, "headers": headers})
        await send({"type": "http.response.body", "body": body})


class _TooLarge(Exception):
    pass


class OriginCheckMiddleware:
    """Blocks state-changing requests whose Origin header is present but not trusted.

    Defence in depth on top of SameSite cookies and the CSRF token (ADR 0004).
    Requests without an Origin header (server-to-server, webhooks) pass through to
    their own authentication checks.
    """

    def __init__(
        self, app: ASGIApp, *, allowed_origins: Iterable[str], exempt_prefixes: Iterable[str] = ()
    ) -> None:
        self.app = app
        self.allowed = {o.rstrip("/") for o in allowed_origins}
        self.exempt = tuple(exempt_prefixes)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["method"] in _UNSAFE_METHODS
            and not scope["path"].startswith(self.exempt)
        ):
            origin = Headers(scope=scope).get("origin")
            if origin and origin.rstrip("/") not in self.allowed:
                body, headers = _json_error(
                    403,
                    "bad_origin",
                    "Request origin is not allowed.",
                    scope.get("state", {}).get("request_id"),
                )
                await send({"type": "http.response.start", "status": 403, "headers": headers})
                await send({"type": "http.response.body", "body": body})
                return
        await self.app(scope, receive, send)
