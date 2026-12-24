import hashlib
import io
import uuid
from datetime import UTC, datetime

import httpx
import pytest
import respx
from PIL import Image
from sqlalchemy import select

from app.core import crypto
from app.database.session import session_factory
from app.features.media.drive import next_with_room
from app.features.media.models import DriveConnection, Photo
from tests.conftest import Api, ClientFactory
from tests.fake_google import google
from tests.helpers import add_member, booking_payload, create_client_record, owner_with_studio

# Google's HTTP is mocked here with respx (or scoped by hand), not by the autouse fake.
OWN_GOOGLE_MOCK = True


def jpeg(width: int = 1200, height: int = 800, color: str = "orange") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), color).save(out, "JPEG")
    return out.getvalue()


async def connect_drive(client: Api, token: str = "refresh-fake") -> str:  # noqa: S107 - a fake
    """Gives the client's studio a connected Drive (the fake Google's), once; returns its id."""
    studio_id = (await client.get("/api/v1/studios/current")).json()["id"]
    async with session_factory()() as db:
        conn = await db.scalar(select(DriveConnection).where(DriveConnection.studio_id == studio_id))
        if conn is None:
            conn = DriveConnection(
                studio_id=studio_id, refresh_token_encrypted=crypto.encrypt(token), google_email="d1@x.com"
            )
            db.add(conn)
            await db.commit()
        return str(conn.id)


async def start_batch(client: Api, folder_id: str, files: list[tuple[str, int]]) -> httpx.Response:
    with google().active():
        return await client.post(
            f"/api/v1/media/folders/{folder_id}/uploads",
            json={
                "files": [
                    {"filename": n, "size_bytes": size, "content_type": "image/jpeg"} for n, size in files
                ]
            },
        )


async def start(client: Api, folder_id: str, data: bytes, name: str = "IMG_0001.jpg") -> dict:  # type: ignore[type-arg]
    """Asks for an upload ticket: a Drive session URL (connecting the fake Drive first)."""
    await connect_drive(client)
    batch = await start_batch(client, folder_id, [(name, len(data))])
    assert batch.status_code == 200, batch.text
    return dict(batch.json()["tickets"][0])


async def complete(client: Api, ticket: dict, file_id: str, data: bytes) -> httpx.Response:  # type: ignore[type-arg]
    with google().active():
        return await client.post(
            f"/api/v1/media/photos/{ticket['photo_id']}/complete",
            json={"drive_file_id": file_id, "md5": hashlib.md5(data).hexdigest()},  # noqa: S324
        )


async def upload(client: Api, folder_id: str, data: bytes, name: str = "IMG_0001.jpg") -> dict:  # type: ignore[type-arg]
    """The browser's flow: ticket, send the original to Google, complete."""
    ticket = await start(client, folder_id, data, name)
    file_id = google().send(ticket["drive_upload_url"], data)
    done = await complete(client, ticket, file_id, data)
    assert done.status_code == 200, done.text
    return dict(done.json())


