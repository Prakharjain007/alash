"""Google Drive API (v3) with the drive.file scope.

Only files and folders this app creates (or the user picks in Google Picker) are visible to it,
which avoids Google's restricted-scope security review (ADR 0005).
"""

import asyncio
import contextlib
import hashlib
import json
import time
from dataclasses import dataclass
from http.cookiejar import CookieJar, DefaultCookiePolicy
from typing import Any
from urllib.parse import urlencode

import httpx
import structlog

from app.core.config import Settings
from app.core.errors import ServiceUnavailableError, UnauthorizedError

log = structlog.get_logger(__name__)

DRIVE_FILE_SCOPE = "https://www.googleapis.com/auth/drive.file"
SCOPES = f"openid email {DRIVE_FILE_SCOPE}"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 - URL, not a secret
API = "https://www.googleapis.com/drive/v3"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
FOLDER_MIME = "application/vnd.google-apps.folder"

# Access tokens by a hash of the refresh token, in this process only (never stored or logged):
# (token, monotonic expiry). A batch of uploads refreshes once instead of once per photo.
_TOKEN_CACHE: dict[str, tuple[str, float]] = {}


class DriveAuthError(Exception):
    """The refresh token no longer works; the studio must reconnect Drive."""


class DriveQuotaError(Exception):
    """Daily upload quota or rate limit hit; retry later."""


class DriveStorageFullError(DriveQuotaError):
    """The Google account has no storage left: wait for space, or use another account."""


class DriveTransientError(Exception):
    """Network or 5xx error; retry with backoff."""


class DriveNotFoundError(DriveTransientError):
    """The file or folder isn't there (or the app can't see it)."""


# Every error a Drive call can raise, for callers that only want to skip a failed check.
ANY_ERROR = (DriveAuthError, DriveQuotaError, DriveTransientError)

# Tests plug an in-memory Google in here (tests/fake_google.py); always None in the app.
TEST_TRANSPORT: httpx.AsyncBaseTransport | None = None

# What `uploaded_meta` reads back to check a file the browser sent: where it is, its size and MD5,
# and the photo's own size and capture time (Google reads them from the file).
UPLOADED_FIELDS = "id,name,mimeType,size,parents,trashed,md5Checksum,imageMediaMetadata(width,height,time)"


# One pool of connections to Google for the process, so a ticket or a check doesn't pay for a new TLS
# handshake each time. Kept with the loop and transport it was made for (tests change both).
_HTTP: tuple[asyncio.AbstractEventLoop, httpx.AsyncBaseTransport | None, httpx.AsyncClient] | None = None


def _http() -> httpx.AsyncClient:
    global _HTTP
    loop = asyncio.get_running_loop()
    if _HTTP and _HTTP[0] is loop and _HTTP[1] is TEST_TRANSPORT and not _HTTP[2].is_closed:
        return _HTTP[2]
    client = httpx.AsyncClient(
        timeout=httpx.Timeout(60.0, connect=10.0),
        transport=TEST_TRANSPORT,
        # shared by every studio: nothing Google sets for one account may travel with another's call
        cookies=CookieJar(DefaultCookiePolicy(allowed_domains=[])),
    )
    _HTTP = (loop, TEST_TRANSPORT, client)
    return client


async def close_http() -> None:
    """Closes the pool when the app stops."""
    global _HTTP
    pool, _HTTP = _HTTP, None
    if pool and pool[0] is asyncio.get_running_loop():
        await pool[2].aclose()


def redirect_uri(settings: Settings) -> str:
    return f"{settings.api_public_url.rstrip('/')}/api/v1/media/drive/callback"


def consent_url(settings: Settings, *, state: str) -> str:
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": redirect_uri(settings),
        "response_type": "code",
        "scope": SCOPES,
        "access_type": "offline",  # we need a refresh token for background uploads
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"


@dataclass
class Grant:
    refresh_token: str
    email: str | None


async def exchange_code(settings: Settings, code: str) -> Grant:
    assert settings.google_client_secret is not None
    async with httpx.AsyncClient(timeout=settings.http_timeout_seconds) as client:
        response = await client.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret.get_secret_value(),
                "redirect_uri": redirect_uri(settings),
                "grant_type": "authorization_code",
            },
        )
    if response.status_code != 200 or "refresh_token" not in response.json():
        raise UnauthorizedError(
            "Google Drive didn't grant access. Try connecting again.", code="drive_denied"
        )
    body = response.json()
    # Google lets people untick the Drive box on its consent screen; such a grant can't upload anything.
    if DRIVE_FILE_SCOPE not in str(body.get("scope", "")).split():
        raise UnauthorizedError(
            "Google Drive access wasn't ticked. Connect again and tick the Drive box.", code="drive_scope"
        )
    email = None
    if body.get("id_token"):
        import base64

        payload = body["id_token"].split(".")[1]
        email = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))).get("email")
    return Grant(refresh_token=body["refresh_token"], email=email)


