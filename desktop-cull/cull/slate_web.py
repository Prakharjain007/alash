"""Send the verified gallery export straight to the studio's Google Drive (ADR 0018).

Slate opens a Google Drive resumable session per photo (the studio's Google login stays on Slate's
server; this app only gets the session URL, which can write that one file). The bytes go to Google
in 16 MB chunks. After a dropped connection or a restart of the app, Google is asked how much it has
(`Content-Range: bytes */size`) and only the rest is sent. Complete makes Slate check the file's
size and MD5 with Google. Several photos go at once, as many as this studio's line can take
(`pace.py`), each on its own connection that stays open from chunk to chunk. When Google stops taking the file (that Drive filled up, its daily limit,
the session ended, the file arrived damaged), Slate opens a fresh session, on the studio's next
Drive when this one is full, and the file is sent again. Nothing passes through Slate's storage
except the two small web copies (400 px and 2048 px WebP) this app makes for the gallery.
"""

import contextlib
import hashlib
import http.client
import io
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, getproxies, proxy_bypass

from PIL import Image, ImageOps

from cull.pace import Pace

ORIGIN = os.environ.get("CULL_SLATE_ORIGIN", "https://app.studioslate.in").rstrip("/")
MAX_RESTARTS = 3  # fresh Drive sessions for one photo before giving up
CHUNK_MAX = 16 * 1024 * 1024  # each photo on its way holds one chunk in memory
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


_lines = threading.local()  # each upload thread's open connection to Google


def _line(target):
    """(connection, whether it was already open) for the session's host."""
    address = (target.scheme, target.netloc)
    if getattr(_lines, "address", None) == address:
        return _lines.connection, True
    hang_up()
    kind = http.client.HTTPSConnection if target.scheme == "https" else http.client.HTTPConnection
    _lines.address, _lines.connection = address, kind(target.netloc, timeout=120)
    return _lines.connection, False


def hang_up():
    if connection := getattr(_lines, "connection", None):
        connection.close()
    _lines.address = _lines.connection = None


def _proxied(target):
    """True when this computer reaches the web through a proxy, which urllib knows how to use."""
    return target.scheme in getproxies() and not proxy_bypass(target.hostname)


def _blocks(data, sent):
    """The bytes in small pieces, reporting each as it goes, so the pace sees a steady flow."""
    view = memoryview(data)
    for at in range(0, len(view), 256 * 1024):
        piece = view[at:at + 256 * 1024]
        yield piece
        sent(len(piece))


def _exchange(url, data, headers, sent):
    """PUTs to the session and returns (status, headers, body), keeping the connection open."""
    target = urlsplit(url)
    if _proxied(target):
        try:
            with _open(Request(url, data=data, method="PUT", headers=headers), timeout=120) as response:
                reply = response.status, response.headers, response.read()
            if sent:
                sent(len(data))
            return reply
        except HTTPError as exc:
            return exc.code, exc.headers, exc.read()
    path = target.path + (f"?{target.query}" if target.query else "")
    while True:
        connection, reused = _line(target)
        try:
            body = _blocks(data, sent) if data and sent else data
            connection.request("PUT", path, body=body, headers={**headers, "Content-Length": str(len(data))})
            response = connection.getresponse()
            answer = response.read()
        except ConnectionError:
            hang_up()
            # Google closed an idle connection. Only a question is safe to repeat blindly; for bytes the
            # caller asks how much arrived first.
            if reused and not data:
                continue
            raise
        except BaseException:
            hang_up()
            raise
        if response.will_close:
            hang_up()
        return response.status, response.headers, answer


