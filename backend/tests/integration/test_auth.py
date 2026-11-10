from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import respx
from sqlalchemy import update

from app.core.config import get_settings
from app.database.session import session_factory
from app.features.auth.models import AuthSession
from tests.conftest import Api, ClientFactory
from tests.helpers import PASSWORD, last_message, otp_from, register, token_from


async def test_register_signs_in_and_sends_verification(client: Api) -> None:
    me = await register(client, "Priya@Example.com", "Priya")
    assert me["user"]["email"] == "priya@example.com"
    assert me["user"]["email_verified"] is False
    assert me["active_studio"] is None
    assert client.cookies.get("sid") and client.cookies.get("csrf_token")
    assert "verify-email?token=" in last_message("priya@example.com").body
    assert (await client.get("/api/v1/auth/me")).status_code == 200


async def test_duplicate_email_rejected(make_client: ClientFactory) -> None:
    await register(await make_client(), "dup@example.com")
    response = await (await make_client()).post(
        "/api/v1/auth/register",
        json={"email": "dup@example.com", "password": PASSWORD, "full_name": "X"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


async def test_login_success_and_generic_failure(make_client: ClientFactory) -> None:
    await register(await make_client(), "login@example.com")
    fresh = await make_client()
    wrong = await fresh.post(
        "/api/v1/auth/login", json={"email": "login@example.com", "password": "nope-nope-nope"}
    )
    unknown = await fresh.post(
        "/api/v1/auth/login", json={"email": "ghost@example.com", "password": "nope-nope-nope"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]
    ok = await fresh.post("/api/v1/auth/login", json={"email": "LOGIN@example.com", "password": PASSWORD})
    assert ok.status_code == 200
    assert ok.json()["user"]["email"] == "login@example.com"


async def test_logout_revokes_session(client: Api) -> None:
    await register(client, "out@example.com")
    sid = client.cookies.get("sid")
    assert (await client.post("/api/v1/auth/logout")).status_code == 204
    client.cookies.set("sid", sid or "")
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_login_rate_limited_per_email(client: Api) -> None:
    await register(client, "brute@example.com")
    for _ in range(10):
        await client.post(
            "/api/v1/auth/login", json={"email": "brute@example.com", "password": "wrong-wrong-1"}
        )
    blocked = await client.post(
        "/api/v1/auth/login", json={"email": "brute@example.com", "password": PASSWORD}
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0


async def test_password_reset_flow(make_client: ClientFactory) -> None:
    first = await make_client()
    await register(first, "reset@example.com")
    other = await make_client()
    response = await other.post("/api/v1/auth/password-reset/request", json={"email": "reset@example.com"})
    assert response.status_code == 202
    token = token_from(last_message("reset@example.com"))
    new_password = "a-brand-new-password"
    done = await other.post(
        "/api/v1/auth/password-reset/confirm", json={"token": token, "password": new_password}
    )
    assert done.status_code == 200
    # Existing sessions are revoked, the old password stops working, the token is single-use.
    assert (await first.get("/api/v1/auth/me")).status_code == 401
    old = await other.post("/api/v1/auth/login", json={"email": "reset@example.com", "password": PASSWORD})
    assert old.status_code == 401
    new = await other.post(
        "/api/v1/auth/login", json={"email": "reset@example.com", "password": new_password}
    )
    assert new.status_code == 200
    assert new.json()["user"]["email_verified"] is True
    again = await other.post(
        "/api/v1/auth/password-reset/confirm", json={"token": token, "password": new_password}
    )
    assert again.status_code == 422


async def test_password_reset_unknown_email_is_silent(client: Api) -> None:
    response = await client.post("/api/v1/auth/password-reset/request", json={"email": "ghost@example.com"})
    assert response.status_code == 202
    from app.integrations import messaging

    assert messaging.OUTBOX == []


async def test_email_verification(client: Api) -> None:
    await register(client, "verify@example.com")
    token = token_from(last_message("verify@example.com"))
    assert (await client.post("/api/v1/auth/email/verify", json={"token": token})).status_code == 200
    assert (await client.get("/api/v1/auth/me")).json()["user"]["email_verified"] is True
    assert (await client.post("/api/v1/auth/email/verify", json={"token": token})).status_code == 422


async def test_phone_otp_creates_account_then_signs_in(make_client: ClientFactory) -> None:
    client = await make_client()
    sent = await client.post("/api/v1/auth/otp/request", json={"phone": "98765 43210"})
    assert sent.status_code == 202
    code = otp_from(last_message("+919876543210"))
    verified = await client.post("/api/v1/auth/otp/verify", json={"phone": "+919876543210", "code": code})
    assert verified.status_code == 200
    user_id = verified.json()["user"]["id"]
    assert verified.json()["user"]["phone"] == "+919876543210"
    # Same phone later signs into the same account.
    second = await make_client()
    await second.post("/api/v1/auth/otp/request", json={"phone": "+919876543210"})
    code = otp_from(last_message("+919876543210"))
    again = await second.post("/api/v1/auth/otp/verify", json={"phone": "+919876543210", "code": code})
    assert again.json()["user"]["id"] == user_id


async def test_otp_locks_after_too_many_wrong_codes(client: Api) -> None:
    await client.post("/api/v1/auth/otp/request", json={"phone": "+919800011122"})
    code = otp_from(last_message("+919800011122"))
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        response = await client.post(
            "/api/v1/auth/otp/verify", json={"phone": "+919800011122", "code": wrong}
        )
        assert response.status_code == 401
    locked = await client.post("/api/v1/auth/otp/verify", json={"phone": "+919800011122", "code": code})
    assert locked.status_code == 401


async def test_otp_request_rate_limited(client: Api) -> None:
    for _ in range(3):
        assert (
            await client.post("/api/v1/auth/otp/request", json={"phone": "+919811122233"})
        ).status_code == 202
    assert (await client.post("/api/v1/auth/otp/request", json={"phone": "+919811122233"})).status_code == 429


async def test_invalid_phone_rejected(client: Api) -> None:
    response = await client.post("/api/v1/auth/otp/request", json={"phone": "12345"})
    assert response.status_code == 422


async def test_idle_session_expires(client: Api) -> None:
    await register(client, "idle@example.com")
    async with session_factory()() as db:
        await db.execute(update(AuthSession).values(last_seen_at=datetime.now(UTC) - timedelta(days=8)))
        await db.commit()
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_profile_update(client: Api) -> None:
    await register(client, "profile@example.com", "Old Name")
    response = await client.patch("/api/v1/auth/me", json={"full_name": "New Name"})
    assert response.json()["user"]["full_name"] == "New Name"


async def test_google_not_configured(client: Api) -> None:
    response = await client.get("/api/v1/auth/google/start", follow_redirects=False)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "google_not_configured"


async def test_google_sign_in_flow(client: Api, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import base64
    import json

    settings = get_settings()
    monkeypatch.setattr(settings, "google_client_id", "client-123.apps.googleusercontent.com")
    from pydantic import SecretStr

    monkeypatch.setattr(settings, "google_client_secret", SecretStr("shh"))
    start = await client.get("/api/v1/auth/google/start", follow_redirects=False)
    assert start.status_code == 302
    params = parse_qs(urlparse(start.headers["location"]).query)
    assert params["code_challenge_method"] == ["S256"]
    state, nonce = params["state"][0], params["nonce"][0]

    claims = {
        "iss": "https://accounts.google.com",
        "aud": "client-123.apps.googleusercontent.com",
        "exp": int(datetime.now(UTC).timestamp()) + 300,
        "nonce": nonce,
        "sub": "google-sub-1",
        "email": "guser@gmail.com",
        "email_verified": True,
        "name": "Google User",
    }
    payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    with respx.mock:
        respx.post("https://oauth2.googleapis.com/token").mock(
            return_value=httpx.Response(200, json={"id_token": f"h.{payload}.s"})
        )
        callback = await client.get(
            "/api/v1/auth/google/callback",
            params={"code": "abc", "state": state},
            follow_redirects=False,
        )
    assert callback.status_code == 302
    assert callback.headers["location"].endswith("/onboarding")
    me = (await client.get("/api/v1/auth/me")).json()
    assert me["user"]["email"] == "guser@gmail.com" and me["user"]["has_google"]


async def test_google_callback_rejects_bad_state(client: Api) -> None:
    response = await client.get(
        "/api/v1/auth/google/callback",
        params={"code": "abc", "state": "forged"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert response.headers["location"].endswith("/login?error=google")
