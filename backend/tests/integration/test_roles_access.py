"""The sales, accountant and view-only roles, a member's own access list, and the quotation's live
preview."""

from tests.conftest import ClientFactory
from tests.helpers import add_member, booking_payload, create_client_record, owner_with_studio


async def test_new_roles_have_their_access(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    sales, _ = await add_member(owner, make_client, "s@example.com", "sales", "Sana Sales")
    accountant, _ = await add_member(owner, make_client, "a@example.com", "accountant", "Amit Accounts")
    viewer, _ = await add_member(owner, make_client, "v@example.com", "viewer", "Vik View")

    # Sales books weddings; the accountant and the viewer can't.
    assert (await sales.post("/api/v1/bookings", json=booking_payload(client_id))).status_code == 201
    payload = booking_payload(client_id, acknowledge_clashes=True)
    assert (await accountant.post("/api/v1/bookings", json=payload)).status_code == 403
    assert (await viewer.post("/api/v1/bookings", json=payload)).status_code == 403
    # Everyone sees bookings and clients; only sales edits clients.
    for member in (sales, accountant, viewer):
        assert (await member.get("/api/v1/bookings")).status_code == 200
        assert (await member.get("/api/v1/clients")).status_code == 200
    assert (await viewer.patch(f"/api/v1/clients/{client_id}", json={"city": "X"})).status_code == 403
    # None of them manage the team.
    for member in (sales, accountant, viewer):
        invite = await member.post(
            "/api/v1/team/invitations", json={"email": "x@example.com", "role": "editor"}
        )
        assert invite.status_code == 403
    me = (await accountant.get("/api/v1/auth/me")).json()
    assert "billing.manage" in me["active_studio"]["capabilities"]
    assert "bookings.write" not in me["active_studio"]["capabilities"]


async def test_member_access_list_overrides_the_role(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    viewer, membership_id = await add_member(owner, make_client, "v@example.com", "viewer", "Vik View")
    assert (await viewer.patch(f"/api/v1/clients/{client_id}", json={"city": "X"})).status_code == 403

    access = await owner.put(
        f"/api/v1/team/members/{membership_id}/access",
        json={"capabilities": ["clients.read", "clients.write", "bookings.read_all"]},
    )
    assert access.status_code == 200, access.text
    assert access.json()["custom_access"] is True
    assert (await viewer.patch(f"/api/v1/clients/{client_id}", json={"city": "X"})).status_code == 200
    # Money was taken away with the custom list.
    me = (await viewer.get("/api/v1/auth/me")).json()
    assert "finance.read" not in me["active_studio"]["capabilities"]

    # A new role starts from that role's access again; null also resets.
    changed = await owner.patch(f"/api/v1/team/members/{membership_id}", json={"role": "accountant"})
    assert changed.json()["custom_access"] is False
    await owner.put(f"/api/v1/team/members/{membership_id}/access", json={"capabilities": ["crew.read"]})
    reset = await owner.put(f"/api/v1/team/members/{membership_id}/access", json={"capabilities": None})
    assert reset.json()["custom_access"] is False and "billing.manage" in reset.json()["capabilities"]


async def test_nobody_grants_more_than_they_have(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    manager, _ = await add_member(owner, make_client, "m@example.com", "manager", "Mona Manager")
    _, viewer_id = await add_member(owner, make_client, "v@example.com", "viewer", "Vik View")
    manager_id = next(
        m["id"] for m in (await owner.get("/api/v1/team/members")).json() if m["email"] == "m@example.com"
    )
    # Cut the manager down to team management and client reading.
    await owner.put(
        f"/api/v1/team/members/{manager_id}/access", json={"capabilities": ["team.manage", "clients.read"]}
    )
    too_much = await manager.put(
        f"/api/v1/team/members/{viewer_id}/access", json={"capabilities": ["billing.manage"]}
    )
    assert too_much.status_code == 403 and too_much.json()["error"]["code"] == "access_exceeds_own"
    fine = await manager.put(
        f"/api/v1/team/members/{viewer_id}/access", json={"capabilities": ["clients.read"]}
    )
    assert fine.status_code == 200
    # Owners can't be changed.
    owner_id = next(m["id"] for m in (await owner.get("/api/v1/team/members")).json() if m["role"] == "owner")
    blocked = await manager.put(f"/api/v1/team/members/{owner_id}/access", json={"capabilities": []})
    assert blocked.status_code == 403


async def test_quotation_live_preview_renders_unsaved_content(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    q = (await owner.post("/api/v1/billing/quotations/build", json={"order_id": booking["id"]})).json()
    content = {**q["content"], "intro": "Not saved yet"}
    preview = await owner.post(f"/api/v1/billing/quotations/{q['id']}/preview", json={"content": content})
    assert preview.status_code == 200 and preview.content.startswith(b"%PDF-")
    # Nothing was saved.
    again = (await owner.get(f"/api/v1/billing/quotations/{q['id']}")).json()
    assert again["content"]["intro"] != "Not saved yet"
    # Another studio can't preview it.
    other = await owner_with_studio(make_client, "b@example.com", "Studio B")
    stolen = await other.post(f"/api/v1/billing/quotations/{q['id']}/preview", json={"content": content})
    assert stolen.status_code == 404
