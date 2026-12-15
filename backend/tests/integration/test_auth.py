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

# Google's HTTP is mocked here with respx (or scoped by hand), not by the autouse fake.
OWN_GOOGLE_MOCK = True


async def test_sign_up_sends_a_link_that_signs_in(client: Api) -> None:
    sent = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "Priya@Example.com",
            "password": PASSWORD,
            "full_name": "Priya",
            "studio_name": "Lens",
        },
    )
    assert sent.status_code == 202
    assert client.cookies.get("sid") is None  # no account or session until the link is opened
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    message = last_message("priya@example.com")
    assert "verify-email?signup=" in message.body
    confirmed = await client.post("/api/v1/auth/register/confirm", json={"token": token_from(message)})
    assert confirmed.status_code == 200
    body = confirmed.json()
    assert body["me"]["user"]["email"] == "priya@example.com"
    assert body["me"]["user"]["email_verified"] is True  # the link proved the inbox
    assert body["studio_name"] == "Lens" and body["next"] is None
    assert client.cookies.get("sid") and client.cookies.get("csrf_token")
    assert (await client.get("/api/v1/auth/me")).status_code == 200


async def test_sign_up_never_reveals_registered_emails(make_client: ClientFactory) -> None:
    await register(await make_client(), "dup@example.com")
    taken = await (await make_client()).post(
        "/api/v1/auth/register",
        json={"email": "dup@example.com", "password": "another-password-1", "full_name": "X"},
    )
    fresh = await (await make_client()).post(
        "/api/v1/auth/register",
        json={"email": "new@example.com", "password": "another-password-1", "full_name": "X"},
    )
    assert taken.status_code == fresh.status_code == 202
    assert taken.json() == fresh.json()
    # the owner of the existing account is told instead, and their password is untouched
    assert "already have one" in last_message("dup@example.com").body
    login = await (await make_client()).post(
        "/api/v1/auth/login", json={"email": "dup@example.com", "password": PASSWORD}
    )
    assert login.status_code == 200


async def test_sign_up_link_keeps_only_same_site_next(client: Api) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "next@example.com", "password": PASSWORD, "full_name": "N", "next": r"/\evil.example"},
    )
    await client.post(
        "/api/v1/auth/register",
        json={"email": "next2@example.com", "password": PASSWORD, "full_name": "N", "next": "/invite/abc"},
    )
    bad = await client.post(
        "/api/v1/auth/register/confirm", json={"token": token_from(last_message("next@example.com"))}
    )
    assert bad.json()["next"] is None
    good = await client.post(
        "/api/v1/auth/register/confirm", json={"token": token_from(last_message("next2@example.com"))}
    )
    assert good.json()["next"] == "/invite/abc"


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


async def test_sign_up_links_work_once(make_client: ClientFactory) -> None:
    client = await make_client()
    await client.post(
        "/api/v1/auth/register", json={"email": "once@example.com", "password": PASSWORD, "full_name": "O"}
    )
    token = token_from(last_message("once@example.com"))
    assert (await client.post("/api/v1/auth/register/confirm", json={"token": token})).status_code == 200
    again = await (await make_client()).post("/api/v1/auth/register/confirm", json={"token": token})
    assert again.status_code == 422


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


async def test_mpin_links_verified_phone_and_signs_into_same_account(make_client: ClientFactory) -> None:
    owner = await make_client()
    await register(owner, "mobile-pin@example.com")
    phone = "+919822233355"
    pin = "583724"
    assert (await owner.post("/api/v1/auth/mpin/request", json={"phone": phone})).status_code == 202
    code = otp_from(last_message(phone))

    visitor = await make_client()
    assert (
        await visitor.post("/api/v1/auth/otp/verify", json={"phone": phone, "code": code})
    ).status_code == 401
    assert (
        await visitor.put("/api/v1/auth/mpin", json={"phone": phone, "code": code, "pin": pin})
    ).status_code == 401
    setup = await owner.put("/api/v1/auth/mpin", json={"phone": phone, "code": code, "pin": pin})
    assert setup.status_code == 200
    user = setup.json()["user"]
    assert user["has_mpin"] and user["phone"] == phone
    assert (
        await owner.put("/api/v1/auth/mpin", json={"phone": phone, "code": code, "pin": "726419"})
    ).status_code == 401
    assert (
        await visitor.post("/api/v1/auth/mpin/login", json={"phone": phone, "pin": "726419"})
    ).status_code == 401
    signed_in = await visitor.post("/api/v1/auth/mpin/login", json={"phone": phone, "pin": pin})
    assert signed_in.status_code == 200
    assert signed_in.json()["user"]["id"] == user["id"]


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


async def test_sign_in_methods_and_phone_off(client: Api, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    methods = await client.get("/api/v1/auth/methods")
    assert methods.json() == {"google": False, "phone": True}
    monkeypatch.setattr(get_settings(), "sms_provider", "off")
    assert (await client.get("/api/v1/auth/methods")).json()["phone"] is False
    refused = await client.post("/api/v1/auth/otp/request", json={"phone": "+919822233344"})
    assert refused.status_code == 503
    assert refused.json()["error"]["code"] == "phone_sign_in_off"


def test_production_allows_off_providers_but_not_console() -> None:
    import pytest
    from pydantic import SecretStr

    from app.core.config import Settings

    base = get_settings().model_dump()
    safe = dict(
        base,
        env="production",
        secret_key=SecretStr("x" * 48),
        cookie_secure=True,
        jobs_eager=False,
        cors_origins=["https://app.example.in"],
        email_provider="resend",
        resend_api_key=SecretStr("re_test"),
        sms_provider="off",
        whatsapp_provider="off",
        storage_provider="r2",
        r2_account_id="a",
        r2_access_key_id="b",
        r2_secret_access_key=SecretStr("c"),
        r2_bucket="d",
        encryption_key=SecretStr("k"),
        face_provider="onnx",
        face_detector_model="/models/yunet.onnx",
        face_embedder_model="/models/finetuned.onnx",
    )
    Settings.model_validate(safe)
    with pytest.raises(ValueError, match="SMS_PROVIDER must not be console"):
        Settings.model_validate(dict(safe, sms_provider="console"))
