"""Shares: photos ticked on the studio's disk, uploaded as web copies behind a view-and-download link,
kept apart from the booking's album and selection."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from app.database.session import session_factory
from app.features.media.models import Photo
from app.features.shares.models import Share
from app.features.shares.service import expire_shares
from tests.conftest import Api, ClientFactory
from tests.helpers import add_member, booking_payload, create_client_record, owner_with_studio
from tests.integration.test_media import jpeg, start, upload


def _later(days: int = 10) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


async def _share(owner: Api, **body: object) -> dict:  # type: ignore[type-arg]
    response = await owner.post(
        "/api/v1/shares", json={"title": "Sangeet picks", "expires_on": _later(), **body}
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def _code(share: dict) -> str:  # type: ignore[type-arg]
    return str(share["link"]).rsplit("/", 1)[1]


async def test_standalone_share_uploads_and_opens_without_a_booking(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    share = await _share(owner, message="Your favourites from Saturday")
    assert share["order_id"] is None and share["photo_count"] == 0 and not share["has_pin"]
    assert "/share/" in share["link"]

    photo = await upload(owner, share["folder_id"], jpeg())
    assert photo["status"] == "ready"
    # Originals stay on the studio's disk: nothing waits for Drive, staging is gone.
    async with session_factory()() as db:
        row = await db.get_one(Photo, photo["id"])
        assert (row.order_id, row.drive_status, row.faces_status, row.staging_key) == (
            None,
            "skipped",
            "off",
            None,
        )
        assert row.thumb_key and f"/web/s{share['id'].replace('-', '')}/" in row.thumb_key

    detail = (await owner.get(f"/api/v1/shares/{share['id']}")).json()
    assert (detail["photo_count"], detail["ready_count"]) == (1, 1) and detail["cover_url"]

    # RAW files can't be shown on a link.
    raw = await owner.post(
        f"/api/v1/media/folders/{share['folder_id']}/uploads",
        json={
            "files": [{"filename": "IMG_1.CR3", "size_bytes": 10, "content_type": "application/octet-stream"}]
        },
    )
    assert raw.json()["tickets"] == [] and "RAW" in raw.json()["rejected"][0]

    guest = await make_client()
    public = (await guest.get(f"/api/v1/public/shares/{_code(share)}")).json()
    assert public["studio_name"] and public["needs_pin"] is False
    assert public["message"] == "Your favourites from Saturday"
    (only,) = public["photos"]
    assert only["download_url"].endswith(".webp") and only["thumb_url"]

    missing = await guest.get("/api/v1/public/shares/not-a-code")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "share_not_found"


async def test_booking_share_stays_out_of_the_album(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    share = await _share(owner, order_id=booking["id"], pin="2468")
    assert share["order_title"] == booking["title"] and share["has_pin"]
    await upload(owner, share["folder_id"], jpeg())

    folders = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()
    assert share["folder_id"] not in {f["id"] for f in folders}
    assert all(f["photo_count"] == 0 for f in folders if "photo_count" in f)
    listed = (await owner.get("/api/v1/shares", params={"order_id": booking["id"]})).json()
    assert [s["id"] for s in listed] == [share["id"]]

    guest = await make_client()
    locked = (await guest.get(f"/api/v1/public/shares/{_code(share)}")).json()
    assert locked["needs_pin"] and locked["photos"] is None
    wrong = await guest.post(f"/api/v1/public/shares/{_code(share)}/open", json={"pin": "1111"})
    assert wrong.status_code == 401 and wrong.json()["error"]["code"] == "wrong_pin"
    opened = (await guest.post(f"/api/v1/public/shares/{_code(share)}/open", json={"pin": "2468"})).json()
    assert len(opened["photos"]) == 1

    # Removing the PIN opens it to anyone with the link.
    changed = await owner.patch(f"/api/v1/shares/{share['id']}", json={"remove_pin": True})
    assert changed.status_code == 200 and not changed.json()["has_pin"]
    assert len((await guest.get(f"/api/v1/public/shares/{_code(share)}")).json()["photos"]) == 1


async def test_expiry_and_delete(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    share = await _share(owner)
    await upload(owner, share["folder_id"], jpeg())
    past = await owner.post("/api/v1/shares", json={"title": "Old", "expires_on": "2020-01-01"})
    assert past.status_code == 422 and past.json()["error"]["code"] == "past_date"

    async with session_factory()() as db:
        row = await db.get_one(Share, share["id"])
        row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        await db.commit()
    guest = await make_client()
    ended = await guest.get(f"/api/v1/public/shares/{_code(share)}")
    assert ended.status_code == 403 and ended.json()["error"]["code"] == "share_expired"

    assert await expire_shares() >= 1
    async with session_factory()() as db:
        assert (await db.scalars(select(Photo).where(Photo.share_id == row.id))).all() == []
    listed = (await owner.get("/api/v1/shares")).json()
    assert listed[0]["expired"] and listed[0]["photo_count"] == 0
    reopen = await owner.patch(f"/api/v1/shares/{share['id']}", json={"expires_on": _later()})
    assert reopen.json()["error"]["code"] == "share_ended"

    other = await _share(owner)
    ticket = await start(owner, other["folder_id"], jpeg())
    assert ticket["photo_id"]
    assert (await owner.delete(f"/api/v1/shares/{other['id']}")).status_code == 204
    assert (await owner.get(f"/api/v1/shares/{other['id']}")).status_code == 404


async def test_share_permissions(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    share = await _share(owner)
    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    assert (await other.get(f"/api/v1/shares/{share['id']}")).status_code == 404
    assert (await other.get("/api/v1/shares")).json() == []
    assert (
        await other.post(f"/api/v1/media/folders/{share['folder_id']}/uploads", json={"files": []})
    ).status_code in (
        404,
        422,
    )

    photographer, _ = await add_member(owner, make_client, "p@example.com", "photographer", "Pia")
    # Standalone shares are for owners and managers; booking shares follow the booking's access.
    assert (await photographer.get("/api/v1/shares")).status_code == 403
    denied = await photographer.post("/api/v1/shares", json={"title": "Mine", "expires_on": _later()})
    assert denied.status_code == 403
    assert (await photographer.get(f"/api/v1/shares/{share['id']}")).status_code == 403
