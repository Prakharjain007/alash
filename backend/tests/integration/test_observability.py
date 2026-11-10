"""Error reports never carry request bodies, cookies, tokens or user details."""

from app.core.observability import _scrub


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
