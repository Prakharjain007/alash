"""Slate Cull's Google Drive resumable upload, through real HTTP against a small local stand-in for
Google's session endpoint (308 Resume Incomplete with Range, `bytes */size` status checks)."""

import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import pytest

from cull import slate_web
from cull.pace import Pace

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


# --- several photos at once -----------------------------------------------------------------------


class FakeDrive(BaseHTTPRequestHandler):
    """Google for many sessions, slow enough that photos overlap; keeps connections open like Google."""

    protocol_version = "HTTP/1.1"
    lock = threading.Lock()
    sessions: ClassVar[dict] = {}
    connections: ClassVar[set] = set()
    now = most = 0
    broken: ClassVar[set] = set()  # sessions that drop the connection halfway, once

    def log_message(self, *args):
        pass

    def do_PUT(self):
        cls = type(self)
        session = cls.sessions[self.path]
        with cls.lock:
            cls.connections.add(self.client_address)
            cls.now += 1
            cls.most = max(cls.most, cls.now)
        try:
            length = int(self.headers["Content-Length"])
            half = self.path in cls.broken
            data = self.rfile.read(length // 2 if half and length else length)
            threading.Event().wait(0.05)
            span, _, size = self.headers["Content-Range"].removeprefix("bytes ").partition("/")
            if span != "*":
                assert int(span.split("-")[0]) == len(session), "bytes must start where Google's end"
                session += data
            if half:
                cls.broken.discard(self.path)
                self.close_connection = True
                return  # the line drops without an answer; Google keeps what it got
            done = len(session) == int(size)
            body = json.dumps({"id": f"file{self.path[1:]}"}).encode() if done else b""
            self.send_response(200 if done else 308)
            if session and not done:
                self.send_header("Range", f"bytes=0-{len(session) - 1}")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        finally:
            with cls.lock:
                cls.now -= 1


class Cat(dict):
    def put(self, key, value):
        self[key] = json.loads(json.dumps(value))


@pytest.fixture
def wedding(tmp_path, monkeypatch):
    """Twelve exported photos in two functions, a Slate that hands out sessions, and Google."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeDrive)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    FakeDrive.sessions, FakeDrive.connections, FakeDrive.broken = {}, set(), set()
    FakeDrive.now = FakeDrive.most = 0
    monkeypatch.setattr(slate_web, "ORIGIN", base)
    monkeypatch.setattr(slate_web.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(slate_web, "web_copies", lambda path: (b"t", b"d", 30, 20))
    monkeypatch.setattr(slate_web, "_put_copy", lambda signed, data: None)
    manifest = []
    for n in range(12):
        path = tmp_path / ("Haldi" if n % 2 else "Baraat") / f"{n}.jpg"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"\xff\xd8" + bytes([n]) * (300 * KIB + n))
        manifest.append({"id": n, "path": str(path), "digest": slate_web._digests(path)[0]})
    slate = {"folders": [], "tickets": [], "completed": {}, "refuse": set()}
    lock = threading.Lock()

    def api(token, path, body=None, method=None):
        with lock:
            if path.endswith("/folder"):
                slate["folders"].append(body["name"])
                return {"id": body["name"]}
            if path.endswith("/drive-uploads"):
                name = body["files"][0]["filename"]
                if name in slate["refuse"]:
                    raise slate_web.SlateError("Every connected Google Drive is full.", 409, "drive_full")
                slate["tickets"].append(name)
                FakeDrive.sessions[f"/{name}"] = bytearray()
                return {"already_there": [], "rejected": [], "tickets": [{
                    "photo_id": name, "drive_upload_url": f"{base}/{name}", "chunk_size": 64 << 20,
                    "thumb": {"url": "t"}, "display": {"url": "d"}}]}
            assert path.endswith("/complete")
            slate["completed"][path.split("/")[2]] = body
            return {}

    monkeypatch.setattr(slate_web, "api", api)
    yield manifest, slate
    server.shutdown()


def send(cat, manifest):
    seen = []
    slate_web.upload(cat, "token", "booking", manifest, seen.append)
    return seen


def test_photos_go_several_at_once_and_arrive_whole(wedding):
    manifest, slate = wedding
    seen = send(Cat(), manifest)
    assert seen == list(range(13))
    assert FakeDrive.most >= 2  # overlapped
    assert len(FakeDrive.connections) <= 8  # one connection a thread, kept open between photos
    assert sorted(slate["folders"]) == ["Baraat", "Haldi"]  # each asked for once
    for item in manifest:
        data = Path(item["path"]).read_bytes()
        name = item["path"].replace("\\", "/").rsplit("/", 1)[1]
        assert bytes(FakeDrive.sessions[f"/{name}"]) == data
        body = slate["completed"][name]
        assert body["md5"] == hashlib.md5(data).hexdigest() and body["has_copies"]
        assert body["drive_file_id"] == f"file{name}"


def test_a_dropped_line_sends_only_the_rest(wedding):
    manifest, slate = wedding
    FakeDrive.broken = {"/3.jpg", "/4.jpg"}
    send(Cat(), manifest)
    assert len(slate["completed"]) == 12  # the fake refuses any byte sent twice


def test_a_stop_keeps_finished_photos_and_the_next_run_carries_on(wedding):
    manifest, slate = wedding
    slate["refuse"] = {"5.jpg"}
    cat = Cat()
    with pytest.raises(slate_web.SlateError, match="full"):
        send(cat, manifest)
    first = set(slate["completed"])
    assert "5.jpg" not in first and first == set(slate["tickets"])  # those on their way finished
    slate["refuse"] = set()
    seen = send(cat, manifest)
    assert seen[0] == len(first) and seen[-1] == 12
    assert len(slate["completed"]) == 12
    assert sorted(slate["tickets"]) == sorted(set(slate["tickets"]))  # nothing was started twice


def test_the_pace_climbs_on_a_fast_line_and_halves_on_trouble():
    now = [0.0]
    pace = Pace(per_second=1e9, now=lambda: now[0])
    stop = threading.Event()
    for _ in range(1200):  # every photo at once adds 5 MB/s
        now[0] += 0.1
        while pace._used < pace.limit:
            pace.take(stop)
        while pace._used > pace.limit:
            pace.give()
        pace.moved(pace._used * 500_000)
    assert pace.limit >= 7
    pace.trouble()
    pace.trouble()
    assert 3 <= pace.limit <= 4
