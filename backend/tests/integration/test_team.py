from tests.conftest import ClientFactory
from tests.helpers import add_member, last_message, owner_with_studio, register, token_from


async def test_invite_and_accept(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    member, _ = await add_member(owner, make_client, "photo@example.com", "photographer", "Pooja")
    me = (await member.get("/api/v1/auth/me")).json()
    assert me["active_studio"]["role"] == "photographer"
    assert "team.manage" not in me["active_studio"]["capabilities"]
    roles = {m["email"]: m["role"] for m in (await owner.get("/api/v1/team/members")).json()}
    assert roles == {"owner@example.com": "owner", "photo@example.com": "photographer"}
    assert (await owner.get("/api/v1/team/invitations")).json() == []


async def test_invitation_preview_and_single_use(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await owner.post("/api/v1/team/invitations", json={"email": "ed@example.com", "role": "editor"})
    token = token_from(last_message("ed@example.com"))
    anonymous = await make_client()
    preview = await anonymous.get(f"/api/v1/invitations/{token}")
    assert preview.json()["studio_name"] == "Lens & Light Studio" and preview.json()["role"] == "editor"
    editor = await make_client()
    await register(editor, "ed@example.com")
    assert (await editor.post(f"/api/v1/invitations/{token}/accept")).status_code == 200
    someone = await make_client()
    await register(someone, "someone@example.com")
    assert (await someone.post(f"/api/v1/invitations/{token}/accept")).status_code == 404


async def test_owner_role_cannot_be_invited_or_changed(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    bad = await owner.post("/api/v1/team/invitations", json={"email": "x@example.com", "role": "owner"})
    assert bad.status_code == 422
    owner_membership = next(
        m for m in (await owner.get("/api/v1/team/members")).json() if m["role"] == "owner"
    )
    await add_member(owner, make_client, "mgr@example.com", "manager", "Manish")
    manager = await make_client()
    await manager.post(
        "/api/v1/auth/login", json={"email": "mgr@example.com", "password": "correct-horse-battery"}
    )
    blocked = await manager.patch(f"/api/v1/team/members/{owner_membership['id']}", json={"role": "editor"})
    assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "owner_protected"


async def test_staff_cannot_manage_team(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    photographer, _ = await add_member(owner, make_client, "p@example.com", "photographer", "P")
    response = await photographer.post(
        "/api/v1/team/invitations", json={"email": "z@example.com", "role": "editor"}
    )
    assert response.status_code == 403


async def test_change_role_and_remove_member(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    member, membership_id = await add_member(owner, make_client, "e@example.com", "editor", "Esha")
    changed = await owner.patch(f"/api/v1/team/members/{membership_id}", json={"role": "manager"})
    assert changed.json()["role"] == "manager"
    assert (await owner.delete(f"/api/v1/team/members/{membership_id}")).status_code == 204
    after = await member.get("/api/v1/clients")
    assert after.status_code == 403 and after.json()["error"]["code"] == "studio_required"


async def test_revoke_invitation(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    created = (
        await owner.post("/api/v1/team/invitations", json={"email": "r@example.com", "role": "editor"})
    ).json()
    token = token_from(last_message("r@example.com"))
    assert (await owner.delete(f"/api/v1/team/invitations/{created['id']}")).status_code == 204
    invitee = await make_client()
    await register(invitee, "r@example.com")
    assert (await invitee.post(f"/api/v1/invitations/{token}/accept")).status_code == 404


async def test_cannot_invite_existing_member(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await add_member(owner, make_client, "dupe@example.com", "editor", "D")
    again = await owner.post("/api/v1/team/invitations", json={"email": "dupe@example.com", "role": "editor"})
    assert again.status_code == 409
