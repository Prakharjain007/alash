import sqlite3

from fastapi.testclient import TestClient

from cull import server
from cull.catalog import Catalog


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
