import io
import re
import uuid
from datetime import UTC, datetime

import httpx
import respx
from PIL import Image
from sqlalchemy import select

from app.core import crypto
from app.database.session import session_factory
from app.features.media.drive import next_with_room, requeue_waiting
from app.features.media.models import DriveConnection, Photo
from tests.conftest import Api, ClientFactory
from tests.helpers import add_member, booking_payload, create_client_record, owner_with_studio


def jpeg(width: int = 1200, height: int = 800, color: str = "orange") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), color).save(out, "JPEG")
    return out.getvalue()


async def start(client: Api, folder_id: str, data: bytes, name: str = "IMG_0001.jpg") -> dict:  # type: ignore[type-arg]
    batch = (
        await client.post(
            f"/api/v1/media/folders/{folder_id}/uploads",
            json={"files": [{"filename": name, "size_bytes": len(data), "content_type": "image/jpeg"}]},
        )
    ).json()
    return dict(batch["tickets"][0])


async def put_parts(client: Api, data: bytes, part_size: int, parts: list[dict]) -> None:  # type: ignore[type-arg]
    for part in parts:
        n = part["part_number"]
        chunk = data[(n - 1) * part_size : n * part_size]
        put = await client.put(part["url"].replace("http://testserver", ""), content=chunk)
        assert put.status_code == 204, put.text


async def upload(client: Api, folder_id: str, data: bytes, name: str = "IMG_0001.jpg") -> dict:  # type: ignore[type-arg]
    """The browser's flow: ticket, PUT every part to its signed URL, complete."""
    ticket = await start(client, folder_id, data, name)
    await put_parts(client, data, ticket["part_size"], ticket["parts"])
    done = await client.post(
        f"/api/v1/media/photos/{ticket['photo_id']}/complete", json={"upload_token": ticket["upload_token"]}
    )
    assert done.status_code == 200, done.text
    return dict(done.json())


