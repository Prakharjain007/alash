"""Slate Cull's Google Drive resumable upload, through real HTTP against a small local stand-in for
Google's session endpoint (308 Resume Incomplete with Range, `bytes */size` status checks)."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from cull import slate_web

KIB = 1024


class FakeSession(BaseHTTPRequestHandler):
    received = bytearray()
    size = 0
    fail_next = []  # (status, reason) answers to give before taking any bytes
    drop_call = 0  # answer this PUT (1-based) with a bare 503, as a dropped connection would
    calls = 0
    ranges = []

    def log_message(self, *args):
        pass

    def _answer(self, status, body=b"", headers=None):
        self.send_response(status)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_PUT(self):
        cls = type(self)
        data = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        rng = self.headers["Content-Range"]
        cls.ranges.append(rng)
        cls.calls += 1
        assert self.headers["Content-Type"] == "image/jpeg"
        if cls.calls == cls.drop_call:
            return self._answer(503)
        if cls.fail_next:
            status, reason = cls.fail_next.pop(0)
            body = json.dumps({"error": {"errors": [{"reason": reason}]}}).encode() if reason else b""
            return self._answer(status, body)
        if not rng.startswith("bytes */"):
            start = int(rng.split()[1].split("-")[0])
            assert start == len(cls.received), "a chunk must start where Google's bytes end"
            cls.received += data
        if len(cls.received) < cls.size:
            have = {"Range": f"bytes=0-{len(cls.received) - 1}"} if cls.received else {}
            return self._answer(308, headers=have)
        return self._answer(200, json.dumps({"id": "drive-file-1"}).encode())


@pytest.fixture
def google(monkeypatch):
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeSession)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(slate_web, "ORIGIN", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(slate_web.time, "sleep", lambda seconds: None)
    FakeSession.received, FakeSession.fail_next, FakeSession.ranges = bytearray(), [], []
    FakeSession.calls = FakeSession.drop_call = 0
    yield f"http://127.0.0.1:{server.server_port}/upload/session-1"
    server.shutdown()


def photo_of(tmp_path, size):
    photo = tmp_path / "portrait.jpg"
    photo.write_bytes((b"\xff\xd8" + bytes(range(254))) * (size // 256))
    FakeSession.size = photo.stat().st_size
    return photo


def test_chunks_resume_after_a_drop_and_name_the_file(tmp_path, google):
    photo = photo_of(tmp_path, 2600 * KIB)  # just over ten 256 KiB chunks
    FakeSession.drop_call = 3  # the third chunk is lost: ask Google where things stand, then carry on
    assert slate_web.send_to_drive(photo, google, 256 * KIB, resume=False) == "drive-file-1"
    assert bytes(FakeSession.received) == photo.read_bytes()
    assert FakeSession.ranges[0] == f"bytes 0-{256 * KIB - 1}/{FakeSession.size}"
    assert FakeSession.ranges[3] == f"bytes */{FakeSession.size}"
    # Starting again later (a crash, a restart of the app): one question, and Google says it's done.
    FakeSession.ranges = []
    assert slate_web.send_to_drive(photo, google, 256 * KIB, resume=True) == "drive-file-1"
    assert FakeSession.ranges == [f"bytes */{FakeSession.size}"]


def test_chunk_size_is_rounded_to_what_google_accepts(tmp_path, google):
    photo = photo_of(tmp_path, 700 * KIB)
    assert slate_web.send_to_drive(photo, google, 300 * KIB, resume=False) == "drive-file-1"
    assert FakeSession.ranges[0] == f"bytes 0-{256 * KIB - 1}/{FakeSession.size}"


@pytest.mark.parametrize(("status", "reason", "restart"), [
    (403, "storageQuotaExceeded", "full"),
    (403, "uploadLimitExceeded", "busy"),
    (404, None, "gone"),
    (410, None, "gone"),
])
def test_google_refusals_ask_slate_for_a_fresh_session(tmp_path, google, status, reason, restart):
    photo = photo_of(tmp_path, 300 * KIB)
    FakeSession.fail_next = [(status, reason)]
    with pytest.raises(slate_web.DriveRefused) as refused:
        slate_web.send_to_drive(photo, google, 16 << 20, resume=False)
    assert refused.value.restart == restart


def test_a_short_rate_limit_is_retried_not_restarted(tmp_path, google):
    photo = photo_of(tmp_path, 100 * KIB)
    FakeSession.fail_next = [(403, "userRateLimitExceeded"), (500, "backendError")]
    assert slate_web.send_to_drive(photo, google, 16 << 20, resume=False) == "drive-file-1"
    assert bytes(FakeSession.received) == photo.read_bytes()


def test_session_address_must_be_secure(tmp_path, monkeypatch):
    monkeypatch.setattr(slate_web, "ORIGIN", "https://app.studioslate.in")
    photo = tmp_path / "portrait.jpg"
    photo.write_bytes(b"\xff\xd8data")
    with pytest.raises(slate_web.SlateError, match="insecure"):
        slate_web.send_to_drive(photo, "http://upload.example/session", 16 << 20, resume=False)
