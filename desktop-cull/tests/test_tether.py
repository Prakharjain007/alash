"""Folder-watch tethering on generated files only (no real photos)."""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cull import ingest, server, tether
from cull.media import discover
from tests.test_engine import save, scene


def folders(tmp_path: Path) -> tuple[Path, Path, Path]:
    watch, event, backup = tmp_path / "camera", tmp_path / "event", tmp_path / "backup"
    for folder in (watch, event, backup):
        folder.mkdir()
    return watch, event, backup


def watcher(watch: Path, event: Path, backup: Path | None = None, **options) -> tether.Watcher:
    return tether.Watcher(watch, event, backup, "Tethered", settle=0, battery=lambda: False, **options)


def test_partial_write_waits_until_the_file_is_finished(tmp_path, monkeypatch):
    watch, event, _ = folders(tmp_path)
    w = watcher(watch, event)
    frame = watch / "IMG_0001.JPG"
    frame.write_bytes(b"first half ")
    assert w.poll_once() == 0  # first sighting: never imported straight away
    with frame.open("ab") as handle:
        handle.write(b"second half")
    assert w.poll_once() == 0  # still growing
    monkeypatch.setattr(tether, "_locked", lambda path: True)
    assert w.poll_once() == 0  # stable size but the camera software still holds it open
    assert not (event / "Tethered" / "IMG_0001.JPG").exists()
    assert w.status().waiting == 1
    monkeypatch.setattr(tether, "_locked", lambda path: False)
    assert w.poll_once() == 1
    assert (event / "Tethered" / "IMG_0001.JPG").read_bytes() == b"first half second half"
    assert w.poll_once() == 0  # imported once
    status = w.status()
    assert (status.seen, status.waiting, status.ingested, status.failed) == (1, 0, 1, [])
    assert not list(event.rglob("*.partial"))


def test_settle_time_holds_a_file_that_was_just_written(tmp_path):
    watch, event, _ = folders(tmp_path)
    now = [time.time()]
    w = tether.Watcher(watch, event, None, "Tethered", settle=30, clock=lambda: now[0], battery=lambda: False)
    (watch / "IMG_0002.JPG").write_bytes(b"photo")
    assert (w.poll_once(), w.poll_once()) == (0, 0)
    now[0] += 31
    assert w.poll_once() == 1


def test_backup_copy_is_verified_and_recorded(tmp_path):
    watch, event, backup = folders(tmp_path)
    (watch / "IMG_0003.JPG").write_bytes(b"backup me")
    w = watcher(watch, event, backup)
    w.poll_once()
    assert w.poll_once() == 1
    digest = ingest._hash(watch / "IMG_0003.JPG")
    for base in (event, backup):
        root = base / "Tethered"
        assert ingest._hash(root / "IMG_0003.JPG") == digest
        manifest = json.loads((root / "import-manifest.json").read_text(encoding="utf-8"))
        assert manifest["files"] == [{"file": "IMG_0003.JPG", "blake2b": digest, "size": 9}]
    status = w.status()
    assert (status.ingested, status.backed_up) == (1, 1)
    assert (watch / "IMG_0003.JPG").read_bytes() == b"backup me"  # the camera folder is only read


def test_restart_resumes_without_importing_again(tmp_path, monkeypatch):
    watch, event, backup = folders(tmp_path)
    for n in range(3):
        (watch / f"IMG_{n:04}.JPG").write_bytes(f"photo {n}".encode())
    first = watcher(watch, event, backup)
    first.poll_once()
    assert first.poll_once() == 3

    def no_copy(*args, **kwargs):
        raise AssertionError("an imported file was copied again")

    monkeypatch.setattr(ingest, "copy_one", no_copy)
    again = watcher(watch, event, backup)  # the app restarted
    assert (again.poll_once(), again.poll_once(), again.poll_once()) == (0, 0, 0)
    status = again.status()
    assert (status.seen, status.ingested, status.backed_up, status.failed) == (3, 3, 3, [])
    monkeypatch.undo()

    (watch / "IMG_0009.JPG").write_bytes(b"new after restart")
    again.poll_once()
    assert again.poll_once() == 1
    assert again.status().ingested == 4
    assert sorted(p.name for p in (event / "Tethered").glob("*.JPG")) == [
        "IMG_0000.JPG", "IMG_0001.JPG", "IMG_0002.JPG", "IMG_0009.JPG"]


def test_restart_without_manifest_falls_back_to_the_checksum(tmp_path):
    watch, event, _ = folders(tmp_path)
    (watch / "IMG_0001.JPG").write_bytes(b"same content")
    first = watcher(watch, event)
    first.poll_once()
    first.poll_once()
    (event / "Tethered" / "import-manifest.json").unlink()
    again = watcher(watch, event)
    again.poll_once()
    again.poll_once()  # same path and same BLAKE2b: recorded, nothing duplicated
    assert again.status().failed == []
    assert [p.name for p in (event / "Tethered").iterdir()] == ["IMG_0001.JPG", "import-manifest.json"]
    manifest = json.loads((event / "Tethered" / "import-manifest.json").read_text(encoding="utf-8"))
    assert [entry["file"] for entry in manifest["files"]] == ["IMG_0001.JPG"]


