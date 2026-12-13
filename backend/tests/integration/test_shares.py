"""Shares: photos ticked on the studio's disk. The browser sends each original straight to the
studio's Google Drive (`Shares/<title>`) and uploads two WebP web copies it made itself, so an
original never reaches our storage. Kept apart from the booking's album and selection. Drive is
mocked; the browser's PUTs to Google are simulated by registering the file with the fake."""

import io
import re
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlsplit

import httpx
import pytest
import respx
from PIL import Image
from pydantic import SecretStr
from sqlalchemy import select

from app.core import crypto
from app.core.config import get_settings
from app.database.session import session_factory
from app.features.media.models import DriveConnection, Photo
from app.features.shares.models import Share
from app.features.shares.service import expire_shares
from app.integrations.storage import get_storage
from tests.conftest import Api, ClientFactory
from tests.helpers import add_member, booking_payload, create_client_record, owner_with_studio
from tests.integration.test_media import jpeg
from tests.integration.test_selection_export import FakeDrive


class ShareDrive(FakeDrive):
    """Also answers `files.get` for originals the "browser" sent to an upload session."""

    def __init__(self) -> None:
        super().__init__()
        self.files: dict[str, tuple[int, str]] = {}  # drive file id -> (size, parent folder id)
        self.origins: list[str | None] = []
        self.full_starts = 0  # this many upload sessions answer "storage full" first

    def mount(self, mock: respx.MockRouter) -> None:
        def meta(req: httpx.Request) -> httpx.Response:
            file_id = req.url.path.split("/")[-1]
            if file_id not in self.files:
                return httpx.Response(404, json={"error": {"errors": [{"reason": "notFound"}]}})
            size, parent = self.files[file_id]
            return httpx.Response(
                200, json={"id": file_id, "size": str(size), "parents": [parent], "trashed": False}
            )

        def start(req: httpx.Request) -> httpx.Response:
            if self.full_starts:
                self.full_starts -= 1
                return httpx.Response(403, json={"error": {"errors": [{"reason": "storageQuotaExceeded"}]}})
            self.origins.append(req.headers.get("origin"))
            return httpx.Response(200, headers={"Location": "https://upload.example/session"})

        mock.get(re.compile(r"https://www.googleapis.com/drive/v3/files/drv\w+")).mock(side_effect=meta)
        super().mount(mock)
        # Same pattern as the parent's upload route: respx replaces it, so this one answers.
        mock.post(re.compile(r"https://www.googleapis.com/upload/drive/v3/files.*")).mock(side_effect=start)

    def folder(self, title: str) -> str:
        """The newest folder with this name (a share that moved Drives has one per account)."""
        return [fid for fid, (name, _) in self.folders.items() if name == title][-1]

    def receive(self, title: str, size: int) -> str:
        """What Google does when the browser PUTs the original to the session URL."""
        file_id = f"drvfile{len(self.files):04d}"
        self.files[file_id] = (size, self.folder(title))
        return file_id


@pytest.fixture
def drive(monkeypatch: pytest.MonkeyPatch) -> Iterator[ShareDrive]:
    settings = get_settings()
    monkeypatch.setattr(settings, "google_client_id", "cid")
    monkeypatch.setattr(settings, "google_client_secret", SecretStr("secret"))
    fake = ShareDrive()
    with respx.mock(assert_all_called=False) as mock:
        fake.mount(mock)
        yield fake


