"""An in-memory Google (sign-in token, Drive files, resumable uploads) for tests and local end-to-end
runs that send photos straight to Drive, the way the browser does. Switched on with `active()` (it
plugs into `google_drive.TEST_TRANSPORT`), so tests that mock Google with respx are unaffected
outside it. End-to-end runs use it through `DRIVE_FAKE` (see `features/dev/router.py`), where the
browser reaches upload sessions at a dev route instead of Google's host.

Development and tests only: never talks to the network; files are synthetic test images only.
"""

import contextlib
import hashlib
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from urllib.parse import parse_qs

import httpx
from pydantic import SecretStr

from app.core.config import get_settings
from app.integrations import google_drive

SESSION_HOST = "upload.fake-google.test"


@dataclass
class FakeFile:
    name: str
    parents: list[str]
    data: bytes = b""
    mime: str = "application/octet-stream"
    trashed: bool = False


@dataclass
class Session:
    name: str
    parent: str
    size: int
    mime: str
    received: bytearray = field(default_factory=bytearray)
    file_id: str | None = None


def _error(status: int, reason: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"errors": [{"reason": reason}], "code": status}})


class FakeGoogle:
    def __init__(self, session_base: str = f"https://{SESSION_HOST}/s/") -> None:
        self.session_base = session_base  # upload session URLs start with this
        self.files: dict[str, FakeFile] = {}
        self.sessions: dict[str, Session] = {}
        self.n = 0
        self.quota_limit: int | None = 15 * 1024**3
        self.revoked: set[str] = set()  # refresh tokens Google no longer accepts
        self.full_starts = 0  # this many session opens answer "storage full"
        self.busy_starts = 0  # ... answer "daily upload limit"
        self.download_fails = False  # file downloads answer 503
        self.down = False  # every Drive call answers 503
        self.origins: list[str | None] = []

    def _id(self, prefix: str) -> str:
        self.n += 1
        return f"{prefix}{self.n:05d}"

    # --- what the browser does -----------------------------------------------------------------

    def put(self, url: str, data: bytes, *, start: int = 0, end: int | None = None) -> httpx.Response:
        """One chunk PUT to a session URL (the rest of the file by default)."""
        end = len(data) if end is None else end
        headers = {"Content-Range": f"bytes {start}-{end - 1}/{len(data)}"}
        return self.handle(httpx.Request("PUT", url, content=data[start:end], headers=headers))

    def status(self, url: str, size: int) -> httpx.Response:
        """The browser asking where to resume (`bytes */size`)."""
        return self.handle(httpx.Request("PUT", url, headers={"Content-Range": f"bytes */{size}"}))

    def send(self, url: str, data: bytes) -> str:
        """Sends a whole file to a session and returns Google's file id."""
        response = self.put(url, data)
        assert response.status_code in (200, 201), response.text
        return str(response.json()["id"])

    def used(self) -> int:
        return sum(len(f.data) for f in self.files.values() if not f.trashed)

    def originals(self) -> list[FakeFile]:
        return [f for f in self.files.values() if f.mime != google_drive.FOLDER_MIME]

    # --- Google's side -------------------------------------------------------------------------

    def handle(self, request: httpx.Request) -> httpx.Response:
        url = request.url
        if url.host == "oauth2.googleapis.com":
            form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            if form.get("refresh_token") in self.revoked:
                return httpx.Response(400, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": "fake-access", "expires_in": 3600})
        if str(url).startswith(self.session_base):
            return self._session_put(request)
        path = url.path
        if self.down:
            return _error(503, "backendError")
        if path == "/upload/drive/v3/files" and request.method == "POST":
            return self._open(request)
        if path == "/drive/v3/about":
            quota: dict[str, str] = {"usage": str(self.used())}
            if self.quota_limit is not None:
                quota["limit"] = str(self.quota_limit)
            return httpx.Response(200, json={"storageQuota": quota})
        if path == "/drive/v3/files" and request.method == "POST":
            body = json.loads(request.content)
            fid = self._id("fold")
            self.files[fid] = FakeFile(body["name"], body.get("parents") or [], mime=body.get("mimeType", ""))
            return httpx.Response(200, json={"id": fid})
        if path == "/drive/v3/files" and request.method == "GET":
            return self._find(url.params["q"])
        if match := re.fullmatch(r"/drive/v3/files/([^/]+)/copy", path):
            source = self.files.get(match[1])
            if source is None:
                return _error(404, "notFound")
            body = json.loads(request.content)
            fid = self._id("copy")
            name = body.get("name") or source.name
            self.files[fid] = FakeFile(name, body["parents"], source.data, source.mime)
            return httpx.Response(200, json={"id": fid})
        if re.fullmatch(r"/drive/v3/files/[^/]+/permissions(/.*)?", path):
            return httpx.Response(200, json={"id": "perm"})
        if match := re.fullmatch(r"/drive/v3/files/([^/]+)", path):
            return self._file(request, match[1])
        return _error(404, "notFound")

    def _find(self, q: str) -> httpx.Response:
        """`files.list` for the one question the app asks: these names in this folder."""
        parent, *names = (re.sub(r"\\(.)", r"\1", s) for s in re.findall(r"'((?:[^'\\]|\\.)*)'", q))
        found = [
            self._meta(fid)
            for fid, f in self.files.items()
            if parent in f.parents and f.name in names and not f.trashed
        ]
        return httpx.Response(200, json={"files": found})

    def _open(self, request: httpx.Request) -> httpx.Response:
        if self.full_starts:
            self.full_starts -= 1
            return _error(403, "storageQuotaExceeded")
        if self.busy_starts:
            self.busy_starts -= 1
            return _error(403, "uploadLimitExceeded")
        body = json.loads(request.content)
        if body["parents"][0] not in self.files:
            return _error(404, "notFound")  # the folder was deleted
        size = int(request.headers["X-Upload-Content-Length"])
        if self.quota_limit is not None and self.used() + size > self.quota_limit:
            return _error(403, "storageQuotaExceeded")
        self.origins.append(request.headers.get("origin"))
        url = f"{self.session_base}{self._id('sess')}"
        mime = request.headers["X-Upload-Content-Type"]
        self.sessions[url] = Session(body["name"], body["parents"][0], size, mime)
        return httpx.Response(200, headers={"Location": url})

    def _session_put(self, request: httpx.Request) -> httpx.Response:
        session = self.sessions.get(str(request.url))
        if session is None:
            return _error(404, "notFound")
        if session.file_id:
            return httpx.Response(200, json={"id": session.file_id, "name": session.name})
        rng = request.headers.get("Content-Range", "")
        if match := re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", rng):
            if int(match[1]) != len(session.received):
                return httpx.Response(400)
            session.received += request.content
        if len(session.received) < session.size:
            headers = {"Range": f"bytes=0-{len(session.received) - 1}"} if session.received else {}
            return httpx.Response(308, headers=headers)
        fid = self._id("drv")
        self.files[fid] = FakeFile(session.name, [session.parent], bytes(session.received), session.mime)
        session.file_id = fid
        return httpx.Response(200, json={"id": fid, "name": session.name})

    def _file(self, request: httpx.Request, fid: str) -> httpx.Response:
        file = self.files.get(fid)
        if file is None:
            return _error(404, "notFound")
        if request.method == "DELETE":
            del self.files[fid]
            return httpx.Response(204)
        if request.method == "PATCH":
            file.trashed = bool(json.loads(request.content).get("trashed"))
            return httpx.Response(200, json={"id": fid})
        if request.url.params.get("alt") == "media":
            if self.download_fails:
                return _error(503, "backendError")
            return httpx.Response(200, content=file.data)
        return httpx.Response(200, json=self._meta(fid))

    def _meta(self, fid: str) -> dict[str, object]:
        file = self.files[fid]
        meta: dict[str, object] = {
            "id": fid,
            "name": file.name,
            "mimeType": file.mime,
            "parents": file.parents,
            "trashed": file.trashed,
        }
        if file.mime != google_drive.FOLDER_MIME:
            meta["size"] = str(len(file.data))
            meta["md5Checksum"] = hashlib.md5(file.data).hexdigest()  # noqa: S324 - what Drive reports
        return meta

    @contextlib.contextmanager
    def active(self) -> Iterator[FakeGoogle]:
        settings = get_settings()
        saved = (google_drive.TEST_TRANSPORT, settings.google_client_id, settings.google_client_secret)
        google_drive.TEST_TRANSPORT = httpx.MockTransport(self.handle)
        settings.google_client_id = settings.google_client_id or "fake-client"
        settings.google_client_secret = settings.google_client_secret or SecretStr("fake-secret")
        try:
            yield self
        finally:
            google_drive.TEST_TRANSPORT, settings.google_client_id, settings.google_client_secret = saved


_current = FakeGoogle()


def google() -> FakeGoogle:
    """This test's Google (a fresh one per test, see `reset`)."""
    return _current


def reset() -> None:
    global _current
    _current = FakeGoogle()


def set_current(fake: FakeGoogle) -> None:
    global _current
    _current = fake
