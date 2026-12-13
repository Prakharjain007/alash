"""Upload the verified gallery export through Slate's existing multipart storage pipeline."""

import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from cull.exporter import _digest

ORIGIN = os.environ.get("CULL_SLATE_ORIGIN", "https://app.studioslate.in").rstrip("/")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class SlateError(ValueError):
    def __init__(self, message, status=0, code=""):
        super().__init__(message)
        self.status = status
        self.code = code


def request(req):
    try:
        with build_opener(NoRedirect()).open(req, timeout=45) as response:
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


def _put(url, data):
    target = urlsplit(url)
    local = urlsplit(ORIGIN).hostname in {"127.0.0.1", "localhost"}
    if target.scheme != "https" and not (local and target.scheme == "http"
                                         and target.hostname in {"127.0.0.1", "localhost"}):
        raise SlateError("Slate returned an insecure storage address.")
    part = Request(url, data=data, headers={"Content-Type": "application/octet-stream"}, method="PUT")
    for attempt in range(3):
        try:
            request(part)
            return
        except SlateError as exc:
            if attempt == 2 or (exc.status != 429 and exc.status < 500):
                raise
            time.sleep(2 ** attempt)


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
        if saved:
            try:
                upload_plan = api(token, f"/photos/{saved['id']}/resume", {"upload_token": saved["token"]})
            except SlateError as exc:
                if exc.code != "upload_expired" and exc.status != 404:
                    raise
                saved = {}
            else:
                if upload_plan["completed"]:
                    cat.put(key, {"done": True, "id": saved["id"]})
                    progress(index)
                    continue
        if not saved:
            section = path.parent.name
            if section not in folders:
                folders[section] = api(token, f"/bookings/{booking_id}/folder", {"name": section})["id"]
            batch = api(token, f"/folders/{folders[section]}/uploads", {"files": [{
                "filename": path.name, "size_bytes": path.stat().st_size, "content_type": "image/jpeg",
            }]})
            if not batch["tickets"]:
                raise SlateError(batch["rejected"][0])
            upload_plan = batch["tickets"][0]
            saved = {"id": upload_plan["photo_id"], "token": upload_plan["upload_token"]}
            cat.put(key, saved)
        cat.put(f"slate_photo:{ORIGIN}:{booking_id}:{saved['id']}", {
            "id": item["id"], "rel": item.get("rel"),
        })
        with path.open("rb") as source:
            for part in upload_plan["parts"]:
                source.seek((part["part_number"] - 1) * upload_plan["part_size"])
                _put(part["url"], source.read(upload_plan["part_size"]))
        api(token, f"/photos/{saved['id']}/complete", {"upload_token": saved["token"]})
        cat.put(key, {"done": True, "id": saved["id"]})
        progress(index)
