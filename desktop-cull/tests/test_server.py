"""The review server: token guard, opening an event, analysis, decisions, export (generated images)."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cull import server
from tests.test_engine import event  # noqa: F401  (fixture)


def wait(client: TestClient, headers: dict) -> dict:
    for _ in range(600):
        p = client.get("/api/progress", headers=headers).json()
        if not p["running"]:
            return p
        time.sleep(0.2)
    raise AssertionError("analysis didn't finish")


def test_review_flow(event: Path, tmp_path: Path, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setattr(server, "RECENT", tmp_path / "recent.json")  # keep the real recent list clean
    client = TestClient(server.app)
    h = {"X-Cull-Token": server.TOKEN}
    assert client.get("/api/recent").status_code == 403  # no token
    assert client.get("/api/recent", headers={"X-Cull-Token": "nope"}).status_code == 403
    assert client.get("/").status_code == 200  # the page itself is public; data is not
    opened = client.post("/api/open", json={"path": str(event)}, headers=h)
    assert opened.status_code == 200 and opened.json()["photos"] == 22
    assert client.post("/api/analyse", json={"profile": "balanced"}, headers=h).status_code == 200
    p = wait(client, h)
    assert p["stage"] == "done", p
    summary = client.get("/api/summary", headers=h).json()
    assert summary["analysed"] == 21 and summary["errors"] == 1 and summary["counts"]["ai_pick"] >= 1
    picks = client.get("/api/photos", params={"bucket": "ai_pick"}, headers=h).json()
    first = picks[0]
    thumb = client.get(f"/img/{first['id']}/thumb", params={"t": server.TOKEN})
    assert thumb.headers["content-type"] == "image/jpeg"
    assert thumb.headers["cache-control"] == "private, max-age=3600"  # browsing never refetches thumbnails
    assert client.get("/api/summary", headers=h).headers["cache-control"] == "no-store"
    assert client.get(f"/img/{first['id']}/thumb").status_code == 403
    detail = client.get(f"/api/photo/{first['id']}", headers=h).json()
    assert first["id"] in detail["burst"] and len(detail["moment"]) >= len(detail["burst"])
    listed = {row["id"]: row["time"] for row in client.get("/api/photos", headers=h).json()}
    from cull import timeline

    corrected = timeline.corrected_times(server.state.cat)
    assert all(listed[pid] == pytest.approx(at) for pid, at in corrected.items())
    r = client.post(f"/api/accept-burst/{first['id']}", headers=h).json()
    assert first["id"] in r["picked"] and r["rejected"] == []
    assert client.post("/api/decide", json={"ids": [first["id"]], "rating": 5, "color": "green", "label": "keep"},
                       headers=h).status_code == 200
    mine = client.get("/api/photos", params={"bucket": "my_pick"}, headers=h).json()
    assert any(m["id"] == first["id"] and m["rating"] == 5 for m in mine)
    undone = client.post("/api/undo", headers=h).json()
    assert undone["undone"] == "decide" and undone["photos"] == [first["id"]]
    ex =client.post("/api/export", json={"files": "jpeg"}, headers=h).json()
    assert ex["photos"] == len(r["picked"]) and not ex["failed"]
    assert client.post("/api/undo", headers=h).json()["undone"] == "export"
    chapters = client.get("/api/chapters", headers=h).json()
    assert client.put(f"/api/chapters/{chapters[0]['id']}", json={"name": "Haldi"}, headers=h).status_code == 200
    story = client.post("/api/highlights", json={"count": 5}, headers=h).json()["ids"]
    assert story
    hx = client.post("/api/highlights/export", json={"ids": story, "per_chapter": True}, headers=h).json()
    assert (Path(hx["folder"]) / "Haldi").is_dir()
    assert client.post("/api/rescore", json={"profile": "aggressive"}, headers=h).json()["profile"] == "aggressive"
    cams = client.get("/api/cameras", headers=h).json()
    assert len(cams) == 2

def test_folder_picker_uses_packaged_launcher(monkeypatch) -> None:
    from subprocess import CompletedProcess

    client = TestClient(server.app)
    monkeypatch.setattr(server.sys, "frozen", True, raising=False)
    commands = []

    def run(command, **options):
        commands.append(command)
        assert options["check"] and options["encoding"] == "utf-8"
        return CompletedProcess(command, 0, stdout="C:/W01\n")

    monkeypatch.setattr(server.subprocess, "run", run)
    result = client.post("/api/pick-folder", headers={"X-Cull-Token": server.TOKEN})
    assert result.status_code == 200 and result.json() == {"path": "C:/W01"}
    assert commands == [[server.sys.executable, "--pick-folder"]]
