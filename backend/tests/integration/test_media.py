import io
import re

import httpx
import respx
from PIL import Image
from sqlalchemy import select

from app.core import crypto
from app.database.session import session_factory
from app.features.media.drive import requeue_waiting
from app.features.media.models import DriveConnection, Photo
from tests.conftest import Api, ClientFactory
from tests.helpers import add_member, booking_payload, create_client_record, owner_with_studio


def jpeg(width: int = 1200, height: int = 800, color: str = "orange") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), color).save(out, "JPEG")
    return out.getvalue()


async def upload(client: Api, folder_id: str, data: bytes, name: str = "IMG_0001.jpg") -> dict:  # type: ignore[type-arg]
    batch = (
        await client.post(
            f"/api/v1/media/folders/{folder_id}/uploads",
            json={"files": [{"filename": name, "size_bytes": len(data), "content_type": "image/jpeg"}]},
        )
    ).json()
    ticket = batch["tickets"][0]
    put = await client.put(
        ticket["upload_url"].replace("http://testserver", ""),
        content=data,
        headers=ticket["headers"],
    )
    assert put.status_code == 204, put.text
    done = await client.post(f"/api/v1/media/photos/{ticket['photo_id']}/complete")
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
    batch = (
        await owner.post(
            f"/api/v1/media/folders/{folder['id']}/uploads",
            json={"files": [{"filename": "x.jpg", "size_bytes": len(data), "content_type": "image/jpeg"}]},
        )
    ).json()
    ticket = batch["tickets"][0]
    await owner.put(
        ticket["upload_url"].replace("http://testserver", ""),
        content=data,
        headers=ticket["headers"],
    )
    assert (await owner.post(f"/api/v1/media/photos/{ticket['photo_id']}/complete")).status_code == 422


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