def test_raw_and_jpeg_land_together_and_stay_paired(tmp_path):
    watch, event, _ = folders(tmp_path)
    (watch / "100CANON").mkdir()
    raw, jpeg = watch / "100CANON" / "IMG_0042.CR3", watch / "100CANON" / "IMG_0042.JPG"
    raw.write_bytes(b"raw data")
    w = watcher(watch, event)
    w.poll_once()
    jpeg.write_bytes(b"jpeg half")  # the camera writes the JPEG after the RAW
    assert w.poll_once() == 0  # the finished RAW waits for its JPEG
    assert not (event / "Tethered" / "100CANON" / "IMG_0042.CR3").exists()
    assert w.poll_once() == 2
    sources = discover(event)
    assert [(s.path.name, s.raw.name if s.raw else None) for s in sources] == [("IMG_0042.JPG", "IMG_0042.CR3")]


def test_changed_file_with_the_same_name_is_reported_not_overwritten(tmp_path):
    watch, event, _ = folders(tmp_path)
    frame = watch / "IMG_0001.JPG"
    frame.write_bytes(b"original")
    w = watcher(watch, event)
    w.poll_once()
    w.poll_once()
    frame.write_bytes(b"camera counter reset")
    w.poll_once()
    assert w.poll_once() == 0
    assert "A different file already exists" in w.status().failed[-1]
    assert (event / "Tethered" / "IMG_0001.JPG").read_bytes() == b"original"
    w.poll_once()
    assert len(w.status().failed) == 1  # not retried until the file changes again


def test_watch_folder_must_be_outside_the_event_and_backup(tmp_path):
    watch, event, backup = folders(tmp_path)
    with pytest.raises(ValueError):
        tether.Watcher(event / "camera", event, None, "Tethered")
    with pytest.raises(ValueError):
        tether.Watcher(watch, event, watch / "backup", "Tethered")
    with pytest.raises(ValueError):
        tether.Watcher(watch, event, backup, "../escape")


def test_analysis_is_requested_retried_and_throttled(tmp_path):
    watch, event, _ = folders(tmp_path)
    answers, calls = [False, True, True], []

    def on_new() -> bool:
        calls.append(1)
        return answers[len(calls) - 1]

    w = watcher(watch, event, on_new=on_new)
    (watch / "a.jpg").write_bytes(b"a")
    w.poll_once()
    w.poll_once()
    assert len(calls) == 1  # analyser busy: asked again on the next check
    w.poll_once()
    assert len(calls) == 2
    (watch / "b.jpg").write_bytes(b"b")
    w.poll_once()
    w.poll_once()
    assert len(calls) == 2  # within the plugged-in gap since the last pass
    w.flush_analysis()
    assert len(calls) == 3


def test_battery_slows_polling_and_analysis():
    assert tether.BATTERY_POLL > tether.PLUGGED_POLL
    assert tether.BATTERY_ANALYSE > tether.PLUGGED_ANALYSE


def wait_for(client: TestClient, h: dict, check, seconds: float = 240) -> dict:
    deadline = time.time() + seconds
    while time.time() < deadline:
        status = client.get("/api/tether", headers=h).json()
        if check(status):
            return status
        time.sleep(0.25)
    raise AssertionError(f"tether status never matched: {status}")


def test_server_watch_imports_scores_and_resumes(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "RECENT", tmp_path / "recent.json")
    monkeypatch.setattr(tether, "PLUGGED_POLL", 0.2)
    monkeypatch.setattr(tether, "BATTERY_POLL", 0.2)
    watch, event, backup = folders(tmp_path)
    when = datetime(2026, 12, 5, 10, 0, 0)
    for n in range(2):
        save(scene(n), watch / f"IMG_{n:04}.JPG", when.replace(second=n * 5), "Body A", "111")
    client = TestClient(server.app)
    h = {"X-Cull-Token": server.TOKEN}
    try:
        assert client.post("/api/open", json={"path": str(event)}, headers=h).status_code == 200
        inside = client.post("/api/tether", json={"watch": str(event / "x")}, headers=h)
        assert inside.status_code == 404
        started = client.post("/api/tether", json={"watch": str(watch), "backup": str(backup),
                                                   "subfolder": "Tethered"}, headers=h)
        assert started.status_code == 200 and started.json()["running"]
        status = wait_for(client, h, lambda s: s["scored"] == 2 and not s["analysing"])
        assert (status["seen"], status["ingested"], status["backed_up"], status["photos"]) == (2, 2, 2, 2)
        assert status["suggestions"] and all(s["rel"].startswith("Tethered/") for s in status["suggestions"])

        # Closing and reopening the event (as after an app restart) resumes the watch without re-importing.
        assert client.post("/api/open", json={"path": str(event)}, headers=h).status_code == 200
        resumed = wait_for(client, h, lambda s: s["running"] and s["seen"] == 2, 30)
        assert (resumed["ingested"], resumed["backed_up"], resumed["failed"]) == (2, 2, [])
        stopped = client.delete("/api/tether", headers=h).json()
        assert not stopped["running"] and stopped["watch"] == str(watch.resolve())
        client.post("/api/open", json={"path": str(event)}, headers=h)
        assert not client.get("/api/tether", headers=h).json()["running"]  # a stopped watch stays stopped
        assert len(list((event / "Tethered").glob("*.JPG"))) == 2
    finally:
        server._stop_tether(save=False)
