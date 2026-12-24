"""Uploads Google has whole but no browser ever confirmed (the tab closed on the last byte)."""

from datetime import UTC, date, datetime, timedelta

import httpx
from sqlalchemy import select

from app.database.session import session_factory
from app.features.maintenance import abandoned_uploads
from app.features.media.models import Photo
from app.features.media.rescue import finish_arrived
from tests.conftest import Api, ClientFactory
from tests.fake_google import google
from tests.helpers import booking_payload, create_client_record, owner_with_studio
from tests.integration.test_media import complete, connect_drive, jpeg, start, upload

OWN_GOOGLE_MOCK = True


def later(**time: int) -> datetime:
    return datetime.now(UTC) + timedelta(**time)


async def _folder(owner: Api) -> str:
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    folders = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()
    return str(folders[0]["id"])


async def _photos() -> dict[str, str]:
    async with session_factory()() as db:
        return {p.original_filename: str(p.status) for p in await db.scalars(select(Photo))}


async def test_a_photo_google_has_is_finished_without_the_browser(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder(owner)
    data = jpeg()
    name = "It_s a \\ photo.jpg"
    arrived = await start(owner, folder_id, data, name)
    google().send(arrived["drive_upload_url"], data)
    half = await start(owner, folder_id, data, "half.jpg")
    google().put(half["drive_upload_url"], data, start=0, end=100)
    with google().active():
        assert await finish_arrived() == (0, set())  # too soon: the browser may still be busy with it
        assert await finish_arrived(later(hours=2)) == (1, set())
        assert await finish_arrived(later(hours=2)) == (0, set())  # once is enough
        assert await abandoned_uploads(later(days=8)) == 1  # only the half one goes
    listed = (await owner.get(f"/api/v1/media/folders/{folder_id}/photos")).json()["items"]
    assert [p["status"] for p in listed] == ["ready"]
    assert listed[0]["thumb_url"]  # the web copies were made from the original
    # the browser comes back after all: told it's done, nothing doubled
    late = await complete(owner, arrived, "drv00000000001", data)
    assert late.status_code == 200 and late.json()["status"] == "ready"


async def test_the_last_chance_is_before_the_photo_is_dropped(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder(owner)
    ticket = await start(owner, folder_id, jpeg(), "late.jpg")
    google().send(ticket["drive_upload_url"], jpeg())
    with google().active():
        assert await abandoned_uploads(later(days=8)) == 0
    assert await _photos() == {"late.jpg": "ready"}


async def test_nothing_is_dropped_while_google_cannot_be_asked(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder(owner)
    ticket = await start(owner, folder_id, jpeg(), "wait.jpg")
    google().send(ticket["drive_upload_url"], jpeg())
    with google().active():
        google().down = True
        assert await abandoned_uploads(later(days=8)) == 0
        assert await _photos() == {"wait.jpg": "uploading"}
        google().down = False
        assert await abandoned_uploads(later(days=9)) == 0
        assert await _photos() == {"wait.jpg": "ready"}
        # a Drive that never comes back doesn't keep rows for ever
        await start(owner, folder_id, jpeg(), "never.jpg")
        google().down = True
        assert await abandoned_uploads(later(days=20)) == 0
        assert await abandoned_uploads(later(days=22)) == 1


async def test_a_photo_sent_again_meanwhile_is_not_shown_twice(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder(owner)
    ticket = await start(owner, folder_id, jpeg(), "twice.jpg")
    google().send(ticket["drive_upload_url"], jpeg())
    await upload(owner, folder_id, jpeg(), "twice.jpg")
    with google().active():
        assert await finish_arrived(later(hours=2)) == (0, set())
    listed = (await owner.get(f"/api/v1/media/folders/{folder_id}/photos")).json()
    assert listed["total"] == 1


async def _share_upload(owner: Api, files: list[tuple[str, str, bytes]]) -> tuple[str, list[dict]]:  # type: ignore[type-arg]
    await connect_drive(owner)
    until = (date.today() + timedelta(days=30)).isoformat()
    share = await owner.post("/api/v1/shares", json={"title": "Picks", "expires_on": until})
    share_id = str(share.json()["id"])
    with google().active():
        batch: httpx.Response = await owner.post(
            f"/api/v1/shares/{share_id}/uploads",
            json={
                "files": [{"filename": n, "content_type": kind, "size_bytes": len(d)} for n, kind, d in files]
            },
        )
    assert batch.status_code == 200, batch.text
    return share_id, batch.json()["tickets"]


async def test_share_photos_and_files_are_finished_too(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    clip = b"video" * 50
    files = [("a.jpg", "image/jpeg", jpeg()), ("clip.mp4", "video/mp4", clip)]
    share_id, tickets = await _share_upload(owner, files)
    for ticket, (_, _, data) in zip(tickets, files, strict=True):
        google().send(ticket["drive_upload_url"], data)
    with google().active():
        assert await finish_arrived(later(hours=2)) == (2, set())
    detail = (await owner.get(f"/api/v1/shares/{share_id}")).json()
    assert {p["filename"]: (p["kind"], p["status"]) for p in detail["photos"]} == {
        "a.jpg": ("photo", "ready"),
        "clip.mp4": ("file", "ready"),
    }
    assert next(p for p in detail["photos"] if p["kind"] == "photo")["thumb_url"]


async def test_a_share_photo_without_the_browsers_copies_gets_the_servers(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    share_id, [ticket] = await _share_upload(owner, [("b.jpg", "image/jpeg", jpeg())])
    file_id = "drvsharephoto1"  # as long as Google's real ids
    google().files[file_id] = google().files.pop(google().send(ticket["drive_upload_url"], jpeg()))
    url = f"/api/v1/shares/{share_id}/photos/{ticket['photo_id']}/complete"
    with google().active():
        google().down = True  # a hiccup is not a missing file: ask again, don't send it again
        busy = await owner.post(url, json={"drive_file_id": file_id})
        assert busy.status_code == 503 and busy.json()["error"]["code"] == "drive_unavailable"
        google().down = False
        assert (await owner.post(url, json={"drive_file_id": file_id})).status_code == 200
    detail = (await owner.get(f"/api/v1/shares/{share_id}")).json()
    assert detail["photos"][0]["status"] == "ready" and detail["photos"][0]["thumb_url"]
