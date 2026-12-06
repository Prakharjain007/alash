import io

from fastapi.testclient import TestClient
from PIL import Image

from cull import develop, server
from cull.catalog import Catalog
from cull.media import discover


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
