import httpx

from tests.conftest import Api, ClientFactory
from tests.helpers import create_studio, owner_with_studio, register

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


async def test_create_studio_makes_caller_owner(client: Api) -> None:
    await register(client, "o@example.com")
    studio = await create_studio(client, "Shutter Stories")
    assert studio["name"] == "Shutter Stories" and studio["onboarding_completed"] is False
    me = (await client.get("/api/v1/auth/me")).json()
    assert me["active_studio"]["role"] == "owner"
    assert "team.manage" in me["active_studio"]["capabilities"]
    mine = (await client.get("/api/v1/studios/mine")).json()
    assert [s["name"] for s in mine] == ["Shutter Stories"]


async def test_studio_routes_need_a_studio(client: Api) -> None:
    await register(client, "nostudio@example.com")
    response = await client.get("/api/v1/studios/current")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "studio_required"


async def test_update_profile_and_validation(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    ok = await owner.patch(
        "/api/v1/studios/current",
        json={
            "brand_color": "#AA3366",
            "city": "Indore",
            "instagram": "https://instagram.com/lenslight",
            "phone": "9876543210",
        },
    )
    assert ok.status_code == 200
    assert ok.json()["phone"] == "+919876543210" and ok.json()["brand_color"] == "#AA3366"
    bad = await owner.patch("/api/v1/studios/current", json={"brand_color": "red"})
    assert bad.status_code == 422


async def _upload_logo(owner: Api, data: bytes, content_type: str = "image/png") -> httpx.Response:
    ticket = await owner.post(
        "/api/v1/studios/current/logo/upload",
        json={"content_type": content_type, "size_bytes": len(data)},
    )
    assert ticket.status_code == 200, ticket.text
    body = ticket.json()
    put = await owner.put(
        body["upload_url"].replace("http://testserver", ""), content=data, headers=body["headers"]
    )
    assert put.status_code == 204, put.text
    return await owner.put("/api/v1/studios/current/logo", json={"key": body["key"]})


async def test_logo_upload_flow(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    saved = await _upload_logo(owner, PNG)
    assert saved.status_code == 200
    logo_url = saved.json()["logo_url"]
    fetched = await owner.get(logo_url.replace("http://testserver", ""))
    assert fetched.status_code == 200 and fetched.content == PNG


async def test_logo_rejects_non_images(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    response = await _upload_logo(owner, b"<svg onload=alert(1)>" + b" " * 20)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_image"


async def test_logo_key_must_belong_to_studio(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    response = await owner.put(
        "/api/v1/studios/current/logo",
        json={"key": "studios/00000000-0000-0000-0000-000000000000/logo/x.png"},
    )
    assert response.status_code == 422


async def test_tampered_upload_link_rejected(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    ticket = (
        await owner.post(
            "/api/v1/studios/current/logo/upload",
            json={"content_type": "image/png", "size_bytes": 10},
        )
    ).json()
    url = ticket["upload_url"].replace("http://testserver", "")
    response = await owner.put(url[:-3] + "abc", content=PNG, headers=ticket["headers"])
    assert response.status_code == 403


async def test_complete_onboarding(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    response = await owner.post("/api/v1/studios/current/onboarding/complete")
    assert response.json()["onboarding_completed"] is True
    assert (await owner.get("/api/v1/auth/me")).json()["active_studio"]["onboarding_completed"] is True


async def test_switch_active_studio(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    second = await create_studio(owner, "Second Studio")
    first = next(s for s in (await owner.get("/api/v1/studios/mine")).json() if s["name"] != "Second Studio")
    switched = await owner.put("/api/v1/auth/active-studio", json={"studio_id": first["id"]})
    assert switched.json()["active_studio"]["id"] == first["id"]
    stranger = await make_client()
    await register(stranger, "stranger@example.com")
    denied = await stranger.put("/api/v1/auth/active-studio", json={"studio_id": second["id"]})
    assert denied.status_code == 404


async def test_new_studio_starts_in_solo_mode_until_someone_joins(make_client: ClientFactory) -> None:
    from tests.helpers import add_member

    owner = await owner_with_studio(make_client)
    assert (await owner.get("/api/v1/studios/current")).json()["solo_mode"] is True
    turned_off = await owner.patch("/api/v1/studios/current", json={"solo_mode": False})
    assert turned_off.json()["solo_mode"] is False
    await owner.patch("/api/v1/studios/current", json={"solo_mode": True})
    # leaving the switch out keeps it
    assert (await owner.patch("/api/v1/studios/current", json={"city": "Indore"})).json()["solo_mode"] is True
    await add_member(owner, make_client, "p@example.com", "photographer", "P")
    assert (await owner.get("/api/v1/studios/current")).json()["solo_mode"] is False
