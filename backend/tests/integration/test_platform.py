"""Health checks, error format, security headers, CSRF and origin checks."""

from tests.conftest import Api
from tests.helpers import create_studio, register


async def test_liveness_and_readiness(client: Api) -> None:
    assert (await client.get("/health")).json() == {"status": "ok", "database": None}
    ready = await client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "up"


async def test_security_headers_and_request_id(client: Api) -> None:
    response = await client.get("/health", headers={"X-Request-ID": "abc12345-req"})
    assert response.headers["x-request-id"] == "abc12345-req"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "default-src 'none'" in response.headers["content-security-policy"]
    bad = await client.get("/health", headers={"X-Request-ID": "bad id with spaces"})
    assert bad.headers["x-request-id"] != "bad id with spaces"


async def test_unknown_route_uses_error_format(client: Api) -> None:
    response = await client.get("/api/v1/nope")
    assert response.status_code == 404
    body = response.json()["error"]
    assert body["code"] == "not_found"
    assert body["request_id"] == response.headers["x-request-id"]


async def test_validation_errors_list_fields(client: Api) -> None:
    response = await client.post(
        "/api/v1/auth/register", json={"email": "bad", "password": "short", "full_name": ""}
    )
    assert response.status_code == 422
    fields = {d["field"] for d in response.json()["error"]["details"]}
    assert {"email", "password", "full_name"} <= fields


async def test_unauthenticated_requests_are_rejected(client: Api) -> None:
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"


async def test_csrf_token_required_for_unsafe_methods(client: Api) -> None:
    await register(client, "csrf@example.com")
    response = await client.post(
        "/api/v1/studios", json={"name": "No Token"}, headers={"X-CSRF-Token": "wrong"}
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"
    await create_studio(client)  # with the right token it works


async def test_untrusted_origin_blocked(client: Api) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "a@example.com", "password": "x"},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "bad_origin"


async def test_oversized_body_rejected(client: Api) -> None:
    response = await client.post(
        "/api/v1/auth/login", content=b"x" * 1_100_000, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 413
