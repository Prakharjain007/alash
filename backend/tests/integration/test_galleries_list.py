from datetime import UTC, datetime, timedelta

from sqlalchemy import update

from app.database.session import session_factory
from app.features.gallery.models import Gallery, Selector
from tests.conftest import ClientFactory
from tests.helpers import add_member, booking_payload, create_client_record, owner_with_studio


async def _booking_gallery(owner, title: str) -> str:  # type: ignore[no-untyped-def]
    client_id = await create_client_record(owner, f"{title} family")
    booking = (
        await owner.post(
            "/api/v1/bookings", json={**booking_payload(client_id, title=title), "acknowledge_clashes": True}
        )
    ).json()
    gallery = (await owner.get(f"/api/v1/galleries/orders/{booking['id']}")).json()
    return str(gallery["id"])


async def test_status_tabs_counts_and_search(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    ids = {
        name: await _booking_gallery(owner, name) for name in ("Draft", "Shared", "Choosing", "Done", "Old")
    }
    now = datetime.now(UTC)
    async with session_factory()() as db:
        for name in ("Shared", "Choosing", "Done", "Old"):
            await db.execute(update(Gallery).where(Gallery.id == ids[name]).values(published=True))
        await db.execute(update(Gallery).where(Gallery.id == ids["Shared"]).values(selection_enabled=False))
        await db.execute(
            update(Selector)
            .where(Selector.gallery_id == ids["Done"], Selector.is_primary)
            .values(submitted_at=now)
        )
        await db.execute(
            update(Gallery).where(Gallery.id == ids["Old"]).values(expires_at=now - timedelta(days=1))
        )
        await db.commit()

    res = await owner.get("/api/v1/galleries")
    assert res.status_code == 200, res.text
    page = res.json()
    status = {g["booking_title"]: g["status"] for g in page["items"]}
    assert status == {
        "Draft": "not_shared",
        "Shared": "shared",
        "Choosing": "in_selection",
        "Done": "selection_done",
        "Old": "expired",
    }
    assert page["total"] == 5 and page["counts"] == {
        "not_shared": 1,
        "shared": 1,
        "in_selection": 1,
        "selection_done": 1,
        "expired": 1,
    }
    done = next(g for g in page["items"] if g["booking_title"] == "Done")
    assert done["selector_count"] >= 1 and done["submitted_count"] == 1 and done["photo_count"] == 0

    tab = (await owner.get("/api/v1/galleries", params={"status": "in_selection"})).json()
    assert [g["booking_title"] for g in tab["items"]] == ["Choosing"] and tab["total"] == 1
    found = (await owner.get("/api/v1/galleries", params={"q": "done fam"})).json()
    assert [g["booking_title"] for g in found["items"]] == ["Done"]
    paged = (await owner.get("/api/v1/galleries", params={"limit": 2, "offset": 4})).json()
    assert len(paged["items"]) == 1 and paged["total"] == 5


async def test_galleries_list_permissions_and_isolation(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    await _booking_gallery(owner, "Ours")
    staff, _ = await add_member(owner, make_client, "photo@example.com", "photographer", "Aman")
    assert (await staff.get("/api/v1/galleries")).status_code == 403
    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    theirs = (await other.get("/api/v1/galleries")).json()
    assert theirs["items"] == [] and theirs["total"] == 0
