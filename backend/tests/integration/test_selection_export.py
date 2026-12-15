"""The album selection in Drive: Important, Selected and With comments folders (by function), a
Comments.txt, and re-exports that follow changed picks. Drive is mocked."""

import json
import re
import uuid
from urllib.parse import parse_qs, urlparse

import httpx
import respx
from pydantic import SecretStr
from sqlalchemy import update

from app.core import crypto
from app.core.config import get_settings
from app.database.session import session_factory
from app.features.media.models import DriveConnection, DriveSync, Photo
from tests.conftest import ClientFactory
from tests.helpers import owner_with_studio
from tests.integration.test_gallery import _gallery_with_photos

# Google's HTTP is mocked here with respx (or scoped by hand), not by the autouse fake.
OWN_GOOGLE_MOCK = True


class FakeDrive:
    """Records folders, copies, uploads and binned files."""

    def __init__(self) -> None:
        self.folders: dict[str, tuple[str, str | None]] = {}  # id -> (name, parent)
        self.copies: list[tuple[str, str, str]] = []  # source, parent, name
        self.uploads: list[tuple[str, str, bytes]] = []  # name, parent, data
        self.trashed: list[str] = []
        self.n = 0
        self.pending_upload: tuple[str, str] | None = None

    def _id(self, prefix: str) -> str:
        self.n += 1
        return f"{prefix}{self.n}"

    def mount(self, mock: respx.MockRouter) -> None:
        mock.post("https://oauth2.googleapis.com/token").mock(
            return_value=httpx.Response(200, json={"access_token": "a"})
        )

        def create(req: httpx.Request) -> httpx.Response:
            body = json.loads(req.content)
            fid = self._id("f")
            self.folders[fid] = (body["name"], (body.get("parents") or [None])[0])
            return httpx.Response(200, json={"id": fid})

        def copy(req: httpx.Request) -> httpx.Response:
            body = json.loads(req.content)
            source = req.url.path.split("/")[-2]
            self.copies.append((source, body["parents"][0], body["name"]))
            return httpx.Response(200, json={"id": self._id("c")})

        def start_upload(req: httpx.Request) -> httpx.Response:
            body = json.loads(req.content)
            self.pending_upload = (body["name"], body["parents"][0])
            return httpx.Response(200, headers={"Location": "https://upload.example/s"})

        def finish_upload(req: httpx.Request) -> httpx.Response:
            assert self.pending_upload
            self.uploads.append((*self.pending_upload, req.content))
            return httpx.Response(200, json={"id": self._id("u")})

        def trash(req: httpx.Request) -> httpx.Response:
            self.trashed.append(req.url.path.split("/")[-1])
            return httpx.Response(200, json={"id": "x"})

        mock.post("https://www.googleapis.com/drive/v3/files").mock(side_effect=create)
        mock.post(re.compile(r"https://www.googleapis.com/drive/v3/files/[^/]+/copy")).mock(side_effect=copy)
        mock.get(re.compile(r"https://www.googleapis.com/drive/v3/files/.*")).mock(
            return_value=httpx.Response(200, json={"id": "x", "trashed": False})
        )
        mock.patch(re.compile(r"https://www.googleapis.com/drive/v3/files/.*")).mock(side_effect=trash)
        mock.post(re.compile(r"https://www.googleapis.com/upload/drive/v3/files.*")).mock(
            side_effect=start_upload
        )
        mock.put("https://upload.example/s").mock(side_effect=finish_upload)

    def path(self, folder_id: str) -> str:
        parts = []
        current: str | None = folder_id
        while current and current in self.folders:
            name, current = self.folders[current]
            parts.append(name)
        return "/".join(reversed(parts))


async def test_selection_goes_to_drive_sorted_with_comments(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    gallery, photos = await _gallery_with_photos(owner)
    order, code = gallery["order_id"], gallery["code"]
    studio_id = (await owner.get("/api/v1/studios/current")).json()["id"]
    ids = [p["id"] for p in photos]
    async with session_factory()() as db:
        db.add(DriveConnection(studio_id=studio_id, refresh_token_encrypted=crypto.encrypt("refresh-1")))
        for i, pid in enumerate(ids):
            await db.execute(
                update(Photo)
                .where(Photo.id == uuid.UUID(pid))
                .values(drive_file_id=f"orig{i}", drive_status=DriveSync.DONE)
            )
        await db.commit()

    couple = gallery["selectors"][0]
    token = parse_qs(urlparse(couple["link"]).query)["s"][0]
    picker = await make_client()
    await picker.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    await picker.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": "important", "comment": "Album cover"})
    await picker.put(f"/api/v1/g/{code}/picks/{ids[1]}", json={"mark": "selected"})
    await picker.put(f"/api/v1/g/{code}/picks/{ids[2]}", json={"mark": "removed", "comment": "Eyes closed"})

    settings = get_settings()
    settings.google_client_id, settings.google_client_secret = "cid", SecretStr("secret")
    drive = FakeDrive()
    try:
        with respx.mock(assert_all_called=False) as mock:
            drive.mount(mock)
            first = (await owner.post(f"/api/v1/galleries/orders/{order}/export")).json()
            assert first == {"queued": 3, "skipped_not_in_drive": 0}
            places = sorted((src, drive.path(parent), name) for src, parent, name in drive.copies)
            function = places[0][1].split("/")[-1]
            assert [(src, "/".join(path.split("/")[-3:])) for src, path, _ in places] == [
                ("orig0", f"Selected/Important/{function}"),
                ("orig0", f"Selected/With comments/{function}"),
                ("orig1", f"Selected/Selected/{function}"),
                ("orig2", f"Selected/With comments/{function}"),
            ]
            name, parent, data = drive.uploads[-1]
            assert name == "Comments.txt" and drive.path(parent).endswith("Selected/With comments")
            text = data.decode()
            assert "Album cover" in text and "Eyes closed" in text and "(Important)" in text

            # The couple changes their mind: the photo is no longer important.
            copies_before = len(drive.copies)
            await picker.put(f"/api/v1/g/{code}/picks/{ids[0]}", json={"mark": None, "comment": None})
            await owner.post(f"/api/v1/galleries/orders/{order}/export")
            assert len(drive.copies) == copies_before  # nothing new to copy
            assert len(drive.trashed) == 3  # its Important and With comments copies, and the old Comments.txt
            assert "Album cover" not in drive.uploads[-1][2].decode()
    finally:
        settings.google_client_id, settings.google_client_secret = "", None
    out = (await owner.get(f"/api/v1/galleries/orders/{order}")).json()
    assert len(out["drive_export_urls"]) == 1 and out["drive_export_urls"][0].startswith(
        "https://drive.google.com/drive/folders/"
    )