class DriveClient:
    def __init__(self, settings: Settings, refresh_token: str) -> None:
        self._settings = settings
        self._refresh_token = refresh_token
        self._access_token: str | None = None
        self._http = _http()

    async def __aenter__(self) -> DriveClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        """The connections stay open for the next call (see `_http`)."""

    @property
    def _cache_key(self) -> str:
        # a hash, so the refresh token itself is never a dict key or shows up in a dump
        return hashlib.sha256(self._refresh_token.encode()).hexdigest()

    async def _token(self) -> str:
        if self._access_token:
            return self._access_token
        cached = _TOKEN_CACHE.get(self._cache_key)
        if cached and cached[1] > time.monotonic():
            self._access_token = cached[0]  # one refresh serves a whole batch of uploads
            return self._access_token
        assert self._settings.google_client_secret is not None
        try:
            response = await self._http.post(
                TOKEN_URL,
                data={
                    "client_id": self._settings.google_client_id,
                    "client_secret": self._settings.google_client_secret.get_secret_value(),
                    "refresh_token": self._refresh_token,
                    "grant_type": "refresh_token",
                },
            )
        except httpx.HTTPError as exc:
            raise DriveTransientError(str(exc)) from exc
        if response.status_code in (400, 401):
            raise DriveAuthError(response.text[:200])
        if response.status_code >= 500:
            raise DriveTransientError(f"token {response.status_code}")
        body = response.json()
        self._access_token = str(body["access_token"])
        lifetime = max(0, int(body.get("expires_in") or 3600) - 300)  # renew 5 minutes early
        if len(_TOKEN_CACHE) > 512:
            _TOKEN_CACHE.clear()
        _TOKEN_CACHE[self._cache_key] = (self._access_token, time.monotonic() + lifetime)
        return self._access_token

    def _check(self, response: httpx.Response) -> None:
        if response.status_code < 400:
            return
        reason = ""
        with contextlib.suppress(ValueError, KeyError, IndexError, TypeError):
            reason = response.json()["error"]["errors"][0]["reason"]
        if response.status_code == 401:
            raise DriveAuthError("unauthorized")
        if response.status_code == 403 and reason in ("insufficientPermissions", "authError"):
            raise DriveAuthError(reason)  # the login no longer carries Drive access
        if (
            response.status_code in (403, 429)
            and reason
            in (
                "userRateLimitExceeded",
                "rateLimitExceeded",
                "quotaExceeded",
                "storageQuotaExceeded",
                "uploadLimitExceeded",
                "dailyLimitExceeded",
            )
        ) or response.status_code == 429:
            if reason == "storageQuotaExceeded":
                raise DriveStorageFullError(reason)
            raise DriveQuotaError(reason or "rate limited")
        if response.status_code >= 500:
            raise DriveTransientError(f"drive {response.status_code}")
        if response.status_code == 404:
            raise DriveNotFoundError(reason or "notFound")
        raise DriveTransientError(f"drive {response.status_code} {reason}")

    async def _request(
        self, method: str, url: str, *, headers: dict[str, str] | None = None, **kwargs: Any
    ) -> httpx.Response:
        for attempt in (1, 2):
            merged = {"Authorization": f"Bearer {await self._token()}", **(headers or {})}
            try:
                response = await self._http.request(method, url, headers=merged, **kwargs)
            except httpx.HTTPError as exc:
                raise DriveTransientError(str(exc)) from exc
            if response.status_code == 401 and attempt == 1:
                # a cached token Google no longer accepts: fetch a fresh one once before giving up
                _TOKEN_CACHE.pop(self._cache_key, None)
                self._access_token = None
                continue
            self._check(response)
            return response
        raise DriveAuthError("unauthorized")  # unreachable: the second pass returns or raises

    async def create_folder(self, name: str, parent: str | None) -> str:
        body: dict[str, object] = {"name": name[:200], "mimeType": FOLDER_MIME}
        if parent:
            body["parents"] = [parent]
        response = await self._request("POST", f"{API}/files", params={"fields": "id"}, json=body)
        return str(response.json()["id"])

    async def folder_exists(self, folder_id: str) -> bool:
        try:
            response = await self._request("GET", f"{API}/files/{folder_id}", params={"fields": "id,trashed"})
        except DriveTransientError:
            return False
        return not response.json().get("trashed", False)

    async def start_upload(
        self, *, name: str, parent: str, content_type: str, size: int, origin: str | None = None
    ) -> str:
        """Opens a resumable upload session and returns its URL. With `origin`, Google accepts the
        bytes straight from a browser on that origin (CORS), so the file never passes through us;
        the session URL is the only thing the browser gets, never our access token."""
        headers = {"X-Upload-Content-Type": content_type, "X-Upload-Content-Length": str(size)}
        if origin:
            headers["Origin"] = origin
        start = await self._request(
            "POST",
            UPLOAD,
            params={"uploadType": "resumable", "fields": "id,size,parents"},
            headers=headers,
            json={"name": name, "parents": [parent]},
        )
        return str(start.headers["Location"])

    async def upload(self, *, name: str, parent: str, content_type: str, data: bytes) -> str:
        """Resumable upload: start a session, then send the bytes (Drive resumes on its side)."""
        session = await self.start_upload(name=name, parent=parent, content_type=content_type, size=len(data))
        try:
            response = await self._http.put(session, content=data, headers={"Content-Type": content_type})
        except httpx.HTTPError as exc:
            raise DriveTransientError(str(exc)) from exc
        self._check(response)
        return str(response.json()["id"])

    async def storage_quota(self) -> tuple[int | None, int]:
        """(limit, used) in bytes for the whole Google account; limit is None when unlimited."""
        response = await self._request("GET", f"{API}/about", params={"fields": "storageQuota"})
        quota = response.json().get("storageQuota", {})
        limit = quota.get("limit")
        return (int(limit) if limit else None, int(quota.get("usage") or 0))

    async def copy(self, file_id: str, *, parent: str, name: str | None = None) -> str:
        body: dict[str, object] = {"parents": [parent]}
        if name:
            body["name"] = name
        response = await self._request(
            "POST", f"{API}/files/{file_id}/copy", params={"fields": "id"}, json=body
        )
        return str(response.json()["id"])

    async def trash(self, file_id: str) -> None:
        """Moves a file the app created to the Drive bin (the studio can still restore it)."""
        await self._request(
            "PATCH", f"{API}/files/{file_id}", params={"fields": "id"}, json={"trashed": True}
        )

    async def file_meta(self, file_id: str) -> dict[str, object]:
        response = await self._request(
            "GET", f"{API}/files/{file_id}", params={"fields": "id,name,mimeType,size,parents,trashed"}
        )
        data: dict[str, object] = response.json()
        return data

    async def uploaded_meta(self, file_id: str) -> dict[str, Any]:
        """A just-uploaded file's details, to check it (see UPLOADED_FIELDS)."""
        response = await self._request("GET", f"{API}/files/{file_id}", params={"fields": UPLOADED_FIELDS})
        data: dict[str, Any] = response.json()
        return data

    async def find_files(self, parent: str, names: list[str]) -> list[dict[str, Any]]:
        """The files with these names in a folder the app made (see UPLOADED_FIELDS)."""

        def quoted(text: str) -> str:
            escaped = text.replace("\\", "\\\\").replace("'", "\\'")
            return f"'{escaped}'"

        wanted = " or ".join(f"name = {quoted(name)}" for name in names)
        params = {
            "q": f"{quoted(parent)} in parents and trashed = false and ({wanted})",
            "fields": f"nextPageToken,files({UPLOADED_FIELDS})",
            "pageSize": "1000",
        }
        found: list[dict[str, Any]] = []
        while True:
            page = (await self._request("GET", f"{API}/files", params=params)).json()
            found.extend(page.get("files") or [])
            if not page.get("nextPageToken"):
                return found
            params["pageToken"] = page["nextPageToken"]

    async def delete(self, file_id: str) -> None:
        """Deletes a file the app created, skipping the bin (a damaged upload nobody should restore)."""
        with contextlib.suppress(DriveNotFoundError):
            await self._request("DELETE", f"{API}/files/{file_id}")

    async def share_by_link(self, file_id: str) -> None:
        """Lets anyone with the link download a file the app created (`download_link`). The share
        page hands the link out only after its PIN, and `unshare` closes it when the share ends."""
        await self._request(
            "POST",
            f"{API}/files/{file_id}/permissions",
            params={"fields": "id"},
            json={"type": "anyone", "role": "reader", "allowFileDiscovery": False},
        )

    async def unshare(self, file_id: str) -> None:
        """Closes the anyone-with-the-link access `share_by_link` opened."""
        with contextlib.suppress(DriveTransientError):  # already closed, or the file is gone
            await self._request("DELETE", f"{API}/files/{file_id}/permissions/anyoneWithLink")

    async def download(self, file_id: str) -> bytes:
        response = await self._request("GET", f"{API}/files/{file_id}", params={"alt": "media"})
        return response.content


def download_link(file_id: str) -> str:
    return f"https://drive.google.com/uc?export=download&id={file_id}"


def require_configured(settings: Settings) -> None:
    if not (settings.google_client_id and settings.google_client_secret):
        raise ServiceUnavailableError(
            "Google Drive isn't set up for this app yet.", code="drive_not_configured"
        )