def webp(edge: int) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (edge, edge * 2 // 3), "teal").save(out, "WEBP")
    return out.getvalue()


def _later(days: int = 10) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


async def _connect_drive(owner: Api) -> None:
    studio_id = (await owner.get("/api/v1/studios/current")).json()["id"]
    async with session_factory()() as db:
        db.add(DriveConnection(studio_id=studio_id, refresh_token_encrypted=crypto.encrypt("refresh-1")))
        await db.commit()


async def _share(owner: Api, **body: object) -> dict:  # type: ignore[type-arg]
    response = await owner.post(
        "/api/v1/shares", json={"title": "Sangeet picks", "expires_on": _later(), **body}
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def _code(share: dict) -> str:  # type: ignore[type-arg]
    return str(share["link"]).rsplit("/", 1)[1]


def _local(url: str) -> str:
    return url.replace("http://testserver", "")


async def start_share_upload(
    owner: Api,
    share: dict,
    data: bytes,
    name: str = "IMG_0001.jpg",  # type: ignore[type-arg]
) -> dict:  # type: ignore[type-arg]
    response = await owner.post(
        f"/api/v1/shares/{share['id']}/uploads",
        json={"files": [{"filename": name, "size_bytes": len(data), "content_type": "image/jpeg"}]},
    )
    assert response.status_code == 200, response.text
    return dict(response.json())


async def share_upload(
    owner: Api,
    share: dict,  # type: ignore[type-arg]
    drive: ShareDrive,
    data: bytes,
    name: str = "IMG_0001.jpg",
) -> dict:  # type: ignore[type-arg]
    """The browser's flow: slots, original to Google, web copies to their signed URLs, confirm."""
    (ticket,) = (await start_share_upload(owner, share, data, name))["tickets"]
    assert ticket["drive_upload_url"] == "https://upload.example/session"
    file_id = drive.receive(share["title"], len(data))
    for kind, edge in (("thumb", 400), ("display", 2048)):
        put = await owner.put(
            _local(ticket[kind]["url"]), content=webp(edge), headers=ticket[kind]["headers"]
        )
        assert put.status_code in (200, 204), put.text
    done = await owner.post(
        f"/api/v1/shares/{share['id']}/photos/{ticket['photo_id']}/complete",
        json={"drive_file_id": file_id, "width": 2048, "height": 1365},
    )
    assert done.status_code == 200, done.text
    return dict(done.json())


async def test_originals_go_to_drive_and_web_copies_to_the_link(
    make_client: ClientFactory, drive: ShareDrive
) -> None:
    owner = await owner_with_studio(make_client)
    no_drive = await owner.post("/api/v1/shares", json={"title": "Teaser", "expires_on": _later()})
    assert no_drive.status_code == 409 and no_drive.json()["error"]["code"] == "drive_not_connected"

    await _connect_drive(owner)
    share = await _share(owner, message="Your favourites from Saturday")
    assert share["order_id"] is None and share["photo_count"] == 0 and not share["has_pin"]
    assert "/share/" in share["link"] and share["drive_folder_url"] is None

    data = jpeg()
    photo = await share_upload(owner, share, drive, data)
    assert photo["status"] == "ready" and photo["thumb_url"]
    # The session was opened for the browser's origin, in <root>/Shares/<title>.
    frontend = urlsplit(get_settings().frontend_url)
    assert drive.origins == [f"{frontend.scheme}://{frontend.netloc}"]
    assert drive.path(drive.folder("Sangeet picks")).endswith("Shares/Sangeet picks")
    async with session_factory()() as db:
        row = await db.get_one(Photo, photo["id"])
        assert (row.order_id, row.drive_status, row.faces_status, row.staging_key) == (
            None,
            "done",
            "off",
            None,
        )
        assert row.drive_file_id == "drvfile0000" and row.width == 2048
        assert row.thumb_key and f"/web/s{share['id'].replace('-', '')}/" in row.thumb_key
        # Nothing but the two web copies is in our storage.
        assert await get_storage().delete_prefix(f"studios/{row.studio_id}/staging/") == 0

    detail = (await owner.get(f"/api/v1/shares/{share['id']}")).json()
    assert (detail["photo_count"], detail["ready_count"]) == (1, 1) and detail["cover_url"]
    assert detail["drive_folder_url"].endswith(drive.folder("Sangeet picks"))

    # The same file again is skipped; the old upload route refuses share folders.
    again = await start_share_upload(owner, share, data)
    assert again["tickets"] == [] and again["already_there"] == ["IMG_0001.jpg"]
    old = await owner.post(
        f"/api/v1/media/folders/{share['folder_id']}/uploads",
        json={"files": [{"filename": "a.jpg", "size_bytes": 10, "content_type": "image/jpeg"}]},
    )
    assert old.status_code == 409 and old.json()["error"]["code"] == "share_folder"

    guest = await make_client()
    public = (await guest.get(f"/api/v1/public/shares/{_code(share)}")).json()
    assert public["studio_name"] and public["needs_pin"] is False
    assert public["message"] == "Your favourites from Saturday"
    (only,) = public["photos"]
    assert only["download_url"].endswith(".webp") and only["thumb_url"]

    missing = await guest.get("/api/v1/public/shares/not-a-code")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "share_not_found"


async def test_a_photo_shows_only_once_drive_and_web_copies_check_out(
    make_client: ClientFactory, drive: ShareDrive
) -> None:
    owner = await owner_with_studio(make_client)
    await _connect_drive(owner)
    share = await _share(owner)
    data = jpeg()
    (ticket,) = (await start_share_upload(owner, share, data))["tickets"]
    url = f"/api/v1/shares/{share['id']}/photos/{ticket['photo_id']}/complete"
    body = {"drive_file_id": "drvfile0000", "width": 2048, "height": 1365}

    # No web copies yet.
    early = await owner.post(url, json=body)
    assert early.status_code == 422 and early.json()["error"]["code"] == "upload_incomplete"
    for kind, edge in (("thumb", 400), ("display", 2048)):
        await owner.put(_local(ticket[kind]["url"]), content=webp(edge), headers=ticket[kind]["headers"])
    # Google never got the original.
    assert (await owner.post(url, json=body)).json()["error"]["code"] == "upload_incomplete"
    # Google got a different size (a cut-off upload).
    drive.files["drvfile0000"] = (len(data) - 1, drive.folder("Sangeet picks"))
    assert (await owner.post(url, json=body)).json()["error"]["code"] == "upload_incomplete"
    # A file somewhere else in the studio's Drive doesn't count.
    drive.files["drvfile0000"] = (len(data), "elsewhere")
    assert (await owner.post(url, json=body)).json()["error"]["code"] == "upload_incomplete"

    drive.files["drvfile0000"] = (len(data), drive.folder("Sangeet picks"))
    assert (await owner.post(url, json=body)).json()["status"] == "ready"
    detail = (await owner.get(f"/api/v1/shares/{share['id']}")).json()
    assert detail["ready_count"] == 1


async def test_booking_share_stays_out_of_the_album(make_client: ClientFactory, drive: ShareDrive) -> None:
    owner = await owner_with_studio(make_client)
    await _connect_drive(owner)
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    share = await _share(owner, order_id=booking["id"], pin="2468")
    assert share["order_title"] == booking["title"] and share["has_pin"]
    await share_upload(owner, share, drive, jpeg())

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


async def test_expiry_deletes_web_copies_and_leaves_drive_alone(
    make_client: ClientFactory, drive: ShareDrive
) -> None:
    owner = await owner_with_studio(make_client)
    await _connect_drive(owner)
    share = await _share(owner)
    await share_upload(owner, share, drive, jpeg())
    past = await owner.post("/api/v1/shares", json={"title": "Old", "expires_on": "2020-01-01"})
    assert past.status_code == 422 and past.json()["error"]["code"] == "past_date"

    async with session_factory()() as db:
        row = await db.get_one(Share, share["id"])
        row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        await db.commit()
    guest = await make_client()
    ended = await guest.get(f"/api/v1/public/shares/{_code(share)}")
    assert ended.status_code == 403 and ended.json()["error"]["code"] == "share_expired"
    more = await owner.post(
        f"/api/v1/shares/{share['id']}/uploads",
        json={"files": [{"filename": "b.jpg", "size_bytes": 10, "content_type": "image/jpeg"}]},
    )
    assert more.json()["error"]["code"] == "share_ended"

    assert await expire_shares() >= 1
    async with session_factory()() as db:
        assert (await db.scalars(select(Photo).where(Photo.share_id == row.id))).all() == []
    assert drive.trashed == []  # the originals stay in the studio's Drive
    listed = (await owner.get("/api/v1/shares")).json()
    assert listed[0]["expired"] and listed[0]["photo_count"] == 0
    reopen = await owner.patch(f"/api/v1/shares/{share['id']}", json={"expires_on": _later()})
    assert reopen.json()["error"]["code"] == "share_ended"

    other = await _share(owner)
    assert (await start_share_upload(owner, other, jpeg()))["tickets"]
    assert (await owner.delete(f"/api/v1/shares/{other['id']}")).status_code == 204
    assert (await owner.get(f"/api/v1/shares/{other['id']}")).status_code == 404


async def test_share_permissions(make_client: ClientFactory, drive: ShareDrive) -> None:
    owner = await owner_with_studio(make_client)
    await _connect_drive(owner)
    share = await _share(owner)
    other = await owner_with_studio(make_client, "other@example.com", "Other Studio")
    assert (await other.get(f"/api/v1/shares/{share['id']}")).status_code == 404
    assert (await other.get("/api/v1/shares")).json() == []
    stolen = await other.post(
        f"/api/v1/shares/{share['id']}/uploads",
        json={"files": [{"filename": "a.jpg", "size_bytes": 10, "content_type": "image/jpeg"}]},
    )
    assert stolen.status_code == 404

    photographer, _ = await add_member(owner, make_client, "p@example.com", "photographer", "Pia")
    # Standalone shares are for owners and managers; booking shares follow the booking's access.
    assert (await photographer.get("/api/v1/shares")).status_code == 403
    denied = await photographer.post("/api/v1/shares", json={"title": "Mine", "expires_on": _later()})
    assert denied.status_code == 403
    assert (await photographer.get(f"/api/v1/shares/{share['id']}")).status_code == 403


async def _second_drive(owner: Api, *, spillover: bool = True) -> tuple[str, str]:
    """The default Drive plus a second one behind it in the studio's order."""
    studio_id = (await owner.get("/api/v1/studios/current")).json()["id"]
    async with session_factory()() as db:
        first = DriveConnection(
            studio_id=studio_id,
            google_email="a@x.com",
            is_default=True,
            refresh_token_encrypted=crypto.encrypt("r1"),
        )
        second = DriveConnection(
            studio_id=studio_id,
            google_email="b@x.com",
            position=1,
            refresh_token_encrypted=crypto.encrypt("r2"),
        )
        db.add_all([first, second])
        await db.commit()
        ids = (str(first.id), str(second.id))
    if not spillover:
        assert (await owner.put("/api/v1/media/drive/settings", json={"spillover": False})).status_code == 204
    return ids


async def test_a_full_drive_hands_the_share_to_the_next_one(
    make_client: ClientFactory, drive: ShareDrive
) -> None:
    owner = await owner_with_studio(make_client)
    first_id, second_id = await _second_drive(owner)
    share = await _share(owner)

    drive.full_starts = 1  # Google says the active Drive is full
    photo = await share_upload(owner, share, drive, jpeg())
    async with session_factory()() as db:
        row = await db.get_one(Photo, photo["id"])
        assert str(row.drive_connection_id) == second_id
        assert (await db.get_one(DriveConnection, first_id)).full_since is not None
    detail = (await owner.get(f"/api/v1/shares/{share['id']}")).json()
    assert detail["drive_folder_url"].endswith(drive.folder("Sangeet picks"))
    alerts = (await owner.get("/api/v1/notifications")).json()
    assert any("continues on b@x.com" in n["title"] for n in alerts["items"])

    # The share remembers its new Drive; the full one isn't asked again.
    later = await start_share_upload(owner, share, jpeg(), name="IMG_0002.jpg")
    async with session_factory()() as db:
        row = await db.get_one(Photo, later["tickets"][0]["photo_id"])
        assert str(row.drive_connection_id) == second_id


async def test_a_new_share_skips_a_drive_known_to_be_full(
    make_client: ClientFactory, drive: ShareDrive
) -> None:
    owner = await owner_with_studio(make_client)
    first_id, second_id = await _second_drive(owner)
    async with session_factory()() as db:
        (await db.get_one(DriveConnection, first_id)).full_since = datetime.now(UTC)
        await db.commit()
    share = await _share(owner)
    started = await start_share_upload(owner, share, jpeg())
    async with session_factory()() as db:
        row = await db.get_one(Photo, started["tickets"][0]["photo_id"])
        assert str(row.drive_connection_id) == second_id


async def test_without_spillover_a_full_drive_stops_the_share(
    make_client: ClientFactory, drive: ShareDrive
) -> None:
    owner = await owner_with_studio(make_client)
    await _second_drive(owner, spillover=False)
    share = await _share(owner)
    drive.full_starts = 1
    data = jpeg()
    response = await owner.post(
        f"/api/v1/shares/{share['id']}/uploads",
        json={"files": [{"filename": "a.jpg", "size_bytes": len(data), "content_type": "image/jpeg"}]},
    )
    assert response.status_code == 409 and response.json()["error"]["code"] == "drive_full"
    async with session_factory()() as db:
        left = await db.scalars(select(Photo).where(Photo.share_id == share["id"]))
        assert left.all() == []  # no half-made photo


async def test_any_file_rides_along_in_drive_only(make_client: ClientFactory, drive: ShareDrive) -> None:
    """A RAW, edit or video is kept only in the studio's Drive and offered as a Drive download link,
    which closes again when the share ends."""
    owner = await owner_with_studio(make_client)
    await _connect_drive(owner)
    share = await _share(owner, title="Raw files for the album designer")
    with respx.mock(assert_all_called=False) as extra:
        shared = extra.post(re.compile(r"https://www.googleapis.com/drive/v3/files/drv\w+/permissions")).mock(
            return_value=httpx.Response(200, json={"id": "anyoneWithLink"})
        )
        closed = extra.delete(
            re.compile(r"https://www.googleapis.com/drive/v3/files/drv\w+/permissions/anyoneWithLink")
        ).mock(return_value=httpx.Response(204))
        drive.mount(extra)
        size = 60 * 1024 * 1024
        start = await owner.post(
            f"/api/v1/shares/{share['id']}/uploads",
            json={
                "files": [
                    {"filename": "DSC_0001.NEF", "size_bytes": size, "content_type": "image/x-nikon-nef"},
                    {"filename": "huge.mov", "size_bytes": 6 * 1024**3, "content_type": "video/quicktime"},
                ]
            },
        )
        assert start.status_code == 200, start.text
        body = start.json()
        (ticket,) = body["tickets"]
        assert ticket["thumb"] is None and ticket["display"] is None
        assert body["rejected"] == ["huge.mov: larger than 5 GB"]

        wrong = await owner.post(
            f"/api/v1/shares/{share['id']}/photos/{ticket['photo_id']}/complete",
            json={"drive_file_id": "drvmissing0000"},
        )
        assert wrong.status_code == 422 and wrong.json()["error"]["code"] == "upload_incomplete"
        file_id = drive.receive(share["title"], size)
        done = await owner.post(
            f"/api/v1/shares/{share['id']}/photos/{ticket['photo_id']}/complete",
            json={"drive_file_id": file_id},
        )
        assert done.status_code == 200, done.text
        assert done.json()["kind"] == "file" and done.json()["thumb_url"] is None
        assert shared.call_count == 1

        await share_upload(owner, share, drive, jpeg())
        detail = (await owner.get(f"/api/v1/shares/{share['id']}")).json()
        assert sorted(p["kind"] for p in detail["photos"]) == ["file", "photo"]

        public = (await (await make_client()).get(f"/api/v1/public/shares/{_code(share)}")).json()
        assert len(public["photos"]) == 1
        (only,) = public["files"]
        assert only["filename"] == "DSC_0001.NEF" and only["download_url"].endswith(file_id)

        assert (await owner.delete(f"/api/v1/shares/{share['id']}")).status_code == 204
        assert closed.call_count == 1
