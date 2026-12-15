"""The couple's originals straight from the studio's Google Drive: shared function folders,
copied picks and favourites (binned after a week), one-photo originals as Drive links, ZIP parts
of web copies, and the Selected export's auto-delete with reminders. Drive is mocked."""

import json
import re
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
import respx
from pydantic import SecretStr
from sqlalchemy import select, update

from app.core import crypto
from app.core.config import get_settings
from app.database.session import session_factory
from app.features.gallery import public
from app.features.gallery.drive_links import close_expired
from app.features.gallery.exports import selected_copies_upkeep
from app.features.gallery.models import Gallery, GalleryDriveLink
from app.features.media.models import DriveConnection, DriveFolder, DriveSync, Photo
from app.features.notifications.models import Notification
from tests.conftest import Api, ClientFactory
from tests.helpers import owner_with_studio
from tests.integration.test_gallery import _gallery_with_photos
from tests.integration.test_selection_export import FakeDrive

# Google's HTTP is mocked here with respx (or scoped by hand), not by the autouse fake.
OWN_GOOGLE_MOCK = True


class LinkDrive(FakeDrive):
    """Also records anyone-with-the-link sharing and its removal, and can hit the daily limit."""

    def __init__(self) -> None:
        super().__init__()
        self.shared: list[str] = []
        self.unshared: list[str] = []
        self.copy_limit_hit = False

    def mount(self, mock: respx.MockRouter) -> None:
        super().mount(mock)

        def share(req: httpx.Request) -> httpx.Response:
            self.shared.append(req.url.path.split("/")[-2])
            return httpx.Response(200, json={"id": "anyoneWithLink"})

        def unshare(req: httpx.Request) -> httpx.Response:
            self.unshared.append(req.url.path.split("/")[-3])
            return httpx.Response(204)

        def copy(req: httpx.Request) -> httpx.Response:
            if self.copy_limit_hit:
                return httpx.Response(403, json={"error": {"errors": [{"reason": "userRateLimitExceeded"}]}})
            body = json.loads(req.content)
            self.copies.append((req.url.path.split("/")[-2], body["parents"][0], body["name"]))
            return httpx.Response(200, json={"id": self._id("c")})

        # Registered after the parent's routes, so these answer first for the same URLs.
        mock.post(re.compile(r"https://www.googleapis.com/drive/v3/files/[^/]+/permissions")).mock(
            side_effect=share
        )
        mock.delete(re.compile(r"https://www.googleapis.com/drive/v3/files/[^/]+/permissions/.*")).mock(
            side_effect=unshare
        )
        mock.post(re.compile(r"https://www.googleapis.com/drive/v3/files/[^/]+/copy")).mock(side_effect=copy)


@pytest.fixture
def drive(monkeypatch: pytest.MonkeyPatch) -> Iterator[LinkDrive]:
    settings = get_settings()
    monkeypatch.setattr(settings, "google_client_id", "cid")
    monkeypatch.setattr(settings, "google_client_secret", SecretStr("secret"))
    fake = LinkDrive()
    with respx.mock(assert_all_called=False) as mock:
        fake.mount(mock)
        yield fake


async def _setup(owner: Api, make_client: ClientFactory) -> tuple[dict, list[str], Api]:  # type: ignore[type-arg]
    """A published gallery whose photos are in a connected Drive, and the couple signed in."""
    gallery, photos = await _gallery_with_photos(owner)
    ids = [p["id"] for p in photos]
    studio_id = uuid.UUID((await owner.get("/api/v1/studios/current")).json()["id"])
    async with session_factory()() as db:
        conn = DriveConnection(studio_id=studio_id, refresh_token_encrypted=crypto.encrypt("refresh-1"))
        db.add(conn)
        await db.flush()
        for i, pid in enumerate(ids):
            await db.execute(
                update(Photo)
                .where(Photo.id == uuid.UUID(pid))
                .values(drive_file_id=f"orig{i}", drive_status=DriveSync.DONE, drive_connection_id=conn.id)
            )
        folder_id = await db.scalar(select(Photo.folder_id).where(Photo.id == uuid.UUID(ids[0])))
        db.add(
            DriveFolder(
                studio_id=studio_id, connection_id=conn.id, key=f"folder:{folder_id}", drive_folder_id="fn1"
            )
        )
        await db.commit()
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    couple = await make_client()
    await couple.post(f"/api/v1/g/{gallery['code']}/access", json={"pin": "246813", "selector_token": token})
    return gallery, ids, couple