async def test_upload_creates_web_copies_and_waits_for_drive(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    folders = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()
    assert [f["name"] for f in folders] == ["Haldi", "Wedding"]
    photo = await upload(owner, folders[0]["id"], jpeg())
    assert photo["status"] == "ready" and photo["width"] == 1200
    assert photo["drive_status"] == "not_connected"
    thumb = await owner.get(photo["thumb_url"].replace("http://testserver", ""))
    with Image.open(io.BytesIO(thumb.content)) as img:
        assert max(img.size) == 400
    listed = (await owner.get(f"/api/v1/media/folders/{folders[0]['id']}/photos")).json()
    assert listed["total"] == 1
    rejected = (
        await owner.post(
            f"/api/v1/media/folders/{folders[0]['id']}/uploads",
            json={"files": [{"filename": "notes.pdf", "size_bytes": 10, "content_type": "application/pdf"}]},
        )
    ).json()
    assert rejected["tickets"] == [] and "notes.pdf" in rejected["rejected"][0]


async def test_fake_image_is_rejected(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    booking = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()
    folder = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]
    data = b"<html>not an image</html>"
    ticket = await start(owner, folder["id"], data, "x.jpg")
    await put_parts(owner, data, ticket["part_size"], ticket["parts"])
    done = await owner.post(
        f"/api/v1/media/photos/{ticket['photo_id']}/complete", json={"upload_token": ticket["upload_token"]}
    )
    assert done.status_code == 422 and done.json()["error"]["code"] == "invalid_image"


async def test_forward_to_drive_after_connect(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    booking = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()
    folder = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]
    photo = await upload(owner, folder["id"], jpeg())
    studio_id = (await owner.get("/api/v1/studios/current")).json()["id"]
    async with session_factory()() as db:
        db.add(DriveConnection(studio_id=studio_id, refresh_token_encrypted=crypto.encrypt("refresh-1")))
        await db.commit()
    from pydantic import SecretStr

    from app.core.config import get_settings

    settings = get_settings()
    settings.google_client_id, settings.google_client_secret = "cid", SecretStr("secret")
    try:
        with respx.mock(assert_all_called=False) as mock:
            mock.post("https://oauth2.googleapis.com/token").mock(
                return_value=httpx.Response(200, json={"access_token": "a"})
            )
            created = iter(["root", "booking", "folder"])
            mock.post("https://www.googleapis.com/drive/v3/files").mock(
                side_effect=lambda req: httpx.Response(200, json={"id": next(created)})
            )
            mock.post(re.compile(r"https://www.googleapis.com/upload/drive/v3/files.*")).mock(
                return_value=httpx.Response(200, headers={"Location": "https://upload.example/session"})
            )
            mock.put("https://upload.example/session").mock(
                return_value=httpx.Response(200, json={"id": "file-1"})
            )
            assert await requeue_waiting() == 1
    finally:
        settings.google_client_id, settings.google_client_secret = "", None
    async with session_factory()() as db:
        stored = await db.scalar(select(Photo).where(Photo.id == photo["id"]))
        assert stored is not None and stored.drive_status == "done" and stored.drive_file_id == "file-1"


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


async def test_parallel_drive_forwards_create_each_folder_once(make_client: ClientFactory) -> None:
    """Regression: parallel upload jobs each created their own booking folder in Drive."""
    import asyncio

    from pydantic import SecretStr

    from app.core.config import get_settings
    from app.features.media.drive import forward_to_drive

    owner = await owner_with_studio(make_client)
    booking = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()
    folder = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]
    photos = [
        await upload(owner, folder["id"], jpeg(color=c), f"IMG_{i}.jpg")
        for i, c in enumerate(["red", "green", "blue"])
    ]
    studio_id = (await owner.get("/api/v1/studios/current")).json()["id"]
    async with session_factory()() as db:
        db.add(DriveConnection(studio_id=studio_id, refresh_token_encrypted=crypto.encrypt("refresh-1")))
        await db.commit()

    settings = get_settings()
    settings.google_client_id, settings.google_client_secret = "cid", SecretStr("secret")
    created: list[str] = []

    def make_folder(request: httpx.Request) -> httpx.Response:
        created.append(request.content.decode())
        return httpx.Response(200, json={"id": f"folder-{len(created)}"})

    try:
        with respx.mock(assert_all_called=False) as mock:
            mock.post("https://oauth2.googleapis.com/token").mock(
                return_value=httpx.Response(200, json={"access_token": "a"})
            )
            mock.post("https://www.googleapis.com/drive/v3/files").mock(side_effect=make_folder)
            mock.get(re.compile(r"https://www.googleapis.com/drive/v3/files/.*")).mock(
                return_value=httpx.Response(200, json={"id": "x", "trashed": False})
            )
            mock.post(re.compile(r"https://www.googleapis.com/upload/drive/v3/files.*")).mock(
                return_value=httpx.Response(200, headers={"Location": "https://upload.example/session"})
            )
            mock.put("https://upload.example/session").mock(
                return_value=httpx.Response(200, json={"id": "file-1"})
            )
            await asyncio.gather(*(forward_to_drive(p["id"]) for p in photos))
    finally:
        settings.google_client_id, settings.google_client_secret = "", None

    assert len(created) == 3, created  # studio root, the booking, the function folder: once each
    async with session_factory()() as db:
        stored = (await db.scalars(select(Photo).where(Photo.id.in_([p["id"] for p in photos])))).all()
        assert {p.drive_status for p in stored} == {"done"}


