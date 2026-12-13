import sqlite3

from fastapi.testclient import TestClient

from cull import server
from cull.catalog import Catalog
from cull.media import discover


def test_backup_captures_catalog_and_preflight_finds_offline_original(tmp_path, monkeypatch):
    event = tmp_path / "wedding"
    event.mkdir()
    catalog = Catalog(event)
    pid = catalog.x("INSERT INTO photos(rel, analysed, label) VALUES('missing.jpg', 5, 'pick')")
    catalog.x("INSERT INTO photo_edits(photo_id, exposure, warmth, skin) VALUES(?, 0.3, 2, 5)", (pid,))
    monkeypatch.setattr(server, "state", server.State())
    server.state.cat = catalog
    client = TestClient(server.app, headers={"X-Cull-Token": server.TOKEN})
    assert client.get("/api/export-preflight").json() == {"missing": ["missing.jpg"]}
    assert client.post("/api/catalog-backup", json={"folder": str(event)}).status_code == 422
    backup = client.post("/api/catalog-backup", json={"folder": str(tmp_path)})
    assert backup.status_code == 200
    with sqlite3.connect(backup.json()["path"]) as snapshot:
        assert snapshot.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert snapshot.execute("SELECT label FROM photos").fetchone() == ("pick",)
        assert snapshot.execute("SELECT exposure, warmth, skin FROM photo_edits").fetchone() == (0.3, 2, 5)


def test_retry_unreadable_keeps_previous_work(tmp_path, monkeypatch):
    import threading

    from PIL import Image
    from cull import analysis, pipeline
    from cull.media import discover

    monkeypatch.setenv("CULL_ENGINE", "classic")
    monkeypatch.setenv("CULL_WORKERS", "1")
    for name in ("keep.jpg", "retry.jpg"):
        Image.effect_noise((256, 192), 30).convert("RGB").save(tmp_path / name)
    catalog = Catalog(tmp_path)
    catalog.sync_sources(discover(tmp_path))
    ready = pipeline.run(catalog, pipeline.Progress(), threading.Event())
    assert ready.stage == "done" and ready.total == 2
    pid = catalog.q("SELECT id FROM photos WHERE rel='retry.jpg'")[0]["id"]
    catalog.save_error(pid, "Selected drive temporarily unavailable", analysis.VERSION)
    skipped = pipeline.run(catalog, pipeline.Progress(), threading.Event())
    assert skipped.total == 0
    retried = pipeline.run(catalog, pipeline.Progress(), threading.Event(), retry_failed=True)
    assert retried.stage == "done" and retried.total == 1
    assert catalog.q("SELECT error FROM photos WHERE id=?", (pid,))[0]["error"] is None


def test_portable_catalog_reopens_offline_and_relinks(tmp_path, monkeypatch):
    from PIL import Image

    event = tmp_path / "wedding"
    event.mkdir()
    original = event / "portrait.jpg"
    Image.new("RGB", (20, 20)).save(original)
    c = Catalog(event)
    c.sync_sources(discover(event))
    pid = c.q("SELECT id FROM photos")[0]["id"]
    c.x("UPDATE photos SET label='pick', rating=4, analysed=5 WHERE id=?", (pid,))
    Image.new("RGB", (20, 20)).save(c.cache_path(pid, "preview"))
    monkeypatch.setattr(server, "state", server.State())
    monkeypatch.setattr(server, "RECENT", tmp_path / "local" / "recent.json")
    server.state.cat = c
    client = TestClient(server.app, headers={"X-Cull-Token": server.TOKEN})
    assert client.post("/api/catalog-keep-offline").json()["local_catalog"]
    c.db.close()
    moved = event.rename(tmp_path / "moved")
    reopened = client.post("/api/open", json={"path": str(event)}).json()
    assert reopened["originals_online"] is False
    assert client.get(f"/img/{pid}/preview").status_code == 200
    assert client.post("/api/analyse", json={"profile": "balanced"}).status_code == 409
    wrong = tmp_path / "another"
    wrong.mkdir()
    (wrong / "portrait.jpg").write_bytes(b"wrong")
    assert client.post("/api/catalog-relink", json={"path": str(wrong)}).status_code == 422
    result = client.post("/api/catalog-relink", json={"path": str(moved)}).json()
    assert result["relink"]["matched"] == 1
    assert server.state.cat.q("SELECT rating FROM photos")[0]["rating"] == 4
    assert str(moved) in client.get("/api/recent").json()


def test_restore_backup_and_rescue_only_matching_people(tmp_path, monkeypatch):
    from uuid import uuid4

    event = tmp_path / "wedding"
    event.mkdir()
    c = Catalog(event)
    p = c.x("""INSERT INTO photos(rel, analysed, label, score, buckets)
               VALUES('Jaimala/lift.jpg', 5, 'reject', .3, '["blurred"]')""")
    other = c.x("INSERT INTO photos(rel, analysed, score) VALUES('Jaimala/other.jpg', 5, .9)")
    c.x("INSERT INTO faces(photo_id, person_id) VALUES(?, 77)", (p,))
    backup = c.backup_to(tmp_path)
    offline = tmp_path / "drive-offline"
    monkeypatch.setattr(server, "state", server.State())
    monkeypatch.setattr(server, "RECENT", tmp_path / "local" / "recent.json")
    client = TestClient(server.app, headers={"X-Cull-Token": server.TOKEN})
    response = client.post("/api/catalog-restore", json={"backup": str(backup), "folder": str(offline)})
    assert response.status_code == 200, response.text
    assert response.json()["originals_online"] is False
    item = str(uuid4())
    response = client.put("/api/shot-checklist", json={
        "items": [{"id": item, "title": "Lead relative during Jaimala", "function": "jaimala", "people": [77]}]})
    assert response.status_code == 200, response.text
    row = response.json()["items"][0]
    assert [match["id"] for match in row["candidates"]] == [p]
    assert "Manually rejected" in row["candidates"][0]["reasons"]
    assert other != p
    url = f"/api/shot-checklist/{item}/evidence"
    result = client.put(url, json={"photo": p})
    assert result.json()["items"][0]["proof"]["file"] == "Jaimala/lift.jpg"
    assert result.json()["items"][0]["proof"]["original_available"] is False
