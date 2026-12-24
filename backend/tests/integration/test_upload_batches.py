"""Upload tickets for several files at once: one choice of Drive, one folder lookup, and the same
Drive switching as a single file."""

from collections import Counter

import httpx
import pytest
from sqlalchemy import select

from app.core import crypto
from app.database.session import session_factory
from app.features.media.models import DriveConnection, Photo
from app.integrations import google_drive
from tests.conftest import ClientFactory
from tests.fake_google import google
from tests.helpers import owner_with_studio
from tests.integration.test_media import (
    _folder_of_new_booking,
    complete,
    connect_drive,
    jpeg,
    start_batch,
)

OWN_GOOGLE_MOCK = True


def count_calls(monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    calls: Counter[str] = Counter()
    real = google().handle

    def handle(request: httpx.Request) -> httpx.Response:
        calls[f"{request.method} {request.url.path.rsplit('/', 1)[0]}"] += 1
        return real(request)

    monkeypatch.setattr(google(), "handle", handle)
    return calls


FILES = [(f"IMG_{n}.jpg", 1000 + n) for n in range(10)]


async def test_a_batch_makes_one_folder_lookup(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    await connect_drive(owner)
    calls = count_calls(monkeypatch)
    batch = (await start_batch(owner, folder_id, FILES)).json()
    assert [t["filename"] for t in batch["tickets"]] == [name for name, _ in FILES]  # in the order asked
    assert len({t["drive_upload_url"] for t in batch["tickets"]}) == 10
    # the root, the booking's folder and the function's folder, once each
    assert len(google().files) == 3
    assert calls["GET /drive/v3/files"] == 0

    calls.clear()
    more = [(f"MORE_{n}.jpg", 2000 + n) for n in range(10)]
    assert len((await start_batch(owner, folder_id, more)).json()["tickets"]) == 10
    assert calls == {"POST /upload/drive/v3": 10}  # nothing but the sessions themselves

    # each ticket's bytes belong to its own file
    data = jpeg()
    ticket = (await start_batch(owner, folder_id, [("X.jpg", len(data)), ("Y.jpg", 5)])).json()["tickets"][0]
    done = await complete(owner, ticket, google().send(ticket["drive_upload_url"], data), data)
    assert done.status_code == 200 and done.json()["original_filename"] == "X.jpg"


async def test_a_drive_filling_mid_batch_moves_the_rest(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    first_id = await connect_drive(owner)
    async with session_factory()() as db:
        studio_id = (await db.get_one(DriveConnection, first_id)).studio_id
        db.add(
            DriveConnection(
                studio_id=studio_id, refresh_token_encrypted=crypto.encrypt("refresh-2"), position=1
            )
        )
        await db.commit()
    real, opened = google().handle, 0

    def handle(request: httpx.Request) -> httpx.Response:
        nonlocal opened
        if request.url.path == "/upload/drive/v3/files":
            opened += 1
            if opened == 5:
                google().full_starts = 2  # the batch's refusal, and the first file asked again alone
        return real(request)

    monkeypatch.setattr(google(), "handle", handle)
    batch = (await start_batch(owner, folder_id, FILES)).json()
    assert len(batch["tickets"]) == 10 and batch["rejected"] == []
    drives = Counter(t["drive_connection_id"] for t in batch["tickets"])
    assert len(drives) == 2 and drives[first_id] >= 4
    async with session_factory()() as db:
        assert (await db.get_one(DriveConnection, first_id)).full_since is not None
        rows = list(await db.scalars(select(Photo.position).order_by(Photo.position)))
        assert rows == list(range(10))


async def test_a_batch_leaves_room_for_its_own_files(make_client: ClientFactory) -> None:
    """The files of one batch count against the Drive's free space together, not one by one."""
    from datetime import UTC, datetime

    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    first_id = await connect_drive(owner)
    mb = 1024 * 1024
    async with session_factory()() as db:
        conn = await db.get_one(DriveConnection, first_id)
        conn.quota_limit, conn.quota_used, conn.quota_checked_at = 300 * mb, 0, datetime.now(UTC)
        db.add(
            DriveConnection(
                studio_id=conn.studio_id, refresh_token_encrypted=crypto.encrypt("refresh-2"), position=1
            )
        )
        await db.commit()
    files = [(f"BIG_{n}.jpg", 30 * mb) for n in range(6)]  # 200 MB stay free: three of six fit
    batch = (await start_batch(owner, folder_id, files)).json()
    drives = [t["drive_connection_id"] == first_id for t in batch["tickets"]]
    assert drives == [True] * 3 + [False] * 3


async def test_deleted_drive_folders_are_made_again(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    await connect_drive(owner)
    await start_batch(owner, folder_id, FILES[:2])
    google().files.clear()  # the studio emptied its Drive, folders and all
    batch = (await start_batch(owner, folder_id, FILES[2:5])).json()
    assert len(batch["tickets"]) == 3 and batch["rejected"] == []
    assert len(google().files) == 3
    data = jpeg()
    ticket = (await start_batch(owner, folder_id, [("Z.jpg", len(data))])).json()["tickets"][0]
    done = await complete(owner, ticket, google().send(ticket["drive_upload_url"], data), data)
    assert done.status_code == 200, done.text


async def test_connections_to_google_are_shared_but_cookies_never_are() -> None:
    def reply(request: httpx.Request) -> httpx.Response:
        assert "cookie" not in request.headers
        return httpx.Response(200, headers={"Set-Cookie": "account=one; Domain=.googleapis.com; Path=/"})

    saved, google_drive.TEST_TRANSPORT = google_drive.TEST_TRANSPORT, httpx.MockTransport(reply)
    try:
        first = google_drive._http()
        await first.get("https://www.googleapis.com/drive/v3/about")
        await first.get("https://www.googleapis.com/drive/v3/about")
        assert google_drive._http() is first
        await google_drive.close_http()
        assert first.is_closed and google_drive._http() is not first
    finally:
        await google_drive.close_http()
        google_drive.TEST_TRANSPORT = saved