async def test_couple_gets_originals_from_the_studios_drive(
    make_client: ClientFactory, drive: LinkDrive
) -> None:
    owner = await owner_with_studio(make_client)
    gallery, ids, couple = await _setup(owner, make_client)
    code = gallery["code"]

    # Whole wedding: the function folder itself is shared, nothing is copied.
    whole = (await couple.get(f"/api/v1/g/{code}/drive-links?scope=all")).json()
    assert whole["status"] == "ready" and whole["photo_count"] == 3 and whole["expires_at"] is None
    assert whole["links"][0]["url"] == "https://drive.google.com/drive/folders/fn1"
    assert drive.shared == ["fn1"] and drive.copies == []
    # Asking again reuses the link.
    assert (await couple.get(f"/api/v1/g/{code}/drive-links?scope=all")).json()["links"] == whole["links"]
    assert drive.shared == ["fn1"]

    # Album picks: nothing marked yet, then two marked → copied into one dated folder and shared.
    empty = await couple.get(f"/api/v1/g/{code}/drive-links?scope=picks")
    assert empty.status_code == 422 and empty.json()["error"]["code"] == "nothing_to_download"
    await couple.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": "important"})
    await couple.put(f"/api/v1/g/{code}/picks/{ids[1]}", json={"mark": "selected"})
    picks = (await couple.get(f"/api/v1/g/{code}/drive-links?scope=picks")).json()
    assert picks["status"] == "ready" and picks["photo_count"] == 2 and picks["expires_at"]
    assert sorted(src for src, _, _ in drive.copies) == ["orig0", "orig1"]
    folder = drive.copies[0][1]
    assert drive.folders[folder][0].startswith("Album picks - ") and folder in drive.shared

    # Favourites work the same way.
    await couple.put(f"/api/v1/g/{code}/favourites/{ids[2]}", json={"on": True})
    favs = (await couple.get(f"/api/v1/g/{code}/drive-links?scope=favourites")).json()
    assert favs["status"] == "ready" and favs["photo_count"] == 1

    # One original: the Drive file is shared and its download link returned (no bytes through us).
    one = (await couple.get(f"/api/v1/g/{code}/photos/{ids[2]}/download?size=original")).json()
    assert one["url"] == "https://drive.google.com/uc?export=download&id=orig2" and "orig2" in drive.shared

    # The studio is told, as a high-priority alert.
    items = (await owner.get("/api/v1/notifications")).json()["items"]
    shared = [n for n in items if n["kind"] == "drive_links_shared"]
    assert shared and shared[0]["priority"] == "high"

    # A week later the copies go to the Drive bin; when the gallery closes the sharing stops.
    assert await close_expired(datetime.now(UTC) + timedelta(days=8)) == 2
    assert folder in drive.trashed
    async with session_factory()() as db:
        await db.execute(
            update(Gallery)
            .where(Gallery.code == code)
            .values(expires_at=datetime.now(UTC) - timedelta(days=1))
        )
        await db.commit()
    await close_expired()
    assert {"fn1", "orig2"} <= set(drive.unshared)
    async with session_factory()() as db:
        gallery_id = await db.scalar(select(Gallery.id).where(Gallery.code == code))
        still_open = await db.scalars(
            select(GalleryDriveLink).where(
                GalleryDriveLink.gallery_id == gallery_id, GalleryDriveLink.status != "closed"
            )
        )
        assert list(still_open) == []


