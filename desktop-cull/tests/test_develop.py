import io
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from cull import develop, server
from cull.catalog import Catalog
from cull.media import discover


def test_edit_styles_and_multi_format_export_preserve_retouch_and_crop(tmp_path, monkeypatch):
    import numpy as np

    event = tmp_path / "event"
    event.mkdir()
    original = event / "frame.jpg"
    Image.new("RGB", (900, 600), (90, 90, 90)).save(original)
    original_bytes = original.read_bytes()
    catalog = Catalog(event)
    catalog.x("INSERT INTO photos(rel, analysed, label, camera) VALUES('frame.jpg', 5, 'pick', 'A')")
    pid = catalog.q("SELECT id FROM photos")[0]["id"]
    Image.new("RGB", (450, 300), (90, 90, 90)).save(catalog.cache_path(pid, "preview"))
    catalog.x("INSERT INTO faces(photo_id, box, size) VALUES(?, '[335,65,75,90]', 1)", (pid,))
    monkeypatch.setattr(server, "state", server.State())
    server.state.cat = catalog
    client = TestClient(server.app, headers={"X-Cull-Token": server.TOKEN})
    route = f"/api/develop/{pid}"

    assert client.post(route + "/style", json={"name": "Wedding", "exposure": 0.8}).status_code == 200
    assert client.post(route + "/style", json={"exposure": 0.8}).json()["examples"] == 1
    assert client.post(route + "/look", json={"name": "Wedding"}).json()["exposure"] == 0.8
    assert client.post(route + "/look", json={"name": "learned"}).json()["exposure"] > 0.45
    assert client.delete(route + "/style").json()["examples"] == 0
    assert client.put("/api/batch-edit", json={"look": "Wedding", "crop": "1:1", "face_crop": True}).status_code == 200
    options = client.get(route).json()
    assert options["defaults"]["exposure"] == 0.8
    assert develop.crop_box((900, 600), "1:1", options["faces"])[0] > 150

    face = {"box": options["faces"][0], "light": 55}
    assert client.put(route + "/recipe", json={"face_effects": [face], "edit_modes": ["retouch"]}).status_code == 200

    background = tmp_path / "model.tflite"
    background.touch()
    monkeypatch.setattr(develop, "MASK", background)

    def mask(_, rgb, background=False):
        result = np.ones(rgb.shape[:2], np.float32)
        result[:, result.shape[1] // 2:] = 0
        return result

    monkeypatch.setattr(develop.SkinRetoucher, "confidence", mask)
    assert client.put(route + "/recipe", json={"cutout": True, "face_effects": [face], "edit_modes": ["retouch"]}).status_code == 200
    for kind, extension in (("png", "png"), ("webp", "webp"), ("tiff", "tif"), ("edited", "jpg")):
        response = client.post("/api/export", json={"files": kind, "max_edge": 256, "look": "Wedding",
                                                    "crop": "1:1", "face_crop": True})
        assert response.status_code == 200
        result = response.json()
        assert not result["failed"] and result["photos"] == 1
        with Image.open(Path(result["folder"]) / f"frame.jpg-edited.{extension}") as image:
            assert image.size == (256, 256)
            assert image.mode == ("RGB" if kind == "edited" else "RGBA")
            if kind != "edited":
                assert image.getpixel((0, 10))[3] == 0
                assert image.getpixel((250, 10))[0] > 140
    assert client.put(route + "/recipe", json={"crop": "1:1", "face_crop": True}).status_code == 200
    originals = client.post("/api/export", json={"files": "jpeg"}).json()
    assert 'crs:CropLeft="0.333333"' in (Path(originals["folder"]) / "frame.xmp").read_text(encoding="utf-8")
    originals = client.post("/api/export", json={"files": "jpeg", "editor": "metadata"}).json()
    assert "crs:" not in (Path(originals["folder"]) / "frame.xmp").read_text(encoding="utf-8")
    assert original.read_bytes() == original_bytes

    asset = io.BytesIO()
    Image.new("RGB", (300, 200), (90, 10, 160)).save(asset, "PNG")
    assert client.post("/api/edit-backgrounds", content=b"broken").status_code == 422
    saved = client.post("/api/edit-backgrounds?name=Studio", content=asset.getvalue())
    assert saved.status_code == 200
    identifier = saved.json()["id"]
    response = client.post(route, json={"background_asset": identifier})
    assert response.status_code == 200
    with Image.open(io.BytesIO(response.content)) as image:
        assert image.getpixel((0, 20))[2] > 150


def test_develop_previews_and_exports_without_changing_original(tmp_path, monkeypatch):
    original = tmp_path / "portrait.jpg"
    Image.new("RGB", (1500, 1000), (95, 90, 90)).save(original)
    original_bytes = original.read_bytes()
    catalog = Catalog(tmp_path)
    catalog.sync_sources(discover(tmp_path))
    pid = catalog.q("SELECT id FROM photos")[0]["id"]
    Image.new("RGB", (300, 200), (95, 90, 90)).save(catalog.cache_path(pid, "preview"))
    monkeypatch.setattr(server.state, "cat", catalog)
    client = TestClient(server.app, headers={"X-Cull-Token": server.TOKEN})
    route = f"/api/develop/{pid}"

    assert client.get(route).json()["exposure"] > 0
    preview = client.post(route, json={"exposure": 0.4})
    assert preview.status_code == 200
    with Image.open(io.BytesIO(preview.content)) as rendered:
        assert rendered.size == (300, 200)
        assert rendered.getpixel((0, 0))[0] > 100
    full = client.post(route, params={"full_size": True}, json={"warmth": 10})
    with Image.open(io.BytesIO(full.content)) as rendered:
        assert rendered.size == (1500, 1000)
    settings = {"crop": "1:1", "contrast": 15, "saturation": -20, "spots": [[0.5, 0.5]]}
    assert client.put(f"{route}/recipe", json=settings).status_code == 200
    saved = client.get(route).json()["saved"]
    assert all(saved[key] == value for key, value in settings.items())
    cropped = client.post(route, params={"full_size": True}, json=settings)
    with Image.open(io.BytesIO(cropped.content)) as rendered:
        assert rendered.size == (1000, 1000)
    assert original.read_bytes() == original_bytes
    monkeypatch.setattr(develop, "MASK", tmp_path / "absent.tflite")
    assert client.post(route, json={"skin": 35}).status_code == 503
    assert client.post(route, json={"skin": 120}).status_code == 422


def test_finished_export_job_keeps_originals_and_reports_missing_files(tmp_path, monkeypatch):
    import time

    original = tmp_path / "keeper.jpg"
    Image.new("RGB", (800, 500), (80, 81, 82)).save(original)
    original_bytes = original.read_bytes()
    catalog = Catalog(tmp_path)
    catalog.x("INSERT INTO photos(rel, analysed, label, captured) VALUES('keeper.jpg', 5, 'pick', 1)")
    catalog.x("INSERT INTO photos(rel, analysed, label, captured) VALUES('missing.jpg', 5, 'pick', 2)")
    monkeypatch.setattr(server, "state", server.State())
    server.state.cat = catalog
    client = TestClient(server.app, headers={"X-Cull-Token": server.TOKEN})
    pid = catalog.q("SELECT id FROM photos WHERE rel='keeper.jpg'")[0]["id"]
    assert client.put(f"/api/develop/{pid}/recipe", json={"exposure": 1}).status_code == 200
    response = client.post("/api/export-job", json={"files": "edited", "auto_tone": False})
    assert response.status_code == 200
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        job = client.get("/api/export-job").json()
        if not job["running"]:
            break
        time.sleep(0.02)
    assert not job["running"] and not job["error"]
    assert (job["done"], job["total"]) == (2, 2)
    assert job["result"]["photos"] == 1
    assert "missing.jpg" in job["result"]["failed"][0]
    with Image.open(tmp_path / "Culled" / "keeper.jpg-edited.jpg") as exported:
        assert exported.size == (800, 500)
        assert 155 <= exported.getpixel((0, 0))[0] <= 165
    assert (tmp_path / "Culled" / "keeper.jpg-edited.xmp").is_file()
    from pathlib import Path

    source_export = client.post("/api/export", json={"files": "jpeg"}).json()
    sidecar = (Path(source_export["folder"]) / "keeper.xmp").read_text(encoding="utf-8")
    assert 'crs:Exposure2012="1.00"' in sidecar
    assert original.read_bytes() == original_bytes


def test_gallery_export_and_booking_link_use_the_current_event(tmp_path, monkeypatch):
    from pathlib import Path

    event = tmp_path / "wedding"
    event.mkdir()
    catalog = Catalog(event)
    for folder in ("Haldi", "Baraat"):
        dest = event / folder
        dest.mkdir()
        Image.new("RGB", (40, 30), (80, 90, 100)).save(dest / "same-name.jpg")
        catalog.x("INSERT INTO photos(rel, analysed, label) VALUES(?, 5, 'pick')", (f"{folder}/same-name.jpg",))
    monkeypatch.setattr(server, "state", server.State())
    server.state.cat = catalog
    client = TestClient(server.app, headers={"X-Cull-Token": server.TOKEN})
    booking = "61ef7679-5fe6-4a81-a36a-fc09a563ec64"
    path = f"https://app.studioslate.in/bookings/{booking}"
    assert client.put("/api/booking-link", json={"url": f"https://unrelated.test/bookings/{booking}"}).status_code == 422
    assert client.put("/api/booking-link", json={"url": path + "?tab=gallery#ignored"}).json() == {"url": path + "?tab=photos"}
    assert client.get("/api/summary").json()["booking_link"] == path + "?tab=photos"
    result = client.post("/api/export", json={"files": "gallery", "sidecars": True}).json()
    assert result["photos"] == 2 and not result["failed"]
    assert {row["name"]: row["photos"] for row in result["function_folders"]} == {"Baraat": 1, "Haldi": 1}
    for row in result["function_folders"]:
        assert [p.suffix for p in Path(row["path"]).iterdir()] == [".jpg"]
    other = tmp_path / "another-wedding"
    other.mkdir()
    server.state.cat = Catalog(other)
    server.state.export_job = {"event": str(event.resolve()), "running": False, "result": result}
    assert client.get("/api/export-job").json() == {"running": False}
    assert client.get("/api/summary").json()["booking_link"] is None


def test_desktop_delivery_resumes_and_does_not_reupload(tmp_path, monkeypatch):
    import hashlib
    import time
    from uuid import uuid4

    catalog = Catalog(tmp_path)
    jpg = tmp_path / "portrait.jpg"
    Image.new("RGB", (40, 30), (80, 90, 100)).save(jpg)
    catalog.x("INSERT INTO photos(rel, analysed, label) VALUES('portrait.jpg', 5, 'pick')")
    monkeypatch.setattr(server, "state", server.State())
    server.state.cat = catalog
    client = TestClient(server.app, headers={"X-Cull-Token": server.TOKEN})
    booking = str(uuid4())
    calls = []

    def slate(token, path, body=None, method=None):
        assert token == "local-test-connection"
        calls.append(path)
        if path.endswith("/storage"):
            assert method == "PUT" and body["local_path"]
            return {}
        if path.startswith("/bookings?"):
            return {"items": [{"id": booking, "client_name": "Example Client"}], "total": 1}
        if path.endswith("/folder"):
            return {"id": "folder"}
        signed = {"url": "https://storage.example/t", "headers": {"Content-Type": "image/webp"}}
        if path.endswith("/drive-uploads"):
            return {"already_there": [], "rejected": [], "tickets": [{
                "photo_id": "photo", "drive_upload_url": "https://drive.example/s1", "chunk_size": 16 << 20,
                "thumb": signed, "display": signed}]}
        if path.endswith("/restart"):
            assert body == {"reason": "gone"}
            return {"photo_id": "photo", "drive_upload_url": "https://drive.example/s2", "chunk_size": 16 << 20,
                    "thumb": signed, "display": signed}
        assert path.endswith("/complete")
        assert body["drive_file_id"] == "drive-file" and body["md5"] == received[0]
        assert body["has_copies"] and body["width"] == 40 and body["height"] == 30
        return {}

    drive, received = [], []

    def google(url, data, content_range):
        drive.append((url, content_range))
        size = content_range.rpartition("/")[2]
        if len(drive) == 1:
            assert content_range == f"bytes 0-{int(size) - 1}/{size}" and data.startswith(b"\xff\xd8")
            raise server.slate_web.SlateError("Interrupted", 400)  # the first run stops here
        if len(drive) == 2:
            assert url.endswith("/s1") and content_range == f"bytes */{size}" and data == b""  # where are we?
            raise server.slate_web.DriveRefused("gone", 404)  # ... that session has ended
        assert url.endswith("/s2") and content_range.startswith("bytes 0-")
        received.append(hashlib.md5(data).hexdigest())
        return "done", "drive-file"

    copies = []
    monkeypatch.setattr(server.slate_web, "api", slate)
    monkeypatch.setattr(server.slate_web, "_drive_put", google)
    monkeypatch.setattr(server.slate_web, "_put_copy", lambda signed, data: copies.append(data[:4]))

    def upload(render_first=False):
        started = client.post("/api/slate/upload", json={"booking_id": booking, "render_first": render_first})
        assert started.status_code == 200, started.text
        for _ in range(100):
            status = client.get("/api/slate/upload").json()
            if not status["running"]:
                return status
            time.sleep(0.01)
        raise AssertionError("Gallery upload did not finish")

    assert client.get("/api/slate/bookings").status_code == 401
    assert client.post("/api/slate/connection", json={"token": "local-test-connection"}).json()["total"] == 1
    assert upload(render_first=True)["error"] == "Interrupted"
    assert upload()["done"] == 1
    uploads_only = lambda: [c for c in calls if not c.endswith("/storage")]  # noqa: E731
    previous = uploads_only()
    assert upload()["done"] == 1
    assert uploads_only() == previous  # nothing re-uploaded; only where the originals sit is re-sent
    assert f"/bookings/{booking}/storage" in calls
    assert calls.count("/folders/folder/drive-uploads") == 1
    assert calls.count("/photos/photo/restart") == 1 and calls.count("/photos/photo/complete") == 1
    assert [url[-2:] for url, _ in drive] == ["s1", "s1", "s2"] and copies == [b"RIFF", b"RIFF"]
    assert booking in client.get("/api/summary").json()["booking_link"]

    def album_api(token, path, body=None):
        assert path == f"/bookings/{booking}/album"
        return {"submitted_at": "2026-12-06T12:00:00Z", "photos": [
            {"id": "photo", "filename": "1-portrait.jpg", "folder": "Slate Cull · Other photos"},
            {"id": "unmatched", "filename": "unmatched.jpg", "folder": "Other"},
        ]}

    monkeypatch.setattr(server.slate_web, "api", album_api)
    album = client.post("/api/slate/album", json={"booking_id": booking, "layout": "pair"})
    assert album.status_code == 200, album.text
    result = album.json()
    assert result["matched"] == 1 and result["missing"] == ["unmatched.jpg"]
    from pathlib import Path

    root = Path(result["folder"])
    assert (root / "Originals" / "0001-portrait.jpg").read_bytes() == jpg.read_bytes()
    with Image.open(root / "Pages" / "0001.jpg") as page:
        assert page.size == (3600, 2400) and page.info["dpi"] == (300, 300)
    assert (root / "Album proof.pdf").read_bytes().startswith(b"%PDF-")
    assert len(discover(tmp_path)) == 1