async def test_booking_can_use_a_second_drive(make_client: ClientFactory) -> None:
    """A studio with two Drive accounts sends a booking's originals to the one chosen for it."""
    from pydantic import SecretStr

    from app.core.config import get_settings
    from app.features.media.drive import forward_to_drive
    from app.features.media.models import DriveFolder

    owner = await owner_with_studio(make_client)
    booking = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()
    folder = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]
    photo = await upload(owner, folder["id"], jpeg())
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
        second_id = second.id

    status = (await owner.get("/api/v1/media/drive")).json()
    assert [a["google_email"] for a in status["accounts"]] == ["a@x.com", "b@x.com"]
    chosen = await owner.put(
        f"/api/v1/media/orders/{booking['id']}/drive", json={"connection_id": str(second_id)}
    )
    assert chosen.status_code == 200 and chosen.json()["connection_id"] == str(second_id)

    settings = get_settings()
    settings.google_client_id, settings.google_client_secret = "cid", SecretStr("secret")
    made = iter(range(1, 100))
    try:
        with respx.mock(assert_all_called=False) as mock:
            mock.post("https://oauth2.googleapis.com/token").mock(
                return_value=httpx.Response(200, json={"access_token": "a"})
            )
            mock.post("https://www.googleapis.com/drive/v3/files").mock(
                side_effect=lambda req: httpx.Response(200, json={"id": f"f{next(made)}"})
            )
            mock.post(re.compile(r"https://www.googleapis.com/upload/drive/v3/files.*")).mock(
                return_value=httpx.Response(200, headers={"Location": "https://upload.example/session"})
            )
            mock.put("https://upload.example/session").mock(
                return_value=httpx.Response(200, json={"id": "file-1"})
            )
            await forward_to_drive(photo["id"])
    finally:
        settings.google_client_id, settings.google_client_secret = "", None

    async with session_factory()() as db:
        stored = await db.scalar(select(Photo).where(Photo.id == photo["id"]))
        assert stored is not None and stored.drive_connection_id == second_id
        rows = (await db.scalars(select(DriveFolder))).all()
        assert {r.connection_id for r in rows} == {second_id}
        assert {r.key.split(":")[0] for r in rows} == {"order", "folder"}

    # Make the second account the default, then disconnecting it promotes the other.
    assert (
        await owner.patch(f"/api/v1/media/drive/accounts/{second_id}", json={"is_default": True})
    ).status_code == 204
    accounts = (await owner.get("/api/v1/media/drive")).json()["accounts"]
    assert accounts[0]["google_email"] == "b@x.com" and accounts[0]["is_default"]
    assert (await owner.delete(f"/api/v1/media/drive/accounts/{second_id}")).status_code == 204
    accounts = (await owner.get("/api/v1/media/drive")).json()["accounts"]
    assert [(a["google_email"], a["is_default"]) for a in accounts] == [("a@x.com", True)]


async def test_local_upload_links_can_skip_the_web_proxy() -> None:
    """Upload bytes must not go through Next.js's dev proxy: it cuts bodies off at 10 MB, the API
    then waits for the rest, and the proxy gives up after 30 s with a bare 500. With
    STORAGE_LOCAL_UPLOAD_URL the signed PUT goes straight to the API (as R2 links go to R2)."""
    from app.core.config import get_settings
    from app.integrations.storage import LocalStorage

    settings = get_settings()
    proxied = LocalStorage(settings).presign_part("studios/x/staging/a", "0" * 32, 1, 100)
    assert proxied.startswith("http://testserver/api/v1/storage/local/")
    direct = LocalStorage(settings.model_copy(update={"storage_local_upload_url": "http://localhost:8000/"}))
    assert direct.presign_part("studios/x/staging/a", "0" * 32, 1, 100).startswith(
        "http://localhost:8000/api/v1/storage/local/"
    )
    signed = direct.presign_upload("studios/x/staging/a", "image/jpeg", 100)  # logos, documents
    assert signed.url.startswith("http://localhost:8000/api/v1/storage/local/")
    # downloads still use the browser's origin
    assert direct.presign_download("studios/x/staging/a").startswith("http://testserver/")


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
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    folder = (await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]
    data = jpeg()
    ticket = await start(owner, folder["id"], data)
    await put_parts(owner, data, ticket["part_size"], ticket["parts"])
    url = f"/api/v1/media/photos/{ticket['photo_id']}/complete"
    first = await owner.post(url, json={"upload_token": ticket["upload_token"]})
    again = await owner.post(url, json={"upload_token": ticket["upload_token"]})
    assert first.status_code == 200 and again.status_code == 200 and again.json()["status"] == "ready"
    listed = (await owner.get(f"/api/v1/media/folders/{folder['id']}/photos")).json()
    assert listed["total"] == 1
    resumed = await owner.post(
        f"/api/v1/media/photos/{ticket['photo_id']}/resume", json={"upload_token": ticket["upload_token"]}
    )
    assert resumed.json()["completed"] is True and resumed.json()["parts"] == []