async def test_drive_links_rules(make_client: ClientFactory, drive: LinkDrive) -> None:
    owner = await owner_with_studio(make_client)
    gallery, ids, couple = await _setup(owner, make_client)
    code, order = gallery["code"], gallery["order_id"]

    # Viewers (PIN only) never get originals.
    viewer = await make_client()
    await viewer.post(f"/api/v1/g/{code}/access", json={"pin": "246813"})
    denied = await viewer.get(f"/api/v1/g/{code}/drive-links?scope=all")
    assert denied.status_code in (401, 403)

    # A daily-limit error from Google fails the link and warns the studio.
    await couple.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": "selected"})
    drive.copy_limit_hit = True
    failed = (await couple.get(f"/api/v1/g/{code}/drive-links?scope=picks")).json()
    assert failed["status"] == "failed" and "limit" in failed["error"]
    items = (await owner.get("/api/v1/notifications")).json()["items"]
    assert any(n["kind"] == "drive_copy_limit" and n["priority"] == "high" for n in items)

    # Originals switched off for the family: web size only.
    await owner.patch(f"/api/v1/galleries/orders/{order}", json={"client_download_size": "web"})
    off = await couple.get(f"/api/v1/g/{code}/drive-links?scope=all")
    assert off.status_code == 403 and off.json()["error"]["code"] == "originals_off"


async def test_zip_scopes_come_in_parts(make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    owner = await owner_with_studio(make_client)
    gallery, photos = await _gallery_with_photos(owner)
    code = gallery["code"]
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    couple = await make_client()
    await couple.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    monkeypatch.setattr(public, "ZIP_LIMIT", 2)
    first = (await couple.get(f"/api/v1/g/{code}/zip?scope=all")).json()
    assert first["parts"] == 2 and first["photo_count"] == 2 and first["part"] == 0
    second = (await couple.get(f"/api/v1/g/{code}/zip?scope=all&part=1")).json()
    assert second["photo_count"] == 1
    assert (await couple.get(f"/api/v1/g/{code}/zip?scope=all&part=2")).status_code == 404
    await couple.put(f"/api/v1/g/{code}/favourites/{photos[0]['id']}", json={"on": True})
    favs = (await couple.get(f"/api/v1/g/{code}/zip?scope=favourites")).json()
    assert favs["parts"] == 1 and favs["photo_count"] == 1


async def test_selected_copies_are_binned_after_reminders(
    make_client: ClientFactory, drive: LinkDrive
) -> None:
    owner = await owner_with_studio(make_client)
    gallery, ids, couple = await _setup(owner, make_client)
    code, order = gallery["code"], gallery["order_id"]
    await couple.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": "selected"})
    await owner.post(f"/api/v1/galleries/orders/{order}/export")
    out = (await owner.get(f"/api/v1/galleries/orders/{order}")).json()
    delete_on = datetime.fromisoformat(out["drive_export_delete_on"])
    keep = get_settings().selected_copies_keep_days
    assert timedelta(days=keep - 1) < delete_on - datetime.now(UTC) <= timedelta(days=keep)

    # A week before, then a day before, the studio is reminded once each.
    week = await selected_copies_upkeep(delete_on - timedelta(days=6))
    again = await selected_copies_upkeep(delete_on - timedelta(days=6))
    day = await selected_copies_upkeep(delete_on - timedelta(hours=12))
    assert (week["reminded"], again["reminded"], day["reminded"]) == (1, 0, 1)
    async with session_factory()() as db:
        assert (
            len(list(await db.scalars(select(Notification).where(Notification.kind == "selected_cleanup"))))
            == 2
        )
    root = out["drive_export_urls"][0].rsplit("/", 1)[-1]
    assert (await selected_copies_upkeep(delete_on + timedelta(hours=1)))["binned"] == 1
    assert root in drive.trashed
    out = (await owner.get(f"/api/v1/galleries/orders/{order}")).json()
    assert out["drive_export_urls"] == [] and out["drive_export_delete_on"] is None


async def test_studio_can_delete_the_selected_copies_now(
    make_client: ClientFactory, drive: LinkDrive
) -> None:
    owner = await owner_with_studio(make_client)
    gallery, ids, couple = await _setup(owner, make_client)
    code, order = gallery["code"], gallery["order_id"]
    await couple.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": "selected"})
    await owner.post(f"/api/v1/galleries/orders/{order}/export")
    urls = (await owner.get(f"/api/v1/galleries/orders/{order}")).json()["drive_export_urls"]
    root = urls[0].rsplit("/", 1)[-1]
    assert (await owner.post(f"/api/v1/galleries/orders/{order}/export/cleanup")).json() == {"queued": True}
    assert root in drive.trashed
    assert (await owner.get(f"/api/v1/galleries/orders/{order}")).json()["drive_export_urls"] == []
    assert (await owner.post(f"/api/v1/galleries/orders/{order}/export/cleanup")).json() == {"queued": False}
