"""Send the verified gallery export straight to the studio's Google Drive (ADR 0018).

Slate opens a Google Drive resumable session per photo (the studio's Google login stays on Slate's
server; this app only gets the session URL, which can write that one file). The bytes go to Google
in 16 MB chunks. After a dropped connection or a restart of the app, Google is asked how much it has
(`Content-Range: bytes */size`) and only the rest is sent. Complete makes Slate check the file's
size and MD5 with Google. When Google stops taking the file (that Drive filled up, its daily limit,
the session ended, the file arrived damaged), Slate opens a fresh session, on the studio's next
Drive when this one is full, and the file is sent again. Nothing passes through Slate's storage
except the two small web copies (400 px and 2048 px WebP) this app makes for the gallery.
"""

import hashlib
import io
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PIL import Image, ImageOps

from cull.exporter import _digest

ORIGIN = os.environ.get("CULL_SLATE_ORIGIN", "https://app.studioslate.in").rstrip("/")
MAX_RESTARTS = 3  # fresh Drive sessions for one photo before giving up
MAX_TRIES = 5  # tries for one chunk through dropped connections and Google's 5xx/429
THUMB_EDGE, THUMB_QUALITY = 400, 65  # the same web copies Slate's server makes
DISPLAY_EDGE, DISPLAY_QUALITY = 2048, 75
_RATE_LIMITS = {"rateLimitExceeded", "userRateLimitExceeded"}
_DAILY_LIMITS = {"uploadLimitExceeded", "dailyLimitExceeded"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class SlateError(ValueError):
    def __init__(self, message, status=0, code=""):
        super().__init__(message)
        self.status = status
        self.code = code


class DriveRefused(SlateError):
    """Google stopped taking this file: Slate must open a fresh session (`restart` names why)."""

    def __init__(self, restart, status):
        super().__init__("Google Drive stopped taking this photo.", status, restart)
        self.restart = restart


def _open(req, timeout=45):
    return build_opener(NoRedirect()).open(req, timeout=timeout)


def request(req):
    try:
        with _open(req) as response:
            return response.read()
    except HTTPError as exc:
        try:
            error = json.loads(exc.read()).get("error", {})
        except (ValueError, AttributeError):
            error = {}
        raise SlateError(error.get("message") or f"Slate returned HTTP {exc.code}.", exc.code,
                         error.get("code", "")) from exc
    except (URLError, TimeoutError, ConnectionError) as exc:
        raise SlateError("Could not reach Slate. Check your connection and try again.", 503) from exc


def api(token, path, body=None, method=None):
    origin = urlsplit(ORIGIN)
    if origin.scheme != "https" and origin.hostname not in {"127.0.0.1", "localhost"}:
        raise SlateError("Slate requires a secure web address.")
    req = Request(f"{ORIGIN}/api/v1/cull{path}", data=None if body is None else json.dumps(body).encode(),
                  headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                  method=method)
    raw = request(req)
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise SlateError("Slate web did not return a valid desktop sync response.", 502) from exc


def _check_url(url):
    target = urlsplit(url)
    local = urlsplit(ORIGIN).hostname in {"127.0.0.1", "localhost"}
    if target.scheme != "https" and not (local and target.scheme == "http"
                                         and target.hostname in {"127.0.0.1", "localhost"}):
        raise SlateError("Slate returned an insecure upload address.", 400)


def _put_copy(signed, data):
    """PUTs a web copy to the signed storage URL Slate gave, retrying brief storage hiccups."""
    _check_url(signed["url"])
    headers = {"Content-Type": "image/webp", **(signed.get("headers") or {})}
    for attempt in range(3):
        try:
            request(Request(signed["url"], data=data, headers=headers, method="PUT"))
            return
        except SlateError as exc:
            if attempt == 2 or (exc.status != 429 and exc.status < 500):
                raise
            time.sleep(2 ** attempt)


# --- Google Drive resumable session -------------------------------------------------------------


def _drive_reason(body):
    try:
        return str(json.loads(body)["error"]["errors"][0]["reason"])
    except (ValueError, KeyError, IndexError, TypeError):
        return ""


def _drive_put(url, data, content_range):
    """One PUT to the session. Returns ("done", file_id) or ("more", bytes Google has).
    Raises DriveRefused when a fresh session is needed, SlateError(status 0/429/5xx) to retry."""
    _check_url(url)
    # The session already knows the file's type; urllib would otherwise label the bytes as a form.
    req = Request(url, data=data, method="PUT",
                  headers={"Content-Range": content_range, "Content-Type": "image/jpeg"})
    try:
        with _open(req, timeout=120) as response:
            reply = json.loads(response.read() or b"{}")
    except HTTPError as exc:
        if exc.code == 308:  # "Resume Incomplete": Range says what Google has; none means nothing yet
            have = (exc.headers.get("Range") or "").rpartition("-")[2]
            return "more", int(have) + 1 if have.isdigit() else 0
        reason = _drive_reason(exc.read())
        if exc.code in (404, 410):
            raise DriveRefused("gone", exc.code) from exc
        if reason == "storageQuotaExceeded":
            raise DriveRefused("full", exc.code) from exc
        if reason in _DAILY_LIMITS:
            raise DriveRefused("busy", exc.code) from exc
        status = 429 if exc.code == 403 and reason in _RATE_LIMITS else exc.code
        raise SlateError(f"Google Drive returned HTTP {exc.code}.", status, reason) from exc
    except (URLError, TimeoutError, ConnectionError, OSError) as exc:
        raise SlateError("Could not reach Google Drive. Check your connection and try again.", 0) from exc
    except ValueError as exc:
        raise SlateError("Google Drive sent an unreadable answer.", 502) from exc
    if not reply.get("id"):
        raise SlateError("Google Drive did not name the uploaded file.", 502)
    return "done", str(reply["id"])


def send_to_drive(path, url, chunk, *, resume):
    """Sends the file to the session and returns Google's file id. With `resume`, first asks Google
    how much of the file it already has (after a drop, a crash or a restart of the app)."""
    _check_url(url)  # before any retry: a bad address never gets better
    size = path.stat().st_size
    chunk = max(256 * 1024, chunk - chunk % (256 * 1024))  # Google wants multiples of 256 KiB
    offset = None if resume else 0
    tries = 0
    with path.open("rb") as source:
        while True:
            try:
                if offset is None:
                    state, value = _drive_put(url, b"", f"bytes */{size}")
                else:
                    source.seek(offset)
                    data = source.read(chunk)
                    end = offset + len(data)
                    state, value = _drive_put(url, data, f"bytes {offset}-{end - 1}/{size}")
            except DriveRefused:
                raise
            except SlateError as exc:
                tries += 1
                if tries >= MAX_TRIES or (exc.status and exc.status != 429 and exc.status < 500):
                    raise
                time.sleep(min(30, 2 ** tries))
                offset = None  # the chunk may have partly arrived: ask before sending again
                continue
            if state == "done":
                return value
            if offset is not None and value <= offset:
                tries += 1  # Google took nothing of that chunk
                if tries >= MAX_TRIES:
                    raise SlateError("Google Drive keeps refusing this photo. Try again later.", 503)
            else:
                tries = 0
            offset = value


def web_copies(path):
    """(thumb, display, width, height) as WebP, upright, like Slate's server makes them; None when
    the file can't be read here (Slate then makes them from the original in Drive)."""
    try:
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError):
        return None
    out = []
    for edge, quality in ((THUMB_EDGE, THUMB_QUALITY), (DISPLAY_EDGE, DISPLAY_QUALITY)):
        copy = image.copy()
        copy.thumbnail((edge, edge), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        copy.save(buffer, "WEBP", quality=quality, method=6)
        out.append(buffer.getvalue())
    return out[0], out[1], image.width, image.height


def _md5(path):
    h = hashlib.md5()  # noqa: S324 - Google Drive reports MD5; it checks the copy, not a secret
    with path.open("rb") as f:
        for block in iter(lambda: f.read(4 << 20), b""):
            h.update(block)
    return h.hexdigest()


def volume_label(folder):
    """The disk's volume name on Windows ("WD_4TB"), or None; a starting name the studio can change."""
    if os.name != "nt":
        return None
    import ctypes

    drive = Path(folder).resolve().anchor
    name = ctypes.create_unicode_buffer(261)
    ok = ctypes.windll.kernel32.GetVolumeInformationW(ctypes.c_wchar_p(drive), name, 261, None, None, None, None, 0)
    return name.value.strip() or None if ok else None


def report_storage(token, booking_id, folder):
    """Tells the booking where these originals sit on this computer. Best effort: never stops a delivery."""
    body = {"local_path": str(Path(folder).resolve())[:400]}
    if label := volume_label(folder):
        body["disk"] = label[:120]
    try:
        api(token, f"/bookings/{booking_id}/storage", body, method="PUT")
    except SlateError:
        pass


def receipt_key(booking_id, item):
    path = Path(item["path"])
    return f"slate_upload:{ORIGIN}:{booking_id}:{path.parent.name}:{path.name}:{item['digest']}"


def _deliver(cat, token, key, path, saved, ticket):
    """Sends one photo to Drive and completes it, restarting the session when Google asks for it."""
    resume = ticket is None
    url = saved["url"] if resume else ticket["drive_upload_url"]
    chunk = saved.get("chunk") or (ticket or {}).get("chunk_size") or 16 * 1024 * 1024
    copies = None if resume else ticket
    for restarts in range(MAX_RESTARTS + 1):
        reason = None
        try:
            file_id = send_to_drive(path, url, chunk, resume=resume)
            body = {"drive_file_id": file_id, "md5": saved["md5"]}
            if copies and copies.get("thumb") and copies.get("display") and (made := web_copies(path)):
                thumb, display, width, height = made
                _put_copy(copies["thumb"], thumb)
                _put_copy(copies["display"], display)
                body.update(has_copies=True, width=width, height=height)
            api(token, f"/photos/{saved['id']}/complete", body)
            return
        except DriveRefused as exc:
            reason = exc.restart
        except SlateError as exc:
            if exc.code == "upload_corrupt":
                reason = "corrupt"
            elif exc.code == "upload_incomplete":
                reason = "gone"  # Google finished a different upload than this file
            else:
                raise
        if restarts == MAX_RESTARTS:
            break
        try:
            copies = api(token, f"/photos/{saved['id']}/restart", {"reason": reason})
        except SlateError as exc:
            if exc.code == "upload_done":
                return  # it arrived after all (an earlier complete went through)
            raise
        url, chunk, resume = copies["drive_upload_url"], copies["chunk_size"], False
        saved.update(url=url, chunk=chunk)
        cat.put(key, saved)
    raise SlateError(f"Google Drive kept refusing {path.name}. Try the upload again later.", 503)


def _start(cat, token, booking_id, folders, key, item, path):
    """A Drive session for this photo, or None when it is already in the booking's folder."""
    section = path.parent.name
    if section not in folders:
        folders[section] = api(token, f"/bookings/{booking_id}/folder", {"name": section})["id"]
    batch = api(token, f"/folders/{folders[section]}/drive-uploads", {"files": [{
        "filename": path.name, "size_bytes": path.stat().st_size, "content_type": "image/jpeg",
    }]})
    if batch.get("already_there"):
        return None  # same name and size already in that folder: never sent twice
    if not batch["tickets"]:
        raise SlateError(batch["rejected"][0])
    ticket = batch["tickets"][0]
    saved = {"id": ticket["photo_id"], "url": ticket["drive_upload_url"],
             "chunk": ticket["chunk_size"], "md5": _md5(path)}
    cat.put(key, saved)
    cat.put(f"slate_photo:{ORIGIN}:{booking_id}:{saved['id']}", {"id": item["id"], "rel": item.get("rel")})
    return saved, ticket


def upload(cat, token, booking_id, manifest, progress):
    folders = {}
    for index, item in enumerate(manifest, 1):
        path = Path(item["path"])
        key = receipt_key(booking_id, item)
        saved = cat.get(key, {})
        if saved.get("done"):
            progress(index)
            continue
        if not path.is_file() or _digest(path) != item["digest"]:
            raise SlateError(f"{path.name} changed or is missing. Export fresh gallery JPEGs before uploading.")
        if saved.get("url"):
            try:
                _deliver(cat, token, key, path, saved, None)  # carry on where the last run stopped
            except SlateError as exc:
                if exc.status != 404 and exc.code != "upload_expired":
                    raise
                saved = {}  # Slate no longer has that upload (over a week old): start it afresh
            else:
                saved = {"done": True, "id": saved["id"]}
        if not saved.get("done"):
            # Nothing started yet, or an R2 upload from an older Slate Cull: start it on Drive.
            started = _start(cat, token, booking_id, folders, key, item, path)
            if started is not None:
                _deliver(cat, token, key, path, *started)
                saved = started[0]
        cat.put(key, {"done": True, "id": saved["id"]} if saved.get("id") else {"done": True})
        progress(index)