async def _folder_of_new_booking(owner: Api) -> str:
    client_id = await create_client_record(owner)
    booking = (await owner.post("/api/v1/bookings", json=booking_payload(client_id))).json()
    return str((await owner.get(f"/api/v1/media/orders/{booking['id']}/folders")).json()[0]["id"])


async def test_interrupted_upload_resumes_from_the_parts_storage_has(
    make_client: ClientFactory, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    """A dropped connection or a closed browser loses only unfinished parts: resume lists what
    arrived, signs fresh URLs for the rest, and complete joins them into the original bytes."""
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "upload_part_bytes", 64 * 1024)
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    data = jpeg(1600, 1200, "teal") + bytes(150 * 1024)  # parts of 64 KiB, the last one short
    ticket = await start(owner, folder_id, data)
    assert (
        ticket["part_count"] == -(-len(data) // (64 * 1024)) and len(ticket["parts"]) == ticket["part_count"]
    )
    body = {"upload_token": ticket["upload_token"]}
    photo_url = f"/api/v1/media/photos/{ticket['photo_id']}"

    sent = [p for p in ticket["parts"] if p["part_number"] != 2]  # part 2 is lost mid-flight
    await put_parts(owner, data, ticket["part_size"], sent)
    early = await owner.post(f"{photo_url}/complete", json=body)
    assert early.status_code == 422 and early.json()["error"]["code"] == "upload_incomplete"
    assert early.json()["error"]["details"]["missing"] == [2]

    resumed = (await owner.post(f"{photo_url}/resume", json=body)).json()
    assert resumed["completed"] is False
    assert resumed["done_parts"] == [n for n in range(1, ticket["part_count"] + 1) if n != 2]
    assert [p["part_number"] for p in resumed["parts"]] == [2]
    await put_parts(owner, data, resumed["part_size"], resumed["parts"])
    await put_parts(owner, data, resumed["part_size"], sent[:1])  # a repeated part is harmless
    done = await owner.post(f"{photo_url}/complete", json=body)
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "ready" and done.json()["width"] == 1600
    assert done.json()["size_bytes"] == len(data)


async def test_resume_is_scoped_to_the_studio_and_its_token(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    data = jpeg()
    first, second = await start(owner, folder_id, data, "a.jpg"), await start(owner, folder_id, data, "b.jpg")
    # another photo's token doesn't open this upload
    mixed = await owner.post(
        f"/api/v1/media/photos/{first['photo_id']}/resume", json={"upload_token": second["upload_token"]}
    )
    assert mixed.status_code == 409 and mixed.json()["error"]["code"] == "upload_expired"
    # another studio sees nothing at all
    stranger = await owner_with_studio(make_client, email="other@example.com")
    for step in ("resume", "complete"):
        foreign = await stranger.post(
            f"/api/v1/media/photos/{first['photo_id']}/{step}", json={"upload_token": first["upload_token"]}
        )
        assert foreign.status_code == 404


async def test_aborted_upload_asks_to_start_again(make_client: ClientFactory) -> None:
    from app.database.session import session_factory as sessions
    from app.features.media.service import _UploadPlan
    from app.integrations.storage import get_storage

    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    ticket = await start(owner, folder_id, jpeg())
    async with sessions()() as db:
        photo = await db.get_one(Photo, ticket["photo_id"])
        plan = _UploadPlan.from_token(ticket["upload_token"], photo)
        assert photo.staging_key
        await get_storage().abort_multipart(photo.staging_key, plan.upload_id)  # e.g. R2 lifecycle rule
    gone = await owner.post(
        f"/api/v1/media/photos/{ticket['photo_id']}/resume", json={"upload_token": ticket["upload_token"]}
    )
    assert gone.status_code == 409 and gone.json()["error"]["code"] == "upload_expired"
    put = await owner.put(ticket["parts"][0]["url"].replace("http://testserver", ""), content=b"x")
    assert put.status_code == 409 and put.json()["error"]["code"] == "upload_expired"


async def test_storage_outage_is_a_503_the_browser_retries(make_client: ClientFactory, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.integrations.storage import get_storage

    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    data = jpeg()
    ticket = await start(owner, folder_id, data)
    await put_parts(owner, data, ticket["part_size"], ticket["parts"])

    async def down(*_: object) -> None:
        raise OSError("connection reset")

    monkeypatch.setattr(get_storage(), "list_parts", down)
    url = f"/api/v1/media/photos/{ticket['photo_id']}/complete"
    failed = await owner.post(url, json={"upload_token": ticket["upload_token"]})
    assert failed.status_code == 503 and failed.json()["error"]["code"] == "storage_unavailable"
    monkeypatch.undo()
    assert (await owner.post(url, json={"upload_token": ticket["upload_token"]})).status_code == 200


async def test_abandoned_uploads_are_cleaned_up_after_the_resume_window(make_client: ClientFactory) -> None:
    from datetime import UTC, datetime, timedelta

    from app.features.maintenance import abandoned_uploads

    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    kept = await upload(owner, folder_id, jpeg(), "kept.jpg")
    await start(owner, folder_id, jpeg(), "abandoned.jpg")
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
        photos = [await upload(owner, folder["id"], jpeg(color=c), f"IMG_{c}.jpg") for c in ("red", "blue")]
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


async def test_r2_multipart_pages_parts_and_reports_a_missing_upload() -> None:
    """R2 path without network: botocore's Stubber checks the exact S3 calls."""
    import pytest
    from botocore.stub import Stubber
    from pydantic import SecretStr

    from app.core.config import get_settings
    from app.integrations.storage import MultipartUploadGone, R2Storage, UploadedPart

    settings = get_settings().model_copy(
        update={
            "r2_account_id": "acct",
            "r2_access_key_id": "key",
            "r2_secret_access_key": SecretStr("secret"),
            "r2_bucket": "photos",
        }
    )
    r2 = R2Storage(settings)
    key = "studios/s1/staging/p1"
    with Stubber(r2._client) as stub:
        stub.add_response(
            "create_multipart_upload",
            {"UploadId": "u1"},
            {
                "Bucket": "photos",
                "Key": key,
                "ContentType": "image/jpeg",
                "CacheControl": "private, max-age=86400",
            },
        )
        stub.add_response(
            "list_parts",
            {
                "Parts": [{"PartNumber": 1, "Size": 8, "ETag": '"a"'}],
                "IsTruncated": True,
                "NextPartNumberMarker": 1,
            },
            {"Bucket": "photos", "Key": key, "UploadId": "u1", "PartNumberMarker": 0},
        )
        stub.add_response(
            "list_parts",
            {"Parts": [{"PartNumber": 2, "Size": 3, "ETag": '"b"'}], "IsTruncated": False},
            {"Bucket": "photos", "Key": key, "UploadId": "u1", "PartNumberMarker": 1},
        )
        stub.add_response(
            "complete_multipart_upload",
            {},
            {
                "Bucket": "photos",
                "Key": key,
                "UploadId": "u1",
                "MultipartUpload": {
                    "Parts": [{"ETag": '"a"', "PartNumber": 1}, {"ETag": '"b"', "PartNumber": 2}]
                },
            },
        )
        stub.add_client_error("list_parts", service_error_code="NoSuchUpload", http_status_code=404)
        assert await r2.create_multipart(key, "image/jpeg") == "u1"
        parts = await r2.list_parts(key, "u1")
        assert parts == [UploadedPart(1, 8, '"a"'), UploadedPart(2, 3, '"b"')]
        await r2.complete_multipart(key, "u1", parts)
        with pytest.raises(MultipartUploadGone):
            await r2.list_parts(key, "u1")
        stub.assert_no_pending_responses()
    url = r2.presign_part(key, "u1", 3, 100)
    assert "partNumber=3" in url and "uploadId=u1" in url


async def test_discard_aborts_the_unfinished_upload_but_never_a_finished_photo(
    make_client: ClientFactory,
) -> None:
    owner = await owner_with_studio(make_client)
    folder_id = await _folder_of_new_booking(owner)
    data = jpeg()
    ticket = await start(owner, folder_id, data)
    await put_parts(owner, data, ticket["part_size"], ticket["parts"])  # parts sent, never completed
    body = {"upload_token": ticket["upload_token"]}
    aborted = await owner.post(f"/api/v1/media/photos/{ticket['photo_id']}/abort", json=body)
    assert aborted.status_code == 204
    async with session_factory()() as db:
        assert await db.get(Photo, ticket["photo_id"]) is None
    put = await owner.put(ticket["parts"][0]["url"].replace("http://testserver", ""), content=b"x")
    assert put.status_code == 409  # the multipart upload is gone too

    kept = await upload(owner, folder_id, jpeg(color="navy"), "kept.jpg")
    async with session_factory()() as db:
        photo = await db.get_one(Photo, kept["id"])
        assert photo.status == "ready"
    # a finished photo isn't deleted by a stale "discard"
    ticket2 = await start(owner, folder_id, jpeg(color="olive"), "other.jpg")
    same = await owner.post(
        f"/api/v1/media/photos/{kept['id']}/abort", json={"upload_token": ticket2["upload_token"]}
    )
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
    assert summary["processing"] == 0 and summary["drive_not_connected"] == 3 and summary["in_drive"] == 0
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
    await put_parts(photographer, data, ticket["part_size"], ticket["parts"])
    late = await photographer.post(
        f"/api/v1/media/photos/{ticket['photo_id']}/complete", json={"upload_token": ticket["upload_token"]}
    )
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


FULL = httpx.Response(
    403, json={"error": {"errors": [{"reason": "storageQuotaExceeded"}], "code": 403, "message": "full"}}
)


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


def _google(
    mock: respx.MockRouter, uploads: list[httpx.Response], quota: tuple[str, str] = ("1000", "10")
) -> None:
    made = iter(range(1, 1000))
    mock.post("https://oauth2.googleapis.com/token").mock(
        return_value=httpx.Response(200, json={"access_token": "a"})
    )
    mock.post("https://www.googleapis.com/drive/v3/files").mock(
        side_effect=lambda req: httpx.Response(200, json={"id": f"f{next(made)}"})
    )
    mock.get(re.compile(r"https://www.googleapis.com/drive/v3/files/.*")).mock(
        return_value=httpx.Response(200, json={"id": "x", "trashed": False})
    )
    mock.get("https://www.googleapis.com/drive/v3/about").mock(
        return_value=httpx.Response(200, json={"storageQuota": {"limit": quota[0], "usage": quota[1]}})
    )
    mock.post(re.compile(r"https://www.googleapis.com/upload/drive/v3/files.*")).mock(
        return_value=httpx.Response(200, headers={"Location": "https://upload.example/session"})
    )
    mock.put("https://upload.example/session").mock(side_effect=uploads)


async def test_full_drive_hands_the_booking_to_the_next_drive(make_client: ClientFactory) -> None:
    from pydantic import SecretStr

    from app.core.config import get_settings
    from app.features.bookings.models import Order
    from app.features.media.drive import forward_to_drive
    from app.features.media.models import Folder

    owner = await owner_with_studio(make_client)
    booking, folder, first_id, second_id = await _two_drives(owner)
    photo = await upload(owner, folder["id"], jpeg())
    settings = get_settings()
    settings.google_client_id, settings.google_client_secret = "cid", SecretStr("secret")
    try:
        with respx.mock(assert_all_called=False) as mock:
            _google(mock, [FULL, httpx.Response(200, json={"id": "file-2"})])
            await forward_to_drive(photo["id"])
            space = (await owner.get(f"/api/v1/media/folders/{folder['id']}/drive-space")).json()
    finally:
        settings.google_client_id, settings.google_client_secret = "", None

    async with session_factory()() as db:
        stored = await db.scalar(select(Photo).where(Photo.id == photo["id"]))
        assert (
            stored is not None and stored.drive_status == "done" and stored.drive_connection_id == second_id
        )
        full = await db.get_one(DriveConnection, first_id)
        assert full.full_since is not None
        order = await db.get_one(Order, booking["id"])
        assert order.drive_connection_id == second_id  # later uploads go straight to the new Drive
        assert (await db.get_one(Folder, folder["id"])).drive_connection_id is None
    alerts = (await owner.get("/api/v1/notifications")).json()["items"]
    assert any(a["kind"] == "drive_switched" and "b@x.com" in a["title"] for a in alerts)
    # the space check reads Google's figures for where the folder now goes, and lists the full one
    assert space["google_email"] == "b@x.com" and space["free_bytes"] == 990
    assert [(o["google_email"], o["full"]) for o in space["others"]] == [("a@x.com", True)]
    accounts = (await owner.get("/api/v1/media/drive")).json()["accounts"]
    assert accounts[0]["full"] is True and accounts[1]["free_bytes"] == 990


async def test_full_drive_without_spillover_waits_and_alerts_the_owner(make_client: ClientFactory) -> None:
    from pydantic import SecretStr

    from app.core.config import get_settings
    from app.features.media.drive import forward_to_drive
    from app.integrations import messaging

    owner = await owner_with_studio(make_client)
    _booking, folder, first_id, _ = await _two_drives(owner, spillover=False)
    photo = await upload(owner, folder["id"], jpeg())
    settings = get_settings()
    settings.google_client_id, settings.google_client_secret = "cid", SecretStr("secret")
    try:
        with respx.mock(assert_all_called=False) as mock:
            _google(mock, [FULL, FULL])
            await forward_to_drive(photo["id"])
            await forward_to_drive(photo["id"])  # a retry: still full, no second alert
            # the studio frees space: the periodic check clears "full" and the photo goes through
            mock.put("https://upload.example/session").mock(
                return_value=httpx.Response(200, json={"id": "f"})
            )
            await requeue_waiting()
    finally:
        settings.google_client_id, settings.google_client_secret = "", None

    alerts = [
        a for a in (await owner.get("/api/v1/notifications")).json()["items"] if a["kind"] == "drive_full"
    ]
    assert len(alerts) == 1 and "a@x.com" in alerts[0]["title"]
    emails = [m for m in messaging.OUTBOX if m.subject == "Your Google Drive is full"]
    assert len(emails) == 1 and "a@x.com" in emails[0].body
    async with session_factory()() as db:
        stored = await db.scalar(select(Photo).where(Photo.id == photo["id"]))
        assert stored is not None and stored.drive_status == "done" and stored.drive_connection_id == first_id
        assert (await db.get_one(DriveConnection, first_id)).full_since is None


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


async def test_drive_problems_reach_the_studio_once(make_client: ClientFactory) -> None:
    """Revoked access, the daily upload limit and photos that keep failing each raise one alert."""
    import pytest
    from pydantic import SecretStr

    from app.core.config import get_settings
    from app.features.media.drive import forward_to_drive
    from app.integrations import google_drive, messaging

    owner = await owner_with_studio(make_client)
    booking, folder, first_id, second_id = await _two_drives(owner, spillover=False)
    async with session_factory()() as db:  # one Drive: a revoked one has nowhere to go, so it waits
        await db.delete(await db.get_one(DriveConnection, second_id))
        await db.commit()
    photo = await upload(owner, folder["id"], jpeg())
    settings = get_settings()
    settings.google_client_id, settings.google_client_secret = "cid", SecretStr("secret")
    limit = httpx.Response(
        429, json={"error": {"errors": [{"reason": "userRateLimitExceeded"}], "code": 429}}
    )
    try:
        with respx.mock(assert_all_called=False) as mock:
            _google(mock, [limit, limit])
            await forward_to_drive(photo["id"])
            await forward_to_drive(photo["id"])  # an hour later: still paused, no second alert
            async with session_factory()() as db:
                stored = await db.get_one(Photo, photo["id"])
                stored.drive_attempts = 9
                await db.commit()
            mock.put("https://upload.example/session").mock(return_value=httpx.Response(503))
            with pytest.raises(google_drive.DriveTransientError):
                await forward_to_drive(photo["id"])  # the 10th failure: FAILED, worker retries later
            mock.put("https://upload.example/session").mock(return_value=httpx.Response(401))
            async with session_factory()() as db:
                stored = await db.get_one(Photo, photo["id"])
                stored.drive_status, stored.drive_attempts = "waiting", 0
                await db.commit()
            await forward_to_drive(photo["id"])
            await forward_to_drive(photo["id"])  # still revoked: no second alert or email
    finally:
        settings.google_client_id, settings.google_client_secret = "", None

    alerts = (await owner.get("/api/v1/notifications")).json()["items"]
    kinds = [a["kind"] for a in alerts]
    assert kinds.count("drive_paused") == 1
    assert kinds.count("drive_failed") == 1
    # One alert per Drive account that lost access, however often its uploads are retried.
    revoked = [a["title"] for a in alerts if a["kind"] == "drive_error"]
    assert len(revoked) == len(set(revoked)) and any("a@x.com" in t for t in revoked)
    emails = [
        m for m in messaging.OUTBOX if m.subject == "Reconnect your Google Drive" and "a@x.com" in m.body
    ]
    assert len(emails) == 1
    async with session_factory()() as db:
        assert (await db.get_one(DriveConnection, first_id)).status == "error"
        stored = await db.get_one(Photo, photo["id"])
        assert stored.drive_status == "not_connected" and stored.staging_key
    assert booking["id"]


async def test_revoked_drive_hands_photos_to_the_next_drive(make_client: ClientFactory) -> None:
    """A Drive that loses access raises one alert, and its photos go on to the next Drive in order."""
    from pydantic import SecretStr

    from app.core.config import get_settings
    from app.features.media.drive import forward_to_drive
    from app.integrations import messaging

    owner = await owner_with_studio(make_client)
    _booking, folder, first_id, second_id = await _two_drives(owner, spillover=False)
    photo = await upload(owner, folder["id"], jpeg())
    settings = get_settings()
    settings.google_client_id, settings.google_client_secret = "cid", SecretStr("secret")
    try:
        with respx.mock(assert_all_called=False) as mock:
            _google(mock, [httpx.Response(401), httpx.Response(200, json={"id": "file-2"})])
            await forward_to_drive(photo["id"])
            await forward_to_drive(photo["id"])  # a late retry: already saved, nothing more happens
    finally:
        settings.google_client_id, settings.google_client_secret = "", None

    async with session_factory()() as db:
        assert (await db.get_one(DriveConnection, first_id)).status == "error"
        stored = await db.get_one(Photo, photo["id"])
        assert stored.drive_status == "done" and stored.drive_connection_id == second_id
    revoked = [
        a["title"]
        for a in (await owner.get("/api/v1/notifications")).json()["items"]
        if a["kind"] == "drive_error"
    ]
    assert len(revoked) == 1 and "a@x.com" in revoked[0]
    emails = [
        m for m in messaging.OUTBOX if m.subject == "Reconnect your Google Drive" and "a@x.com" in m.body
    ]
    assert len(emails) == 1
