"""The client IP used for rate limits comes from the trusted edge header when configured."""

import pytest

from app.core import rate_limit
from app.core.config import Settings, get_settings

SCOPE = {"type": "http", "client": ("10.0.0.5", 1234), "headers": [(b"cf-connecting-ip", b"203.0.113.9")]}


def test_socket_peer_by_default() -> None:
    assert rate_limit.ip_from_scope(SCOPE) == "10.0.0.5"


def test_edge_header_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    configured = get_settings().model_copy(update={"client_ip_header": "cf-connecting-ip"})
    monkeypatch.setattr(rate_limit, "get_settings", lambda: configured)
    assert rate_limit.ip_from_scope(SCOPE) == "203.0.113.9"
    # header missing (e.g. health checks from inside the network): fall back to the peer
    assert rate_limit.ip_from_scope({**SCOPE, "headers": []}) == "10.0.0.5"
    assert isinstance(configured, Settings)
