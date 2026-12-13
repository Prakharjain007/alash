"""Test the compiled app's loopback workflow with an entirely synthetic event."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from PIL import Image


def verify(executable: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="cull-smoke-") as tmp:
        root = Path(tmp)
        event = root / "event"
        event.mkdir()
        source = event / "synthetic.jpg"
        Image.effect_noise((400, 300), 45).convert("RGB").save(source)
        digest = hashlib.sha256(source.read_bytes()).digest()

        token = secrets.token_urlsafe(24)
        with (root / "server.log").open("wb") as log:
            server = subprocess.Popen([str(executable.resolve()), str(event)], stdout=log, stderr=log,
                                      env={**os.environ, "HOME": tmp, "USERPROFILE": tmp,
                                           "CULL_NO_BROWSER": "1", "CULL_PORT": "0",
                                           "CULL_TOKEN": token, "CULL_WORKERS": "1"})
            try:
                exercise(root, server, token, event, source, digest)
            finally:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


def exercise(root, server, token, event, source, digest):
    deadline = time.monotonic() + 60
    address = None
    while time.monotonic() < deadline and server.poll() is None:
        match = re.search(rb"http://127\.0\.0\.1:(\d+)/", (root / "server.log").read_bytes())
        if match:
            address = f"http://127.0.0.1:{match[1].decode('ascii')}"
            try:
                with urlopen(address, timeout=2) as response:
                    assert b"Studio Slate Cull" in response.read()
                break
            except OSError:
                pass
        time.sleep(0.25)
    else:
        raise RuntimeError("The packaged Cull server failed to start.")

    def api(path, data=None, *, authenticated=True, method=None):
        payload = json.dumps(data).encode() if data is not None else None
        headers = {"Content-Type": "application/json"}
        if authenticated:
            headers["X-Cull-Token"] = token
        with urlopen(Request(address + path, data=payload, headers=headers, method=method), timeout=15) as result:
            return json.load(result)

    try:
        api("/api/summary", authenticated=False)
    except HTTPError as exc:
        assert exc.code == 403
    else:
        raise AssertionError("The local API accepted an unauthenticated request.")

    assert api("/api/summary")["photos"] == 1
    assert api("/api/final-selection", {"limit": 1, "populate": True})["final_limit"] == 1
    api("/api/analyse", {"profile": "balanced"})
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        progress = api("/api/progress")
        if not progress["running"]:
            assert progress["stage"] == "done", progress
            break
        time.sleep(0.25)
    else:
        raise RuntimeError("The packaged worker did not finish analysis.")
    photos = api("/api/photos?bucket=all")
    assert len(photos) == 1
    selection = api("/api/photos?bucket=final")
    assert [photo["id"] for photo in selection] == [photos[0]["id"]]
    endpoint = f"/api/final-selection/{photos[0]['id']}"
    assert api(endpoint, {"selected": False})["final_count"] == 0
    assert len(api("/api/photos?bucket=all")) == 1
    assert api(endpoint, {"selected": True})["final_count"] == 1
    result = api("/api/export", {"files": "jpeg", "sidecars": False, "use_ai": True})
    assert result["photos"] == 1 and not result["failed"], result
    assert hashlib.sha256((Path(result["folder"]) / source.name).read_bytes()).digest() == digest
    assert hashlib.sha256(source.read_bytes()).digest() == digest
    assert api("/api/undo", {})["undone"] == "export"
    assert source.is_file() and not (event / "Culled" / source.name).exists()
    assert api("/api/export-preflight")["missing"] == []
    assert api(f"/api/develop/{photos[0]['id']}/recipe", {"exposure": .3, "skin": 10}, method="PUT")["saved"]
    snapshot = Path(api("/api/catalog-backup", {"folder": str(root)})["path"])
    assert snapshot.is_file()
    api("/api/export-job", {"files": "edited", "skin": 10})
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        job = api("/api/export-job")
        if not job["running"]:
            assert not job["error"] and not job["result"]["failed"], job
            assert job["result"]["photos"] == 1
            with Image.open(Path(job["result"]["folder"]) / "synthetic.jpg-edited.jpg") as rendered:
                assert rendered.size == (400, 300)
            break
        time.sleep(.25)
    else:
        raise RuntimeError("The packaged edit and retouch export did not finish.")
    assert "Warm Ceremony" in api("/api/edit-styles")["built_in"]
    for kind, suffix, decoder in (("tiff", "tif", "TIFF"), ("webp", "webp", "WEBP"), ("png", "png", "PNG")):
        result = api("/api/export", {"files": kind, "max_edge": 256})
        assert result["photos"] == 1 and not result["failed"], result
        with Image.open(Path(result["folder"]) / ("synthetic.jpg-edited." + suffix)) as rendered:
            assert rendered.size == (256, 192) and rendered.format == decoder
    update = api("/api/updates")
    assert not update["enabled"] or update["current"]
    assert hashlib.sha256(source.read_bytes()).digest() == digest
    booking = "https://app.studioslate.in/bookings/61ef7679-5fe6-4a81-a36a-fc09a563ec64"
    assert api("/api/booking-link", {"url": booking}, method="PUT")["url"] == booking + "?tab=photos"
    assert api("/api/summary")["booking_link"] == booking + "?tab=photos"
    gallery = api("/api/export", {"files": "gallery", "sidecars": True})
    assert gallery["photos"] == 1 and not gallery["failed"], gallery
    folders = gallery["function_folders"]
    assert [(folder["name"], folder["photos"]) for folder in folders] == [("Other photos", 1)]
    assert [path.suffix for path in Path(folders[0]["path"]).iterdir()] == [".jpg"]
    assert hashlib.sha256(source.read_bytes()).digest() == digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    verify(parser.parse_args().executable)
    print("Packaged Cull passed analysis, review, backup, JPEG/TIFF/WebP/PNG export, and booking handoff checks.")
