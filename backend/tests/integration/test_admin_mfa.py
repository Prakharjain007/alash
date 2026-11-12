"""The admin area needs an authenticator-app code per session; gallery PIN changes sign out
earlier visitors; picks can't pass the limit."""

import time
from urllib.parse import parse_qs, urlparse

from sqlalchemy import update

from app.core import totp
from app.database.session import session_factory
from app.features.auth.models import User
from tests.conftest import ClientFactory
from tests.helpers import PASSWORD, owner_with_studio, register
from tests.integration.test_gallery import _gallery_with_photos


def test_totp_matches_the_rfc_test_vector() -> None:
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # "12345678901234567890" (RFC 6238 appendix B)
    assert totp.code_at(secret, now=59) == "287082"
    assert totp.verify(secret, "287082", now=59) == 1
    assert totp.verify(secret, "287082", now=59, after_step=1) is None  # used once already
    assert totp.verify(secret, "000000", now=59) is None


async def test_admin_area_needs_an_authenticator_code(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    # people who aren't platform admins can't tell the step exists either
    assert (await owner.get("/api/v1/auth/mfa")).status_code == 404
    admin = await make_client()
    await register(admin, "admin@example.com")
    async with session_factory()() as db:
        await db.execute(update(User).where(User.email == "admin@example.com").values(is_superadmin=True))
        await db.commit()
    blocked = await admin.get("/api/v1/admin/overview")
    assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "mfa_required"
    assert (await admin.get("/api/v1/auth/mfa")).json() == {"enabled": False, "passed": False}
    setup = (await admin.post("/api/v1/auth/mfa/setup")).json()
    assert setup["otpauth_uri"].startswith("otpauth://totp/") and "<svg" in setup["qr_svg"]
    wrong = await admin.post("/api/v1/auth/mfa/confirm", json={"code": "000000"})
    assert wrong.status_code == 401
    code = totp.code_at(setup["secret"])
    assert (await admin.post("/api/v1/auth/mfa/confirm", json={"code": code})).status_code == 204
    assert (await admin.get("/api/v1/admin/overview")).status_code == 200
    assert (await admin.post("/api/v1/auth/mfa/setup")).status_code == 409  # can't silently replace it

    # a new session asks again; the code just used can't be replayed
    again = await make_client()
    signed_in = await again.post(
        "/api/v1/auth/login", json={"email": "admin@example.com", "password": PASSWORD}
    )
    assert signed_in.status_code == 200, signed_in.text
    assert (await again.get("/api/v1/admin/overview")).status_code == 403
    assert (await again.post("/api/v1/auth/mfa/verify", json={"code": code})).status_code == 401
    next_code = totp.code_at(setup["secret"], now=time.time() + totp.STEP_SECONDS)
    assert (await again.post("/api/v1/auth/mfa/verify", json={"code": next_code})).status_code == 204
    assert (await again.get("/api/v1/admin/overview")).status_code == 200


async def test_changing_the_pin_signs_out_earlier_visitors(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, _ = await _gallery_with_photos(owner, 1)
    code = gallery["code"]
    viewer = await make_client()
    assert (await viewer.post(f"/api/v1/g/{code}/access", json={"pin": "246813"})).status_code == 204
    assert (await viewer.get(f"/api/v1/g/{code}")).json()["has_access"] is True
    await owner.patch(f"/api/v1/galleries/orders/{gallery['order_id']}", json={"pin": "975310"})
    assert (await viewer.get(f"/api/v1/g/{code}")).json()["has_access"] is False
    assert (await viewer.post(f"/api/v1/g/{code}/access", json={"pin": "975310"})).status_code == 204
    assert (await viewer.get(f"/api/v1/g/{code}")).json()["has_access"] is True


async def test_picks_stop_at_the_limit_even_when_sent_together(make_client: ClientFactory) -> None:
    import asyncio

    owner = await owner_with_studio(make_client)
    gallery, photos = await _gallery_with_photos(owner, 3)  # pick limit 2
    code = gallery["code"]
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    couple = await make_client()
    await couple.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    results = await asyncio.gather(
        *(couple.put(f"/api/v1/g/{code}/picks/{p['id']}", json={"mark": "selected"}) for p in photos)
    )
    assert sorted(r.status_code for r in results).count(409) == 1