async def test_upload_goes_straight_to_drive_and_makes_web_copies(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    folders = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()
    assert [f["name"] for f in folders] == ["Haldi", "Wedding"]
    photo = await upload(owner, folders[0]["id"], jpeg())
    assert photo["status"] == "ready" and photo["width"] == 1200
    assert photo["drive_status"] == "done"
    # the original sits in the booking's function folder in Drive, opened for the browser's origin
    [original] = google().originals()
    assert original.data == jpeg() and google().files[original.parents[0]].name == "Haldi"
    assert google().origins == ["http://localhost:3000"]
    thumb = await owner.get(photo["thumb_url"].replace("http://testserver", ""))
    with Image.open(io.BytesIO(thumb.content)) as img:
        assert max(img.size) == 400
    async with session_factory()() as db:
        stored = await db.get_one(Photo, photo["id"])
        assert stored.drive_file_id
    listed = (await owner.get(f"/api/v1/media/folders/{folders[0]['id']}/photos")).json()
    assert listed["total"] == 1
    rejected = (
        await owner.post(
            f"/api/v1/media/folders/{folders[0]['id']}/uploads",
            json={"files": [{"filename": "notes.pdf", "size_bytes": 10, "content_type": "application/pdf"}]},
        )
    ).json()
    assert rejected["tickets"] == [] and "notes.pdf" in rejected["rejected"][0]


async def test_upload_needs_a_connected_drive(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    refused = await start_batch(owner, folder_id, [("a.jpg", 100)])
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "drive_not_connected"


async def test_fake_image_is_rejected(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    data = b"<html>not an image</html>"
    ticket = await start(owner, folder_id, data, "x.jpg")
    done = await complete(owner, ticket, google().send(ticket["drive_upload_url"], data), data)
    assert done.status_code == 200 and done.json()["status"] == "failed"


async def test_browser_made_web_copies_are_used_as_they_are(make_client: ClientFactory) -> None:
    """The browser sends the 2048 px and 400 px copies itself; the server only scores sharpness."""
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    data = jpeg(3000, 2000)
    ticket = await start(owner, folder_id, data)
    for key, edge in (("thumb", 400), ("display", 2048)):
        out = io.BytesIO()
        Image.new("RGB", (edge, edge * 2 // 3), "teal").save(out, "WEBP")
        signed = ticket[key]
        put = await owner.put(
            signed["url"].replace("http://testserver", ""), content=out.getvalue(), headers=signed["headers"]
        )
        assert put.status_code in (200, 204), put.text
    file_id = google().send(ticket["drive_upload_url"], data)
    google().download_fails = True  # no need to read the original back for copies
    with google().active():
        done = await owner.post(
            f"/api/v1/media/photos/{ticket['photo_id']}/complete",
            json={"drive_file_id": file_id, "width": 3000, "height": 2000, "has_copies": True},
        )
    assert done.status_code == 200 and done.json()["status"] == "ready", done.text
    async with session_factory()() as db:
        stored = await db.get_one(Photo, ticket["photo_id"])
        assert stored.width == 3000 and stored.sharpness is not None and stored.display_key


async def test_staff_upload_only_to_assigned_bookings(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    photographer, membership_id = await add_member(owner, make_client, "p@example.com", "photographer", "P")
    client_id = await create_client_record(owner)
    mine = booking_payload(client_id)
    mine["functions"][0]["staff_ids"] = [membership_id]
    assigned = (await owner.post("/api/v1/bookings", json=mine)).json()
    other = (
        await owner.post(
            "/api/v1/bookings",
            json=booking_payload(
                client_id,
                title="Other",
                functions=[{"name": "Wedding", "event_date": "2027-03-01"}],
            ),
        )
    ).json()
    folders = (await photographer.get(f"/api/v1/media/orders/{assigned['id']}/folders")).json()
    assert (await upload(photographer, folders[0]["id"], jpeg()))["status"] == "ready"
    assert (await photographer.get(f"/api/v1/media/orders/{other['id']}/folders")).status_code == 404
    assert (await photographer.delete(f"/api/v1/media/folders/{folders[0]['id']}")).status_code == 403


async def test_local_upload_links_can_skip_the_web_proxy() -> None:
    """Upload bytes must not go through Next.js's dev proxy: it cuts bodies off at 10 MB, the API
    then waits for the rest, and the proxy gives up after 30 s with a bare 500. With
    STORAGE_LOCAL_UPLOAD_URL the signed PUT goes straight to the API (as R2 links go to R2)."""
    from app.core.config import get_settings
    from app.integrations.storage import LocalStorage

    settings = get_settings()
    proxied = LocalStorage(settings).presign_upload("studios/x/web/a/t.webp", "image/webp", 100)
    assert proxied.url.startswith("http://testserver/api/v1/storage/local/")
    direct = LocalStorage(settings.model_copy(update={"storage_local_upload_url": "http://localhost:8000/"}))
    signed = direct.presign_upload("studios/x/web/a/t.webp", "image/webp", 100)  # web copies, logos
    assert signed.url.startswith("http://localhost:8000/api/v1/storage/local/")
    # downloads still use the browser's origin
    assert direct.presign_download("studios/x/web/a/t.webp").startswith("http://testserver/")


async def test_large_upload_streams_to_storage_and_completes(make_client: ClientFactory) -> None:
    """A photo over 10 MB (most 24 MP JPEGs) is stored whole and processed."""
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    folder = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]
    data = jpeg() + bytes(11 * 1024 * 1024)  # a valid JPEG padded past Next's 10 MB cut-off
    photo = await upload(owner, folder["id"], data)
    assert photo["status"] == "ready" and photo["size_bytes"] == len(data)


async def test_complete_is_idempotent_for_client_retries(make_client: ClientFactory) -> None:
    """The browser retries "complete" after a dropped connection; the second call is a no-op."""
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    data = jpeg()
    ticket = await start(owner, folder_id, data)
    file_id = google().send(ticket["drive_upload_url"], data)
    first, again = await complete(owner, ticket, file_id, data), await complete(owner, ticket, file_id, data)
    assert first.status_code == 200 and again.status_code == 200 and again.json()["status"] == "ready"
    listed = (await owner.get(f"/api/v1/media/folders/{folder_id}/photos")).json()
    assert listed["total"] == 1


async def _folder_of_new_booking(owner: Api) -> str:
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    return str((await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]["id"])


async def test_interrupted_upload_resumes_where_google_stopped(make_client: ClientFactory) -> None:
    """A dropped connection loses only the unfinished chunk: Google says how much it has (308 with
    Range) and the rest follows. Complete before the end is refused."""
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    data = jpeg(1600, 1200, "teal") + bytes(600 * 1024)
    ticket = await start(owner, folder_id, data)
    url, chunk = ticket["drive_upload_url"], 256 * 1024
    assert ticket["chunk_size"] % chunk == 0
    assert google().put(url, data, start=0, end=chunk).status_code == 308
    asked = google().status(url, len(data))
    assert asked.status_code == 308 and asked.headers["Range"] == f"bytes=0-{chunk - 1}"
    early = await complete(owner, ticket, "drvmissing", data)
    assert early.status_code == 422 and early.json()["error"]["code"] == "upload_incomplete"
    finished = google().put(url, data, start=chunk)
    assert finished.status_code == 200
    again = google().status(url, len(data))  # asking after the end returns the same file
    assert again.json()["id"] == finished.json()["id"]
    done = await complete(owner, ticket, finished.json()["id"], data)
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "ready" and done.json()["width"] == 1600
    assert len(google().originals()) == 1


async def test_upload_steps_are_scoped_to_the_studio(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    booking = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()
    folders = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()
    folder_id, other_folder = folders[0]["id"], folders[1]["id"]
    data = jpeg()
    ticket = await start(owner, folder_id, data, "a.jpg")
    file_id = google().send(ticket["drive_upload_url"], data)
    stranger = await owner_with_studio(make_client, email="other@example.com")
    with google().active():
        for step, body in (("complete", {"drive_file_id": file_id}), ("restart", {"reason": "gone"})):
            foreign = await stranger.post(f"/api/v1/media/photos/{ticket['photo_id']}/{step}", json=body)
            assert foreign.status_code == 404
        # a file in some other Drive folder doesn't count as this photo's original
        other = await start(owner, other_folder, data, "b.jpg")
        wrong = await complete(owner, other, file_id, data)
    assert wrong.status_code == 422 and wrong.json()["error"]["code"] == "upload_incomplete"


async def test_damaged_file_is_deleted_and_sent_again(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    data = jpeg()
    ticket = await start(owner, folder_id, data)
    damaged = data[:-10] + b"0123456789"  # same size, different bytes
    file_id = google().send(ticket["drive_upload_url"], damaged)
    refused = await complete(owner, ticket, file_id, data)
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "upload_corrupt"
    assert google().originals() == []  # the broken copy is gone from Drive
    with google().active():
        fresh = (
            await owner.post(f"/api/v1/media/photos/{ticket['photo_id']}/restart", json={"reason": "corrupt"})
        ).json()
    assert fresh["drive_upload_url"] != ticket["drive_upload_url"]
    done = await complete(owner, ticket, google().send(fresh["drive_upload_url"], data), data)
    assert done.status_code == 200 and done.json()["status"] == "ready"


async def test_same_file_is_never_sent_twice(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    data = jpeg()
    await upload(owner, folder_id, data, "IMG_1.jpg")
    again = (await start_batch(owner, folder_id, [("IMG_1.jpg", len(data)), ("IMG_2.jpg", len(data))])).json()
    assert again["already_there"] == ["IMG_1.jpg"]
    assert [t["filename"] for t in again["tickets"]] == ["IMG_2.jpg"]


async def test_full_drive_moves_new_uploads_to_the_next_drive(make_client: ClientFactory) -> None:
    """Google refuses a file bigger than the free space when the session opens: that Drive is
    marked full and the upload (and the rest of the booking) goes to the next one."""
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    first_id = await connect_drive(owner)
    async with session_factory()() as db:
        studio_id = (await db.get_one(DriveConnection, first_id)).studio_id
        db.add(
            DriveConnection(
                studio_id=studio_id,
                refresh_token_encrypted=crypto.encrypt("refresh-2"),
                google_email="d2@x.com",
                position=1,
            )
        )
        await db.commit()
    google().full_starts = 1
    data = jpeg()
    ticket = await start(owner, folder_id, data)
    async with session_factory()() as db:
        first = await db.get_one(DriveConnection, first_id)
        assert first.full_since is not None and str(ticket["drive_connection_id"]) != first_id
    # mid-file the next Drive fills up too: the browser asks for a restart on another Drive
    google().busy_starts = 0
    with google().active():
        refused = await owner.post(
            f"/api/v1/media/photos/{ticket['photo_id']}/restart", json={"reason": "full"}
        )
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "drive_full"
    alerts = [a["kind"] for a in (await owner.get("/api/v1/notifications")).json()["items"]]
    assert alerts.count("drive_switched") == 1


async def test_revoked_or_busy_drive_is_skipped(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    first_id = await connect_drive(owner, token="refresh-dead")
    async with session_factory()() as db:
        studio_id = (await db.get_one(DriveConnection, first_id)).studio_id
        db.add(
            DriveConnection(
                studio_id=studio_id, refresh_token_encrypted=crypto.encrypt("refresh-2"), position=1
            )
        )
        await db.commit()
    google().revoked.add("refresh-dead")
    ticket = await start(owner, folder_id, jpeg())
    assert str(ticket["drive_connection_id"]) != first_id
    async with session_factory()() as db:
        assert (await db.get_one(DriveConnection, first_id)).status == "error"
    google().busy_starts = 1  # Google's daily limit on the second Drive, and no third one
    busy = await start_batch(owner, folder_id, [("x.jpg", 100)])
    assert busy.status_code == 409 and busy.json()["error"]["code"] == "drive_busy"


async def test_drive_outage_is_a_503_the_browser_retries(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    data = jpeg()
    ticket = await start(owner, folder_id, data)
    file_id = google().send(ticket["drive_upload_url"], data)
    google().down = True
    failed = await complete(owner, ticket, file_id, data)
    assert failed.status_code == 503 and failed.json()["error"]["code"] == "drive_unavailable"
    google().down = False
    assert (await complete(owner, ticket, file_id, data)).status_code == 200


async def test_face_scan_waits_for_drive_instead_of_using_the_small_copy(make_client: ClientFactory) -> None:
    from app.features.faces.service import detect_photo, retry_waiting_faces

    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    photo = await upload(owner, folder_id, jpeg())
    async with session_factory()() as db:
        stored = await db.get_one(Photo, photo["id"])
        stored.faces_status = "pending"
        await db.commit()
    google().download_fails = True
    with google().active():
        await detect_photo(photo["id"])
    async with session_factory()() as db:
        assert (await db.get_one(Photo, photo["id"])).faces_status == "waiting"
    alerts = [a["kind"] for a in (await owner.get("/api/v1/notifications")).json()["items"]]
    assert "faces_waiting" in alerts
    google().download_fails = False
    with google().active():
        assert await retry_waiting_faces() == 1
    async with session_factory()() as db:
        assert (await db.get_one(Photo, photo["id"])).faces_status == "done"


async def test_abandoned_uploads_are_cleaned_up_after_the_resume_window(make_client: ClientFactory) -> None:
    from datetime import UTC, datetime, timedelta

    from app.features.maintenance import abandoned_uploads

    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    kept = await upload(owner, folder_id, jpeg(), "kept.jpg")
    await start(owner, folder_id, jpeg(), "abandoned.jpg")
    with google().active():
        assert await abandoned_uploads() == 0  # still inside the resume window
        assert await abandoned_uploads(datetime.now(UTC) + timedelta(days=8)) == 1
    async with session_factory()() as db:
        left = (await db.scalars(select(Photo.id))).all()
    assert [str(i) for i in left] == [kept["id"]]


async def test_background_jobs_keep_complete_fast(make_client: ClientFactory) -> None:
    """With JOBS_EAGER_BACKGROUND (development), "complete" returns before the web copies and
    face work are made, so a batch of uploads never waits on image processing."""
    from app.core.config import get_settings
    from app.jobs import queue

    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    folder = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]
    settings = get_settings()
    settings.jobs_eager_background = True
    try:
        # Google stays faked until the background jobs finish: they read the originals from Drive.
        with google().active():
            photos = [
                await upload(owner, folder["id"], jpeg(color=c), f"IMG_{c}.jpg") for c in ("red", "blue")
            ]
            assert [p["status"] for p in photos] == ["processing", "processing"]
            await queue.drain_background()
    finally:
        settings.jobs_eager_background = False
    listed = (await owner.get(f"/api/v1/media/folders/{folder['id']}/photos")).json()
    assert [p["status"] for p in listed["items"]] == ["ready", "ready"]
    assert all(p["thumb_url"] for p in listed["items"])


async def test_background_jobs_skip_duplicates_while_waiting() -> None:
    """Like Procrastinate's queueing lock: a second job with the same lock is dropped while the
    first is still waiting, and runs again once the first has started."""
    import asyncio

    from app.core.config import get_settings
    from app.jobs import queue

    runs: list[str] = []
    gate = asyncio.Event()

    async def handler(photo_id: str) -> None:
        runs.append(photo_id)
        await gate.wait()

    settings = get_settings()
    settings.jobs_eager_background = True
    original = queue.resolve
    queue.resolve = lambda name: handler  # type: ignore[assignment]
    try:
        await queue.enqueue("media.process_photo", lock="process:1", photo_id="1")
        await queue.enqueue("media.process_photo", lock="process:1", photo_id="1")  # waiting: dropped
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert runs == ["1"]  # started, so the lock is free again
        await queue.enqueue("media.process_photo", lock="process:1", photo_id="1")
        await asyncio.sleep(0)
        gate.set()
        await queue.drain_background()
    finally:
        queue.resolve = original  # type: ignore[assignment]
        settings.jobs_eager_background = False
    assert runs == ["1", "1"]


async def test_discard_drops_the_unfinished_upload_but_never_a_finished_photo(
    make_client: ClientFactory,
) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    ticket = await start(owner, folder_id, jpeg())
    aborted = await owner.post(f"/api/v1/media/photos/{ticket['photo_id']}/abort")
    assert aborted.status_code == 204
    async with session_factory()() as db:
        assert await db.get(Photo, ticket["photo_id"]) is None
    kept = await upload(owner, folder_id, jpeg(color="navy"), "kept.jpg")
    same = await owner.post(f"/api/v1/media/photos/{kept['id']}/abort")  # a stale "discard"
    assert same.status_code == 204
    async with session_factory()() as db:
        assert await db.get(Photo, kept["id"]) is not None


async def test_folder_summary_counts_photos_without_listing_them(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    for color in ("red", "green", "blue"):
        await upload(owner, folder_id, jpeg(color=color), f"{color}.jpg")
    await start(owner, folder_id, jpeg(), "unfinished.jpg")  # not counted until it finishes
    async with session_factory()() as db:
        broken = (await db.scalars(select(Photo).where(Photo.original_filename == "blue.jpg"))).one()
        broken.status, broken.error = "failed", "This image couldn't be read."
        await db.commit()
    summary = (await owner.get(f"/api/v1/media/folders/{folder_id}/summary")).json()
    assert summary["total"] == 3 and summary["ready"] == 2 and summary["failed"] == 1
    assert summary["processing"] == 0 and summary["drive_not_connected"] == 0 and summary["in_drive"] == 3
    assert [p["filename"] for p in summary["failed_photos"]] == ["blue.jpg"]
    stranger = await owner_with_studio(make_client, email="other@example.com")
    assert (await stranger.get(f"/api/v1/media/folders/{folder_id}/summary")).status_code == 404


async def test_staff_uploads_lock_once_the_couple_submits(make_client: ClientFactory) -> None:
    from urllib.parse import parse_qs, urlparse

    owner = await owner_with_studio(make_client)
    photographer, membership_id = await add_member(owner, make_client, "p@example.com", "photographer", "P")
    payload = booking_payload(await create_client_record(owner))
    payload["functions"][0]["staff_ids"] = [membership_id]
    booking = (await owner.post("/api/v1/bookings", json=payload)).json()
    folder = (await photographer.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]
    # an upload the photographer started before the couple submitted can still finish
    ticket = await start(photographer, folder["id"], jpeg(), "IMG_LATE.jpg")
    gallery = (
        await owner.patch(
            f"/api/v1/galleries/orders/{booking['id']}", json={"pin": "246813", "published": True}
        )
    ).json()
    couple = await make_client()
    token = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    code = gallery["code"]
    await couple.post(f"/api/v1/g/{code}/access", json={"pin": "246813", "selector_token": token})
    assert (await couple.post(f"/api/v1/g/{code}/submit")).status_code == 200

    blocked = await photographer.post(
        f"/api/v1/media/folders/{folder['id']}/uploads",
        json={"files": [{"filename": "IMG_2.jpg", "size_bytes": 10, "content_type": "image/jpeg"}]},
    )
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "uploads_locked"
    data = jpeg()
    late = await complete(photographer, ticket, google().send(ticket["drive_upload_url"], data), data)
    assert late.status_code == 200
    # the owner can still upload; reopening the selection lets the team add photos again
    assert (await upload(owner, folder["id"], jpeg(color="blue"), "IMG_OWNER.jpg"))["status"] == "ready"
    couple_sel = gallery["selectors"][0]
    await owner.put(
        f"/api/v1/galleries/orders/{booking['id']}/selectors/{couple_sel['id']}",
        params={"reopen": True},
        json={"name": couple_sel["name"], "phone": couple_sel["phone"]},
    )
    assert (await upload(photographer, folder["id"], jpeg(color="green"), "IMG_3.jpg"))["status"] == "ready"


async def _two_drives(owner: Api, *, spillover: bool = True) -> tuple[dict, dict, object, object]:  # type: ignore[type-arg]
    booking = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()
    folder = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]
    studio_id = (await owner.get("/api/v1/studios/current")).json()["id"]
    async with session_factory()() as db:
        first = DriveConnection(
            studio_id=studio_id,
            google_email="a@x.com",
            is_default=True,
            refresh_token_encrypted=crypto.encrypt("r1"),
        )
        second = DriveConnection(
            studio_id=studio_id, google_email="b@x.com", refresh_token_encrypted=crypto.encrypt("r2")
        )
        db.add_all([first, second])
        await db.commit()
        ids = (first.id, second.id)
    if not spillover:
        assert (await owner.put("/api/v1/media/drive/settings", json={"spillover": False})).status_code == 204
    return booking, folder, ids[0], ids[1]


async def test_studio_arranges_its_drives_in_order(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    _booking, _folder, first, second = await _two_drives(owner)
    studio_id = (await owner.get("/api/v1/studios/current")).json()["id"]
    async with session_factory()() as db:
        third = DriveConnection(
            studio_id=studio_id, google_email="c@x.com", refresh_token_encrypted=crypto.encrypt("r3")
        )
        db.add(third)
        await db.commit()
        third_id = third.id

    async def emails() -> list[tuple[str, bool]]:
        accounts = (await owner.get("/api/v1/media/drive")).json()["accounts"]
        return [(a["google_email"], a["is_default"]) for a in accounts]

    order = [str(third_id), str(first), str(second)]
    assert (await owner.put("/api/v1/media/drive/order", json={"ids": order})).status_code == 204
    assert await emails() == [("c@x.com", True), ("a@x.com", False), ("b@x.com", False)]

    # Making one active moves it to the top; the rest keep their order.
    assert (
        await owner.patch(f"/api/v1/media/drive/accounts/{second}", json={"is_default": True})
    ).status_code == 204
    assert await emails() == [("b@x.com", True), ("c@x.com", False), ("a@x.com", False)]

    # When the active one is full, the next in the studio's order takes over.
    async with session_factory()() as db:
        (await db.get_one(DriveConnection, second)).full_since = datetime.now(UTC)
        await db.commit()
        nxt = await next_with_room(db, uuid.UUID(studio_id), second)  # type: ignore[arg-type]
        assert nxt is not None and nxt.id == third_id

    # The list must name every Drive exactly once.
    for ids in ([str(first)], [str(first), str(first), str(second), str(third_id)]):
        bad = await owner.put("/api/v1/media/drive/order", json={"ids": ids})
        assert bad.status_code == 422 and bad.json()["error"]["code"] == "drive_order"
    member, _ = await add_member(owner, make_client, "p@example.com", "photographer", "P")
    denied = await member.put("/api/v1/media/drive/order", json={"ids": order})
    assert denied.status_code == 403


async def test_drive_page_shows_broken_logins_instead_of_connected(make_client: ClientFactory) -> None:
    """A revoked login, or one without Drive access, shows as broken (once alerted), never "Connected"."""
    from pydantic import SecretStr

    from app.core.config import get_settings

    owner = await owner_with_studio(make_client)
    await _two_drives(owner)
    settings = get_settings()
    settings.google_client_id, settings.google_client_secret = "cid", SecretStr("secret")

    def token(request: httpx.Request) -> httpx.Response:
        if b"refresh_token=r1" in request.content:
            return httpx.Response(400, json={"error": "invalid_grant"})
        return httpx.Response(200, json={"access_token": "a"})

    no_access = {"error": {"code": 403, "errors": [{"reason": "insufficientPermissions"}]}}
    try:
        with respx.mock(assert_all_called=False) as mock:
            mock.post("https://oauth2.googleapis.com/token").mock(side_effect=token)
            mock.get("https://www.googleapis.com/drive/v3/about").mock(
                return_value=httpx.Response(403, json=no_access)
            )
            body = (await owner.get("/api/v1/media/drive")).json()
            again = (await owner.get("/api/v1/media/drive")).json()
    finally:
        settings.google_client_id, settings.google_client_secret = "", None

    assert [a["status"] for a in body["accounts"]] == ["error", "error"]
    assert body["connected"] is False and again["connected"] is False
    alerts = [
        a for a in (await owner.get("/api/v1/notifications")).json()["items"] if a["kind"] == "drive_error"
    ]
    assert len(alerts) == 2  # one per Drive, not one per page load


async def test_drive_connect_without_the_drive_box_is_refused() -> None:
    from pydantic import SecretStr

    from app.core.config import get_settings
    from app.core.errors import AppError
    from app.integrations import google_drive

    settings = get_settings()
    settings.google_client_id, settings.google_client_secret = "cid", SecretStr("secret")
    try:
        with respx.mock() as mock:
            mock.post("https://oauth2.googleapis.com/token").mock(
                return_value=httpx.Response(
                    200,
                    json={
                        "refresh_token": "r",
                        "scope": "openid https://www.googleapis.com/auth/userinfo.email",
                    },
                )
            )
            with pytest.raises(AppError) as refused:
                await google_drive.exchange_code(settings, "code")
    finally:
        settings.google_client_id, settings.google_client_secret = "", None
    assert refused.value.code == "drive_scope"
