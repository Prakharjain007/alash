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

    def api(path, data=None, *, authenticated=True):
        payload = json.dumps(data).encode() if data is not None else None
        headers = {"Content-Type": "application/json"}
        if authenticated:
            headers["X-Cull-Token"] = token
        with urlopen(Request(address + path, data=payload, headers=headers), timeout=15) as result:
            return json.load(result)

    try:
        api("/api/summary", authenticated=False)
    except HTTPError as exc:
        assert exc.code == 403
    else:
        raise AssertionError("The local API accepted an unauthenticated request.")

    assert api("/api/summary")["photos"] == 1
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
    photos = api("/api/photos")
    assert len(photos) == 1
    api("/api/decide", {"ids": [photos[0]["id"]], "label": "pick"})
    result = api("/api/export", {"files": "jpeg", "sidecars": False})
    assert result["photos"] == 1 and not result["failed"], result
    assert hashlib.sha256((Path(result["folder"]) / source.name).read_bytes()).digest() == digest
    assert hashlib.sha256(source.read_bytes()).digest() == digest
    assert api("/api/undo", {})["undone"] == "export"
    assert source.is_file() and not (event / "Culled" / source.name).exists()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    verify(parser.parse_args().executable)
    print("Packaged Cull opened, analysed, reviewed, exported and undid a synthetic event.")
