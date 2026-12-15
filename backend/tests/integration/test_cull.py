import hashlib
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

from tests.conftest import ClientFactory
from tests.fake_google import google
from tests.helpers import booking_payload, create_client_record, owner_with_studio
from tests.integration.test_faces import RED, quad
from tests.integration.test_media import connect_drive


async def test_desktop_booking_upload_and_guest_visibility(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    booking = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()
    order = booking["id"]
    base = "/api/v1/cull"
    desktop = await make_client()
    assert (await desktop.get(f"{base}/bookings")).status_code == 401
    assert (await owner.post(f"{base}/connection", headers={"X-CSRF-Token": "bad"})).status_code == 403
    grant = await owner.post(f"{base}/connection")
    assert grant.headers["cache-control"] == "no-store"
    desktop.headers["Authorization"] = f"Bearer {grant.json()['token']}"
    listings = (await desktop.get(f"{base}/bookings", params={"q": booking["title"]})).json()["items"]
    assert len(listings) == 1 and listings[0]["id"] == order
    assert set(listings[0]) == {"id", "title", "number", "client_name", "first_date"}
    assert (await desktop.get("/api/v1/bookings")).status_code == 401
    other = await owner_with_studio(make_client, email="another-cull@example.com")
    other_order = (
        await other.post("/api/v1/bookings", json=booking_payload(await create_client_record(other)))
    ).json()["id"]
    assert (
        await desktop.post(f"{base}/bookings/{other_order}/folder", json={"name": "Haldi"})
    ).status_code == 404

    gallery = (
        await owner.patch(
            f"/api/v1/galleries/orders/{order}", json={"published": True, "pin": "135724", "ai_enabled": True}
        )
    ).json()
    destination = f"{base}/bookings/{order}/folder"
    folder = (await desktop.post(destination, json={"name": "Haldi"})).json()["id"]
    assert (await desktop.post(destination, json={"name": "Haldi"})).json()["id"] == folder
    folders = (await owner.get(f"/api/v1/media/orders/{order}/folders")).json()
    public = next(f for f in folders if not f["hidden"])
    private = next(f for f in folders if f["id"] == folder)
    assert private["hidden"] and private["name"] == "Slate Cull · Haldi"
    data = quad(RED)
    payload = {"files": [{"filename": "portrait.jpg", "content_type": "image/jpeg", "size_bytes": len(data)}]}
    # Releases before Drive uploads are told to update; nothing is staged in R2 any more.
    retired = await desktop.post(f"{base}/folders/{folder}/uploads", json=payload)
    assert (retired.status_code, retired.json()["error"]["code"]) == (409, "cull_update_required")
    assert (await desktop.post(f"{base}/folders/{folder}/drive-uploads", json=payload)).status_code == 409
    await connect_drive(owner)
    uploads = f"{base}/folders/{folder}/drive-uploads"
    assert (
        await desktop.post(f"{base}/folders/{public['id']}/drive-uploads", json=payload)
    ).status_code == 409
    response = await desktop.post(uploads, json=payload)
    assert response.status_code == 200, response.text
    ticket = response.json()["tickets"][0]
    photo_id = ticket["photo_id"]
    assert ticket["chunk_size"] == 16 * 1024 * 1024 and ticket["drive_upload_url"]
    # Google stops taking the file (its session ended): a fresh session, then the whole file.
    restarted = await desktop.post(f"{base}/photos/{photo_id}/restart", json={"reason": "gone"})
    assert restarted.status_code == 200, restarted.text
    url = restarted.json()["drive_upload_url"]
    assert url != ticket["drive_upload_url"]
    # A dropped connection after the first half: Google says how much arrived; Slate Cull sends the rest.
    half = len(data) // 2
    assert google().put(url, data, end=half).status_code == 308
    asked = google().status(url, len(data))
    assert asked.status_code == 308 and asked.headers["Range"] == f"bytes=0-{half - 1}"
    sent = google().put(url, data, start=half)
    assert sent.status_code == 200
    file_id = sent.json()["id"]
    md5 = hashlib.md5(data).hexdigest()  # noqa: S324 - what Drive reports
    wrong = await desktop.post(
        f"{base}/photos/{photo_id}/complete", json={"drive_file_id": file_id, "md5": "0" * 32}
    )
    assert (wrong.status_code, wrong.json()["error"]["code"]) == (422, "upload_corrupt")
    assert google().originals() == []  # the damaged copy is deleted
    url = (await desktop.post(f"{base}/photos/{photo_id}/restart", json={"reason": "corrupt"})).json()[
        "drive_upload_url"
    ]
    file_id = google().send(url, data)
    done = {"drive_file_id": file_id, "md5": md5}
    complete = await desktop.post(f"{base}/photos/{photo_id}/complete", json=done)
    assert complete.status_code == 200, complete.text
    assert complete.json()["status"] == "ready"
    assert (await desktop.post(f"{base}/photos/{photo_id}/complete", json=done)).status_code == 200
    [original] = google().originals()
    assert original.data == data and google().files[original.parents[0]].name == "Slate Cull · Haldi"
    again = (await desktop.post(uploads, json=payload)).json()
    assert again["tickets"] == [] and again["already_there"] == ["portrait.jpg"]
    delivery = f"{base}/bookings/{order}/delivery-status"
    assert (await desktop.post(delivery, json={"ids": [photo_id]})).json()[0]["status"] == "hidden"

    guest = await make_client()
    guest_path = f"/api/v1/guest/{gallery['guest_code']}"
    assert (await guest.post(f"{guest_path}/consent", json={"accept": True})).status_code == 204

    async def found() -> int:
        match = await guest.post(
            f"{guest_path}/match",
            data={"liveness": "passed"},
            files={"selfie_front": ("selfie.jpg", data, "image/jpeg")},
        )
        assert match.status_code == 200, match.text
        return int(match.json()["found"])

    assert await found() == 0
    couple = await make_client()
    gallery_path = f"/api/v1/g/{gallery['code']}"
    selector = parse_qs(urlparse(gallery["selectors"][0]["link"]).query)["s"][0]
    assert (
        await couple.post(f"{gallery_path}/access", json={"pin": "135724", "selector_token": selector})
    ).status_code == 204
    assert (await couple.get(f"{gallery_path}/folders/{folder}/photos")).status_code == 404
    visibility = f"/api/v1/media/folders/{folder}"
    handoff = f"{base}/studio/{order}/handoff"
    state = (await owner.get(handoff)).json()
    assert (state["waiting"], state["processing"], state["added"]) == (1, 0, 0)
    assert state["folders"][0] | {"id": None} == {
        "id": None,
        "name": "Haldi",
        "hidden": True,
        "photos": 1,
        "ready": 1,
        "processing": 0,
        "failed": 0,
    }
    assert (await desktop.get(handoff)).status_code == 401
    assert (await other.get(f"{base}/studio/{order}/handoff")).status_code == 404
    assert (await other.post(f"{base}/studio/{order}/handoff/publish")).status_code == 404
    published = (await owner.post(f"{handoff}/publish")).json()
    assert (published["waiting"], published["added"]) == (0, 1)
    assert not published["folders"][0]["hidden"]
    assert (await owner.post(f"{handoff}/publish")).json() == published
    assert (await desktop.post(delivery, json={"ids": [photo_id]})).json()[0]["status"] == "published"
    assert await found() == 1
    assert (await guest.get(f"{guest_path}/photos")).json()["yours"][0]["id"] == photo_id
    page = (await couple.get(f"{gallery_path}/folders/{folder}/photos")).json()
    assert [item["id"] for item in page["items"]] == [photo_id]
    selected = await couple.put(f"{gallery_path}/picks/{photo_id}", json={"mark": "selected"})
    assert selected.status_code == 200 and selected.json()["picked"] == 1
    album = f"{base}/bookings/{order}/album"
    assert (await desktop.get(album)).json() == {"submitted_at": None, "photos": []}
    assert (await couple.post(f"{gallery_path}/submit")).json()["submitted"]
    submitted = (await desktop.get(album)).json()
    assert submitted["submitted_at"]
    assert submitted["photos"] == [
        {"id": photo_id, "filename": "portrait.jpg", "folder": "Slate Cull · Haldi"}
    ]
    assert (await desktop.get(f"{base}/bookings/{other_order}/album")).status_code == 404
    stats = (await owner.get(f"/api/v1/galleries/orders/{order}")).json()["guest_search"]
    assert stats == {"photos_indexed": 1, "guests_searched": 1, "guests_matched": 1}
    assert (await owner.patch(visibility, json={"hidden": True})).status_code == 204
    assert (await guest.get(f"{guest_path}/photos")).json()["yours"] == []
    stats = (await owner.get(f"/api/v1/galleries/orders/{order}")).json()["guest_search"]
    assert stats == {"photos_indexed": 0, "guests_searched": 1, "guests_matched": 0}
    assert (await owner.post("/api/v1/auth/logout")).status_code == 204
    assert (await desktop.get(f"{base}/bookings")).status_code == 401


async def test_booking_storage_hand_entered_and_reported_by_cull(make_client: ClientFactory) -> None:
    owner = await owner_with_studio(make_client)
    order = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()["id"]
    url = f"/api/v1/bookings/{order}/storage"
    empty = (await owner.get(url)).json()
    assert empty == {"drives": [], "disk": None, "local_path": None}  # no Drive connected yet

    desktop = await make_client()
    desktop.headers["Authorization"] = (
        f"Bearer {(await owner.post('/api/v1/cull/connection')).json()['token']}"
    )
    reported = await desktop.put(
        f"/api/v1/cull/bookings/{order}/storage", json={"disk": "WD_4TB", "local_path": r"E:\\2027\\Nisha"}
    )
    assert reported.status_code == 200 and reported.json()["disk"] == "WD_4TB"

    # The studio's own name for the disk wins; the cull app only fills it while it's empty.
    named = (await owner.patch(url, json={"disk": "Disk 07, shelf B"})).json()
    assert named["disk"] == "Disk 07, shelf B" and named["local_path"] == r"E:\\2027\\Nisha"
    again = (
        await desktop.put(
            f"/api/v1/cull/bookings/{order}/storage", json={"disk": "WD_4TB", "local_path": r"F:\\N"}
        )
    ).json()
    assert again["disk"] == "Disk 07, shelf B" and again["local_path"] == r"F:\\N"
    assert (await owner.patch(url, json={"disk": ""})).json()["disk"] is None
    assert (await owner.patch(url, json={"disk": "x" * 121})).status_code == 422

    other = await owner_with_studio(make_client, email="storage-other@example.com")
    assert (await other.get(url)).status_code == 404
    assert (await other.patch(url, json={"disk": "Mine"})).status_code == 404


async def test_couple_shot_checklist_confirms_without_exposing_studio_fields(
    make_client: ClientFactory,
) -> None:
    owner = await owner_with_studio(make_client)
    order = (
        await owner.post("/api/v1/bookings", json=booking_payload(await create_client_record(owner)))
    ).json()["id"]
    shot = str(uuid4())
    route = f"/api/v1/cull/studio/{order}/checklist"
    item = {"id": shot, "title": "Jaimala lift", "function": "jaimala", "crew": "Studio operator"}
    initial = await owner.post(route, json={"revision": 0, "items": [item]})
    assert initial.status_code == 200, initial.text
    assert (await owner.post(route, json={"revision": 0, "items": [item]})).status_code == 409
    issued = await owner.post(route + "-link")
    assert issued.status_code == 200, issued.text
    token = issued.json()["token"]
    couple = await make_client()
    public = "/api/v1/cull/client-checklist"
    read = await couple.post(public, json={"token": token})
    assert read.headers["cache-control"] == "no-store"
    assert read.json()["items"] == [
        {"id": shot, "title": "Jaimala lift", "function": "jaimala", "confirmed": False}
    ]
    approved = await couple.post(
        public, json={"token": token, "revision": read.json()["revision"], "confirmed": [shot]}
    )
    assert approved.status_code == 200, approved.text
    assert (await owner.get(route)).json()["items"][0]["confirmed_by_couple"]
    assert (await owner.post(route + "-link")).status_code == 200
    assert (await couple.post(public, json={"token": token})).status_code == 401