def _drive_put(url, data, content_range, sent=None):
    """One PUT to the session. Returns ("done", file_id) or ("more", bytes Google has).
    Raises DriveRefused when a fresh session is needed, SlateError(status 0/429/5xx) to retry."""
    _check_url(url)
    try:
        # The session already knows the file's type; without one the bytes could be taken for a form.
        status, headers, body = _exchange(
            url, data, {"Content-Range": content_range, "Content-Type": "image/jpeg"}, sent)
    except (URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
        raise SlateError("Could not reach Google Drive. Check your connection and try again.", 0) from exc
    if status == 308:  # "Resume Incomplete": Range says what Google has; none means nothing yet
        have = (headers.get("Range") or "").rpartition("-")[2]
        return "more", int(have) + 1 if have.isdigit() else 0
    if status not in (200, 201):
        reason = _drive_reason(body)
        if status in (404, 410):
            raise DriveRefused("gone", status)
        if reason == "storageQuotaExceeded":
            raise DriveRefused("full", status)
        if reason in _DAILY_LIMITS:
            raise DriveRefused("busy", status)
        retry_as = 429 if status == 403 and reason in _RATE_LIMITS else status
        raise SlateError(f"Google Drive returned HTTP {status}.", retry_as, reason)
    try:
        reply = json.loads(body or b"{}")
    except ValueError as exc:
        raise SlateError("Google Drive sent an unreadable answer.", 502) from exc
    if not reply.get("id"):
        raise SlateError("Google Drive did not name the uploaded file.", 502)
    return "done", str(reply["id"])


def send_to_drive(path, url, chunk, *, resume, pace=None):
    """Sends the file to the session and returns Google's file id. With `resume`, first asks Google
    how much of the file it already has (after a drop, a crash or a restart of the app)."""
    _check_url(url)  # before any retry: a bad address never gets better
    size = path.stat().st_size
    chunk = min(CHUNK_MAX, max(256 * 1024, chunk - chunk % (256 * 1024)))  # Google wants multiples of 256 KiB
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
                    state, value = _drive_put(url, data, f"bytes {offset}-{end - 1}/{size}",
                                              pace.moved if pace else None)
            except DriveRefused:
                raise
            except SlateError as exc:
                tries += 1
                if pace and exc.status in (0, 429):
                    pace.trouble()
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


def _digests(path):
    """(the export manifest's digest, MD5), reading the file once."""
    ours = hashlib.blake2b(digest_size=20)  # as exporter._digest
    md5 = hashlib.md5()  # noqa: S324 - Google Drive reports MD5; it checks the copy, not a secret
    with path.open("rb") as f:
        for block in iter(lambda: f.read(4 << 20), b""):
            ours.update(block)
            md5.update(block)
    return ours.hexdigest(), md5.hexdigest()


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


def _send_copies(cat, key, saved, path, ticket):
    """Makes and stores the two web copies; what `complete` should say about them. Kept with the
    receipt, so carrying on after a stop doesn't make them again."""
    if saved.get("copies"):
        return saved["copies"]
    if not (ticket and ticket.get("thumb") and ticket.get("display")):
        return {}
    if (made := web_copies(path)) is None:
        return {}
    thumb, display, width, height = made
    _put_copy(ticket["thumb"], thumb)
    _put_copy(ticket["display"], display)
    saved["copies"] = {"has_copies": True, "width": width, "height": height}
    cat.put(key, saved)
    return saved["copies"]


def _deliver(cat, token, key, path, saved, ticket, pace=None, helpers=None):
    """Sends one photo to Drive and completes it, restarting the session when Google asks for it.
    The web copies are made by `helpers` while the original is on its way."""
    resume = ticket is None
    url = saved["url"] if resume else ticket["drive_upload_url"]
    chunk = saved.get("chunk") or (ticket or {}).get("chunk_size") or CHUNK_MAX
    copies = None if resume else ticket
    for restarts in range(MAX_RESTARTS + 1):
        reason = None
        try:
            making = helpers.submit(_send_copies, cat, key, saved, path, copies) if helpers else None
            try:
                file_id = send_to_drive(path, url, chunk, resume=resume, pace=pace)
            finally:
                if making and not making.cancel():
                    making.exception()  # let it finish: a restart makes them again with fresh addresses
            extra = making.result() if making and not making.cancelled() else (
                _send_copies(cat, key, saved, path, copies))
            api(token, f"/photos/{saved['id']}/complete", {"drive_file_id": file_id, "md5": saved["md5"], **extra})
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


class _Folders:
    """The booking's folder ids by section, each asked for once even when photos start together."""

    def __init__(self, token, booking_id):
        self._token, self._booking_id = token, booking_id
        self._lock, self._ids = threading.Lock(), {}

    def get(self, section):
        with self._lock:
            if section not in self._ids:
                self._ids[section] = api(self._token, f"/bookings/{self._booking_id}/folder", {"name": section})["id"]
            return self._ids[section]


def _start(cat, token, booking_id, folders, key, item, path, md5):
    """A Drive session for this photo, or None when it is already in the booking's folder."""
    batch = api(token, f"/folders/{folders.get(path.parent.name)}/drive-uploads", {"files": [{
        "filename": path.name, "size_bytes": path.stat().st_size, "content_type": "image/jpeg",
    }]})
    if batch.get("already_there"):
        return None  # same name and size already in that folder: never sent twice
    if not batch["tickets"]:
        raise SlateError(batch["rejected"][0])
    ticket = batch["tickets"][0]
    saved = {"id": ticket["photo_id"], "url": ticket["drive_upload_url"],
             "chunk": ticket["chunk_size"], "md5": md5}
    cat.put(key, saved)
    cat.put(f"slate_photo:{ORIGIN}:{booking_id}:{saved['id']}", {"id": item["id"], "rel": item.get("rel")})
    return saved, ticket


def _upload_one(cat, token, booking_id, folders, item, pace, helpers):
    path = Path(item["path"])
    key = receipt_key(booking_id, item)
    saved = cat.get(key, {})
    if saved.get("done"):
        return
    digest, md5 = _digests(path) if path.is_file() else (None, None)
    if digest != item["digest"]:
        raise SlateError(f"{path.name} changed or is missing. Export fresh gallery JPEGs before uploading.")
    if saved.get("url"):
        try:
            _deliver(cat, token, key, path, saved, None, pace, helpers)  # carry on where the last run stopped
        except SlateError as exc:
            if exc.status != 404 and exc.code != "upload_expired":
                raise
            saved = {}  # Slate no longer has that upload (over a week old): start it afresh
        else:
            saved = {"done": True, "id": saved["id"]}
    if not saved.get("done"):
        # Nothing started yet, or an R2 upload from an older Slate Cull: start it on Drive.
        started = _start(cat, token, booking_id, folders, key, item, path, md5)
        if started is not None:
            _deliver(cat, token, key, path, *started, pace, helpers)
            saved = started[0]
    cat.put(key, {"done": True, "id": saved["id"]} if saved.get("id") else {"done": True})


def upload(cat, token, booking_id, manifest, progress):
    """Sends every photo not yet delivered, several at once. After the first problem no new photo
    starts; the ones on their way finish, and the next run carries on from the receipts."""
    left = [item for item in manifest if not cat.get(receipt_key(booking_id, item), {}).get("done")]
    done = len(manifest) - len(left)
    progress(done)
    if not left:
        return
    folders, pace = _Folders(token, booking_id), Pace()
    stop, lock, errors, queue = threading.Event(), threading.Lock(), [], iter(left)

    def send(helpers):
        nonlocal done
        with contextlib.closing(_HangUp()):
            while pace.take(stop):
                try:
                    with lock:
                        item = next(queue, None)
                    if item is None:
                        stop.set()  # nothing left to start
                        return
                    _upload_one(cat, token, booking_id, folders, item, pace, helpers)
                    with lock:
                        done += 1
                        progress(done)
                except Exception as exc:  # noqa: BLE001 - reported to the studio by the caller
                    errors.append(exc)
                    stop.set()
                    return
                finally:
                    pace.give()

    senders = min(pace.high, len(left))
    with ThreadPoolExecutor(2, "slate-copies") as helpers, ThreadPoolExecutor(senders, "slate-upload") as pool:
        for _ in range(senders):
            pool.submit(send, helpers)
        pool.shutdown(wait=True)  # before the helpers: photos on their way still need them
    if errors:
        raise errors[0]


class _HangUp:
    """Closes this thread's connection to Google when its sending ends."""

    close = staticmethod(hang_up)
