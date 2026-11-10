"""Error reports never carry request bodies, cookies, tokens or user details."""

from app.core.observability import _redact_url, _scrub


def test_scrub_removes_personal_and_secret_data() -> None:
    event = {
        "request": {
            "url": "https://app.example.in/api/v1/g/abc/selfie",
            "data": "<selfie bytes>",
            "cookies": {"session": "s"},
            "query_string": "token=signed",
            "headers": {"Cookie": "session=s", "X-CSRF-Token": "t", "User-Agent": "UA"},
        },
        "user": {"ip_address": "1.2.3.4"},
    }
    out = _scrub(event, None)
    request = out["request"]
    assert "data" not in request and "cookies" not in request and "query_string" not in request
    assert request["headers"] == {"Cookie": "[removed]", "X-CSRF-Token": "[removed]", "User-Agent": "UA"}
    assert "user" not in out
    assert request["url"] == "https://app.example.in/api/v1/g/[redacted]/selfie"


def test_urls_lose_codes_and_tokens() -> None:
    assert _redact_url("/api/v1/img/abc.def?x=1") == "/api/v1/img/[redacted]"
    assert _redact_url("/api/v1/guest/123456/photos") == "/api/v1/guest/[redacted]/photos"
    assert _redact_url("/api/v1/invitations/tok") == "/api/v1/invitations/[redacted]"
    assert _redact_url("/api/v1/bookings/1") == "/api/v1/bookings/1"
