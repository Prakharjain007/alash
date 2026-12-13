"""The review app's local server. Listens on 127.0.0.1 only and needs a per-launch token, so other
programs or web pages on the computer can't read the photos or change decisions."""

from __future__ import annotations

import io
import hashlib
import json
import os
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlencode, urlsplit
from uuid import UUID

import cv2
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

from cull import (albums, checklist, develop, exporter, final_selection, ingest, people, pipeline, portrait, recovery, scoring, slate_web, story,
                  tether, timeline, updates)
from cull.catalog import Catalog
from cull.media import discover

STATIC = Path(__file__).resolve().parent / "ui"
RECENT = Path.home() / ".studioslate-cull" / "recent.json"
TOKEN = os.environ.get("CULL_TOKEN") or secrets.token_urlsafe(24)  # env: fixed token for development


class State:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.cat: Catalog | None = None
        self.progress = pipeline.Progress()
        self.cancel = threading.Event()
        self.worker: threading.Thread | None = None
        self.export_job: dict = {"running": False}
        self.gallery_job: dict = {"running": False}
        self.slate_token: str | None = None
        self.ingest_progress: dict = {"done": 0, "total": 0, "running": False, "report": None}
        self.tether: tether.Watcher | None = None


state = State()
app = FastAPI(title="Studio Slate Cull", docs_url=None, redoc_url=None)
app.mount("/ui", StaticFiles(directory=STATIC), name="ui")


def cat() -> Catalog:
    if state.cat is None:
        raise HTTPException(409, "Open an event folder first.")
    return state.cat


@app.middleware("http")
async def guard(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api") or path.startswith("/img"):
        given = request.headers.get("x-cull-token") or request.query_params.get("t") or ""
        if not secrets.compare_digest(given, TOKEN):  # exceptions don't become responses in middleware
            return JSONResponse({"detail": "This app only answers itself."}, status_code=403)
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    # Review copies set their own private cache lifetime, so moving through the grid and the big
    # view never downloads the same thumbnail or preview twice. Everything else is never stored.
    if path.startswith("/api") or (path.startswith("/img") and "cache-control" not in response.headers):
        response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    )
    return response


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    # Version the app files by their change time so a browser never runs a stale copy.
    v = int(max((STATIC / n).stat().st_mtime for n in ("app.css", "app.js")))
    from cull.engines import current

    page = (STATIC / "index.html").read_text(encoding="utf-8").replace("{{v}}", str(v))
    from cull import __version__

    return page.replace("{{engine}}", current().label).replace("{{version}}", f"Version {__version__}")


_update_lock = threading.Lock()
_update_job = {"checking": False, "downloading": False, "downloaded": 0}
_update_offer = None
_update_path = None
_update_cache = None
_update_checked = 0


@app.get("/api/updates")
def update_status() -> dict:
    try:
        config = updates.load_config()
    except (OSError, KeyError, ValueError, TypeError):
        return {"enabled": False, "error": "The bundled release settings could not be loaded."}
    with _update_lock:
        offer = {"version": _update_offer.version, "size": _update_offer.size} if _update_offer else None
        return {"enabled": bool(config and updates.target()), "current": config.version if config else None,
                "offer": offer, "ready": _update_path is not None, **_update_job}


@app.post("/api/updates/check")
def check_updates(automatic: bool = False) -> dict:
    global _update_checked
    try:
        config = updates.load_config()
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(503, "The bundled release settings could not be loaded.") from exc
    with _update_lock:
        if not config or not updates.target():
            raise HTTPException(409, "This build has no update channel.")
        if _update_job["checking"] or _update_job["downloading"]:
            return dict(_update_job)
        if automatic and _update_checked and time.monotonic() - _update_checked < 12 * 3600:
            return dict(_update_job)
        _update_checked = time.monotonic()
        _update_job.update(checking=True, error=None)

        def work():
            global _update_offer, _update_path
            try:
                offer = updates.check(config)
                with _update_lock:
                    if offer != _update_offer:
                        _update_path = None
                    _update_offer = offer
            except (OSError, ValueError, TypeError, KeyError):
                with _update_lock:
                    _update_job["error"] = "Could not verify updates. Check your connection and try again."
            finally:
                with _update_lock:
                    _update_job["checking"] = False

        threading.Thread(target=work, daemon=True).start()
        return dict(_update_job)


@app.post("/api/updates/stage")
def download_update() -> dict:
    config = updates.load_config()
    with _update_lock:
        offer = _update_offer
        if not config or not offer or _update_job["checking"]:
            raise HTTPException(409, "Check for an update first.")
        if _update_path is not None or _update_job["downloading"]:
            return dict(_update_job)
        _update_job.update(downloading=True, downloaded=0, error=None)

        def progress(n):
            with _update_lock:
                _update_job["downloaded"] = n

        def work():
            global _update_path, _update_cache
            try:
                if _update_cache is None:
                    _update_cache = tempfile.TemporaryDirectory(prefix="slate-cull-update-")
                path = updates.stage(config, offer, Path(_update_cache.name), progress)
                with _update_lock:
                    _update_path = path
            except (OSError, ValueError, TypeError):
                with _update_lock:
                    _update_job["error"] = "The installer could not be downloaded and verified."
            finally:
                with _update_lock:
                    _update_job["downloading"] = False

        threading.Thread(target=work, daemon=True).start()
        return dict(_update_job)


@app.get("/api/updates/installer")
def update_installer() -> FileResponse:
    with _update_lock:
        path = _update_path
    if path is None or not path.is_file():
        raise HTTPException(409, "Download and verify the installer first.")
    return FileResponse(path, filename=path.name, media_type="application/octet-stream")


_update_lock = threading.Lock()
_update_job = {"checking": False, "downloading": False, "downloaded": 0}
_update_offer = None
_update_path = None
_update_cache = None
_update_checked = 0


@app.get("/api/updates")
def update_status() -> dict:
    try:
        config = updates.load_config()
    except (OSError, KeyError, ValueError, TypeError):
        return {"enabled": False, "error": "The bundled release settings could not be loaded."}
    with _update_lock:
        offer = {"version": _update_offer.version, "size": _update_offer.size} if _update_offer else None
        return {"enabled": bool(config and updates.target()), "current": config.version if config else None,
                "offer": offer, "ready": _update_path is not None, **_update_job}


@app.post("/api/updates/check")
def check_updates(automatic: bool = False) -> dict:
    global _update_checked
    try:
        config = updates.load_config()
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(503, "The bundled release settings could not be loaded.") from exc
    with _update_lock:
        if not config or not updates.target():
            raise HTTPException(409, "This build has no update channel.")
        if _update_job["checking"] or _update_job["downloading"]:
            return dict(_update_job)
        if automatic and _update_checked and time.monotonic() - _update_checked < 12 * 3600:
            return dict(_update_job)
        _update_checked = time.monotonic()
        _update_job.update(checking=True, error=None)

        def work():
            global _update_offer, _update_path
            try:
                offer = updates.check(config)
                with _update_lock:
                    if offer != _update_offer:
                        _update_path = None
                    _update_offer = offer
            except (OSError, ValueError, TypeError, KeyError):
                with _update_lock:
                    _update_job["error"] = "Could not verify updates. Check your connection and try again."
            finally:
                with _update_lock:
                    _update_job["checking"] = False

        threading.Thread(target=work, daemon=True).start()
        return dict(_update_job)


@app.post("/api/updates/stage")
def download_update() -> dict:
    config = updates.load_config()
    with _update_lock:
        offer = _update_offer
        if not config or not offer or _update_job["checking"]:
            raise HTTPException(409, "Check for an update first.")
        if _update_path is not None or _update_job["downloading"]:
            return dict(_update_job)
        _update_job.update(downloading=True, downloaded=0, error=None)

        def progress(n):
            with _update_lock:
                _update_job["downloaded"] = n

        def work():
            global _update_path, _update_cache
            try:
                if _update_cache is None:
                    _update_cache = tempfile.TemporaryDirectory(prefix="slate-cull-update-")
                path = updates.stage(config, offer, Path(_update_cache.name), progress)
                with _update_lock:
                    _update_path = path
            except (OSError, ValueError, TypeError):
                with _update_lock:
                    _update_job["error"] = "The installer could not be downloaded and verified."
            finally:
                with _update_lock:
                    _update_job["downloading"] = False

        threading.Thread(target=work, daemon=True).start()
        return dict(_update_job)


@app.get("/api/updates/installer")
def update_installer() -> FileResponse:
    with _update_lock:
        path = _update_path
    if path is None or not path.is_file():
        raise HTTPException(409, "Download and verify the installer first.")
    return FileResponse(path, filename=path.name, media_type="application/octet-stream")


# --- projects --------------------------------------------------------------------------------


def _recent() -> list[str]:
    try:
        return json.loads(RECENT.read_text())
    except (OSError, ValueError):
        return []


class OpenIn(BaseModel):
    path: str


@app.get("/api/recent")
def recent() -> list[str]:
    saved = recovery.libraries(RECENT.parent)
    return [p for p in _recent() if p in saved or Path(p).is_dir()]


def _remember_event(folder: Path, previous: Path | None = None) -> None:
    items = [str(folder)] + [p for p in _recent() if p != str(folder) and p != str(previous)]
    RECENT.parent.mkdir(parents=True, exist_ok=True)
    temporary = RECENT.with_suffix(".partial")
    temporary.write_text(json.dumps(items[:10]), encoding="utf-8")
    temporary.replace(RECENT)


def _require_idle() -> None:
    if state.gallery_job["running"] or state.export_job["running"] or state.ingest_progress["running"]:
        raise HTTPException(409, "Wait for the active delivery or import to finish.")
    if state.worker and state.worker.is_alive():
        raise HTTPException(409, "Wait for the current analysis to finish or stop it.")


@app.post("/api/pick-folder")
def pick_folder() -> dict:
    """A native folder dialog (run in a helper process: Tk needs its own main thread)."""
    command = [sys.executable]
    if not getattr(sys, "frozen", False):
        command.append(str(Path(__file__).resolve().parents[1] / "run.py"))
    try:
        out = subprocess.run([*command, "--pick-folder"], capture_output=True, text=True,
                             encoding="utf-8", timeout=600, check=True,
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(408, "The folder picker timed out.") from exc
    except (OSError, subprocess.CalledProcessError) as exc:
        raise HTTPException(503, "The folder picker is unavailable. Enter the folder path instead.") from exc
    return {"path": out.stdout.strip()}


@app.post("/api/open")
def open_event(body: OpenIn) -> dict:
    from cull.engines import current

    folder = Path(body.path).expanduser().resolve()
    with state.lock:
        _require_idle()
        try:
            store = recovery.local_store(RECENT.parent, folder, current().name)
        except (OSError, ValueError) as exc:
            raise HTTPException(409, str(exc)) from exc
        online = folder.is_dir()
        if not online and store is None:
            raise HTTPException(404, "The originals are offline. Restore a backup or reconnect the event drive.")
        _stop_tether(save=False)  # a watch belongs to one event; it resumes below if this event had one
        state.cat = Catalog(folder, store=store)
        if not online:
            return summary()
        state.cat.sync_sources(discover(folder))  # count new photos straight away; analysis comes later
        scoring.upgrade_exposure_buckets(state.cat)
        scoring.refresh_review_categories(state.cat)
        final_selection.upgrade(state.cat)
        c = state.cat
        if not c.get("similarity_rules_v3", False) and c.q(
            "SELECT 1 FROM photos WHERE score IS NOT NULL AND features IS NOT NULL LIMIT 1"
        ):
            people.cluster(c)
            scoring.score(c, c.get("profile", "balanced"))
            maximum = final_selection.limit(c)
            if maximum is not None and not c.get("final_people_first", False):
                final_selection.configure(c, maximum, regenerate=True)
            c.put("similarity_rules_v3", True)
        if not c.get("wedding_protection_v1", False) and c.q(
            "SELECT 1 FROM photos WHERE score IS NOT NULL AND features IS NOT NULL LIMIT 1"
        ):
            scoring.score(c, c.get("profile", "balanced"))
        _resume_tether(c)
        _remember_event(folder)
        return summary()


@app.get("/api/summary")
def summary() -> dict:
    return _summary(cat())


UNCATEGORIZED = f"""p.label IS NULL
    AND NOT COALESCE({final_selection.SELECTED}, 0)
    AND COALESCE(json_array_length(p.buckets), 0) = 0"""


def _summary(c: Catalog) -> dict:
    with c.lock:
        counts: dict[str, int] = {}
        rows = c.q(f"""SELECT p.id, p.buckets, p.label, ({UNCATEGORIZED}) AS uncategorized
                      FROM photos p WHERE {final_selection.READY}""")
        hidden = {(r["photo_id"], r["bucket"]) for r in c.q("SELECT * FROM photo_category_hides")}
        for row in rows:
            memberships = set(json.loads(row["buckets"] or "[]"))
            if row["label"]:
                memberships.add(f"my_{row['label']}")
            if row["uncategorized"]:
                memberships.add("undecided")
            for bucket in memberships:
                if (row["id"], bucket) in hidden:
                    continue
                if bucket in ("overexposure", "underexposure") and (row["id"], "exposure") in hidden:
                    continue
                counts[bucket] = counts.get(bucket, 0) + 1
        total = c.q("SELECT COUNT(*) AS n, SUM(error IS NOT NULL) AS e, SUM(analysed = 0) AS todo FROM photos")[0]
        selected = len(final_selection.selected_rows(c))
        counts.update(final=selected, all=total["n"])
        counts.setdefault("undecided", 0)
        counts["exposure"] = sum(counts.get(bucket, 0) for bucket in ("exposure", "overexposure", "underexposure"))
        return {
            "folder": str(c.folder),
            "name": c.folder.name,
            "booking_link": c.get("booking_link"),
            "originals_online": c.folder.is_dir(),
            "local_catalog": c.dir.parent == RECENT.parent / "catalogs",
            "photos": total["n"],
            "errors": total["e"] or 0,
            "pending": total["todo"] or 0,
            "analysed": len(rows),
            "counts": counts,
            "profile": c.get("profile", "balanced"),
            "taste_blend": c.get("taste_blend", 0.0),
            "keepers": selected,
            "final_count": selected,
            "final_limit": final_selection.limit(c),
            "final_people_first": bool(c.get("final_people_first", False)),
            "criteria": final_selection.criteria(c),
        }


class BookingLinkIn(BaseModel):
    url: str = Field(max_length=2048)


@app.put("/api/booking-link")
def booking_link(body: BookingLinkIn) -> dict:
    url = body.url.strip()
    normalized = None
    if url:
        try:
            parsed = urlsplit(url)
            host, port = parsed.hostname, parsed.port
            parts = parsed.path.strip("/").split("/")
            local = host in {"localhost", "127.0.0.1"}
            supported = (local and parsed.scheme in {"http", "https"}) or (
                host in {"app.studioslate.in", "studioslate.in"} and parsed.scheme == "https" and port in {None, 443}
            )
            if parsed.username or parsed.password or not supported or len(parts) != 2 or parts[0] != "bookings":
                raise ValueError
            booking = UUID(parts[1])
            origin = f"{parsed.scheme}://{host}" + (f":{port}" if port else "")
            normalized = f"{origin}/bookings/{booking}?tab=photos"
        except ValueError as exc:
            raise HTTPException(422, "Paste the Photos link from a Studio Slate booking.") from exc
    cat().put("booking_link", normalized)
    return {"url": normalized}


class CatalogBackupIn(BaseModel):
    folder: str = Field(min_length=1)
    include_previews: bool = True


@app.post("/api/catalog-backup")
def catalog_backup(body: CatalogBackupIn) -> dict:
    c = cat()
    try:
        output = c.backup_to(Path(body.folder).expanduser(), body.include_previews)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (OSError, sqlite3.Error) as exc:
        raise HTTPException(409, f"Catalog backup failed: {exc}") from exc
    return {"path": str(output)}


class CatalogRestoreIn(BaseModel):
    backup: str = Field(min_length=1)
    folder: str = Field(min_length=1)
    replace_registration: bool = False


@app.post("/api/catalog-restore")
def restore_catalog(body: CatalogRestoreIn) -> dict:
    from cull.engines import current

    folder = Path(body.folder).expanduser()
    if not folder.is_absolute():
        raise HTTPException(422, "Enter an absolute path for the originals, even if they are offline.")
    folder = folder.resolve()
    with state.lock:
        _require_idle()
        try:
            home = RECENT.parent
            engine = current().name
            if str(folder) in recovery.libraries(home) and not body.replace_registration:
                raise ValueError("This event already has a local catalog. Confirm that the restored copy should open in its place.")
            store, previews = recovery.restore(home, Path(body.backup).expanduser(), engine)
            restored = Catalog(folder, store=store)
            matches = recovery.check_originals(restored, folder) if folder.is_dir() else None
            if matches and (matches["different"] or (matches["missing"] and not matches["matched"])):
                raise ValueError("These originals do not match the backup. Enter the correct event folder.")
            _stop_tether(save=False)
            recovery.remember(home, folder, store, engine)
            state.cat = restored
            _remember_event(folder)
            return _summary(restored) | {"restored_previews": previews}
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(422, str(exc)) from exc


@app.post("/api/catalog-keep-offline")
def keep_catalog_offline() -> dict:
    with state.lock:
        _require_idle()
        c = cat()
        home = RECENT.parent
        if c.dir.parent == home / "catalogs":
            return _summary(c)
        _stop_tether(save=False)
        home.mkdir(parents=True, exist_ok=True)
        try:
            with tempfile.TemporaryDirectory(prefix="portable-", dir=home) as temporary:
                backup = c.backup_to(Path(temporary), True)
                store, _ = recovery.restore(home, backup, c.engine.name)
            recovery.remember(home, c.folder, store, c.engine.name)
            state.cat = Catalog(c.folder, store=store)
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(409, str(exc)) from exc
        _resume_tether(state.cat)
        _remember_event(c.folder)
        return _summary(state.cat)


@app.post("/api/catalog-relink")
def relink_catalog(body: OpenIn) -> dict:
    folder = Path(body.path).expanduser().resolve()
    with state.lock:
        _require_idle()
        c = cat()
        home = RECENT.parent
        if c.dir.parent != home / "catalogs":
            raise HTTPException(409, "Keep the catalog offline or restore its backup before relinking.")
        if not folder.is_dir():
            raise HTTPException(404, "Reconnect the originals and choose their folder.")
        try:
            if (folder != c.folder and recovery.local_store(home, folder, c.engine.name)):
                raise ValueError("Another catalog already uses this folder.")
            matches = recovery.check_originals(c, folder)
            if matches["different"] or not matches["matched"]:
                raise ValueError("Matching event files were not verified. Check the original folder.")
            _stop_tether(save=False)
            previous = c.folder
            recovery.remember(home, folder, c.dir, c.engine.name, previous)
            c.folder = folder
            _remember_event(folder, previous)
            return _summary(c) | {"relink": matches}
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(422, str(exc)) from exc


@app.get("/api/export-preflight")
def export_preflight() -> dict:
    c = cat()
    root = c.folder.resolve()
    missing = []
    for row in exporter.keepers(c, use_ai=False):
        for rel in filter(None, (row["rel"], row["raw_rel"])):
            path = (root / rel).resolve()
            if not path.is_relative_to(root) or not path.is_file():
                missing.append(rel)
    result = {"missing": missing}
    if items := c.get("shot_checklist", []):
        result["coverage_open"] = [row["title"] for row in checklist.review(c, items, {}) if row["status"] != "Confirmed"]
    return result


class ShotItem(BaseModel):
    id: UUID
    title: str = Field(min_length=1, max_length=160)
    function: str = Field("", max_length=32)
    crew: str = Field("", max_length=120)
    due: str | None = Field(None, max_length=40)
    confirmed_by_studio: bool = False
    confirmed_by_couple: bool = False
    people: list[int] = Field(default_factory=list, max_length=20)


class ShotChecklist(BaseModel):
    items: list[ShotItem] = Field(max_length=100)


class ShotEvidence(BaseModel):
    photo: int | None = None
    file: str | None = Field(None, max_length=1000)


def _booking_for_checklist(c: Catalog) -> str:
    try:
        return str(UUID(urlsplit(c.get("booking_link") or "").path.rsplit("/", 1)[-1]))
    except ValueError as exc:
        raise HTTPException(409, "Link a Slate booking in Review and export first.") from exc


@app.get("/api/shot-checklist")
def shot_checklist() -> dict:
    c = cat()
    return {"items": checklist.review(c, c.get("shot_checklist", []), c.get("shot_delivery", {})),
            "delivery_checked": c.get("shot_delivery_checked"),
            "template": checklist.TEMPLATE, "people": [
                dict(row) for row in c.q("SELECT id, name FROM people WHERE name IS NOT NULL ORDER BY name")]}


@app.put("/api/shot-checklist")
def save_shot_checklist(body: ShotChecklist) -> dict:
    c = cat()
    ids = {str(item.id) for item in body.items}
    if len(ids) != len(body.items):
        raise HTTPException(422, "Checklist items must be unique.")
    with c.lock:
        previous = {item["id"]: item for item in c.get("shot_checklist", [])}
        entries = []
        evidence = c.get("shot_evidence", {})
        for item in body.items:
            data = item.model_dump(mode="json")
            old = previous.get(data["id"], {})
            if (old.get("title"), old.get("function"), old.get("people")) != (data["title"], data["function"], data["people"]):
                evidence.pop(data["id"], None)
            data["confirmed_by_couple"] = old.get("confirmed_by_couple", False) and old.get("title") == data["title"]
            data["remote_captured"] = old.get("remote_captured", False)
            entries.append(data)
        c.put("shot_checklist", entries)
        c.put("shot_evidence", {key: pid for key, pid in evidence.items() if key in ids})
    return shot_checklist()


@app.put("/api/shot-checklist/{item_id}/evidence")
def save_shot_evidence(item_id: UUID, body: ShotEvidence) -> dict:
    c = cat()
    with c.lock:
        key = str(item_id)
        if key not in {item["id"] for item in c.get("shot_checklist", [])}:
            raise HTTPException(404, "Checklist item not found.")
        evidence = c.get("shot_evidence", {})
        if body.photo is not None or body.file:
            rows = c.q("SELECT id FROM photos WHERE analysed > 0 AND error IS NULL AND "
                       + ("id=?" if body.photo is not None else "rel=?"),
                       (body.photo if body.photo is not None else body.file,))
            if not rows:
                raise HTTPException(422, "Choose a photo from the review, or enter its event-relative path.")
            evidence[key] = rows[0]["id"]
        else:
            evidence.pop(key, None)
        c.put("shot_evidence", evidence)
    if state.slate_token and c.get("booking_link"):
        booking = _booking_for_checklist(c)
        if c.get(f"shot_revision:{booking}") is not None:
            try:
                return sync_shot_checklist(send=True)
            except HTTPException as exc:
                return shot_checklist() | {"notice": "Evidence saved here. Booking sync needs attention: " + str(exc.detail)}
    return shot_checklist()


@app.post("/api/shot-checklist/sync")
def sync_shot_checklist(send: bool = False) -> dict:
    c = cat()
    booking = _booking_for_checklist(c)
    token = state.slate_token
    if not token:
        raise HTTPException(401, "Connect Slate web in Review and export first.")
    items = c.get("shot_checklist", [])
    path = f"/bookings/{booking}/checklist"
    local = {item["id"]: item for item in items}
    try:
        if send:
            revision = c.get(f"shot_revision:{booking}", 0)
            rows = checklist.review(c, items, {})
            shared = [{
                key: row[key] for key in ("id", "title", "function", "crew", "due",
                                          "confirmed_by_studio", "confirmed_by_couple")
            } | {"captured": bool(row["proof"] or row.get("remote_captured")),
                 "selected": bool(row["proof"] and row["proof"]["selected"])}
                      for row in rows]
            remote = slate_web.api(token, path, {"revision": revision, "items": shared})
        else:
            remote = slate_web.api(token, path)
        merged = []
        for item in remote["items"]:
            prior = local.get(item["id"], {})
            if prior.get("title") != item["title"] or prior.get("function") != item["function"]:
                evidence = c.get("shot_evidence", {})
                evidence.pop(item["id"], None)
                c.put("shot_evidence", evidence)
            merged.append({key: value for key, value in item.items() if key not in ("captured", "selected")}
                          | {"people": prior.get("people", []),
                             "remote_captured": prior.get("remote_captured", False) if send else item["captured"]})
        if not send:
            merged.extend(item for item in items if item["id"] not in {entry["id"] for entry in merged})
        c.put("shot_checklist", merged)
        c.put(f"shot_revision:{booking}", remote["revision"])
    except slate_web.SlateError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    return shot_checklist()


@app.post("/api/shot-checklist/delivery")
def check_shot_delivery() -> dict:
    c = cat()
    booking = _booking_for_checklist(c)
    token = state.slate_token
    if not token:
        raise HTTPException(401, "Connect Slate web before verifying gallery visibility.")
    evidence = set(c.get("shot_evidence", {}).values())
    delivery: dict[str, str] = {}
    receipt_ids = {}
    for item in c.get("gallery_export", {}).get("manifest", []):
        if item["id"] not in evidence:
            continue
        receipt = c.get(slate_web.receipt_key(booking, item), {})
        if receipt.get("done") and receipt.get("id"):
            receipt_ids[receipt["id"]] = str(item["id"])
        elif receipt.get("done"):
            delivery[str(item["id"])] = "uploaded; visibility unavailable for this older upload"
        else:
            delivery[str(item["id"])] = "exported; upload unverified"
    try:
        if receipt_ids:
            remote = slate_web.api(token, f"/bookings/{booking}/delivery-status", {"ids": list(receipt_ids)})
            for photo in remote:
                delivery[receipt_ids[photo["id"]]] = photo["status"]
            for pid in receipt_ids.values():
                delivery.setdefault(pid, "missing from the booking gallery")
    except slate_web.SlateError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    c.put("shot_delivery", delivery)
    c.put("shot_delivery_checked", time.time())
    return shot_checklist()


class FinalSelectionIn(BaseModel):
    limit: int = Field(ge=1, strict=True)
    populate: bool = True
    people_first: bool = False


class FinalDecisionIn(BaseModel):
    selected: bool
    bucket: str | None = None


class HideCategoryIn(BaseModel):
    bucket: str


def _check_review_bucket(bucket: str) -> None:
    if bucket not in final_selection.REVIEW_BUCKETS:
        raise HTTPException(422, "Choose a review category. All Photos stays intact.")


@app.post("/api/final-selection")
def configure_final(body: FinalSelectionIn) -> dict:
    with state.lock:
        c = cat()
        busy = bool(state.worker and state.worker.is_alive())
        if busy:
            raise HTTPException(409, "Wait for analysis to finish before changing the selection limit.")
        try:
            final_selection.configure(c, body.limit, body.populate, people_first=body.people_first)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        return _summary(c)


@app.post("/api/final-selection/{pid}")
def final_decision(pid: int, body: FinalDecisionIn) -> dict:
    if body.bucket is not None:
        _check_review_bucket(body.bucket)
    with state.lock:
        c = cat()
        with c.lock:
            if final_selection.limit(c) is None:
                raise HTTPException(409, "Set a limit for Final Selection first.")
            _decide(c, [pid], label="pick" if body.selected else None,
                    hide_bucket=body.bucket if body.selected else None)
            return _summary(c)


@app.post("/api/categories/{pid}/hide")
def hide_category(pid: int, body: HideCategoryIn) -> dict:
    _check_review_bucket(body.bucket)
    with state.lock:
        c = cat()
        try:
            final_selection.hide(c, pid, body.bucket)
        except LookupError as exc:
            raise HTTPException(404, str(exc)) from exc
        return _summary(c)


# --- analysis --------------------------------------------------------------------------------


class AnalyseIn(BaseModel):
    profile: str = Field("balanced", pattern="^(conservative|balanced|aggressive)$")
    eco: bool = False
    retry_failed: bool = False


@app.post("/api/analyse")
def analyse(body: AnalyseIn) -> dict:
    with state.lock:
        c = cat()
        if not c.folder.is_dir():
            raise HTTPException(409, "Reconnect or relink the originals before analysing.")
        if state.worker and state.worker.is_alive():
            raise HTTPException(409, "Already analysing.")
        state.cancel.clear()
        progress = state.progress = pipeline.Progress()

        def work() -> None:
            try:
                pipeline.run(c, progress, state.cancel, body.profile, body.eco, retry_failed=body.retry_failed)
            except Exception as exc:
                progress.stage = "error"
                progress.message = f"Analysis stopped: {exc}"

        state.worker = threading.Thread(target=work, daemon=True)
        state.worker.start()
    return {"started": True}


@app.post("/api/stop")
def stop() -> dict:
    state.cancel.set()
    return {"stopping": True}


@app.get("/api/progress")
def progress() -> dict:
    p = state.progress
    return {k: getattr(p, k) for k in ("stage", "done", "total", "errors", "workers", "message", "per_second", "timings")} | {
        "running": bool(state.worker and state.worker.is_alive())}


@app.post("/api/rescore")
def rescore(body: AnalyseIn) -> dict:
    pipeline.finish(cat(), pipeline.Progress(), body.profile)
    return summary()


class CriteriaIn(BaseModel):
    framing: bool | None = None
    no_subject: bool | None = None
    cover_people: bool | None = None
    shot_mix: bool | None = None


@app.put("/api/criteria")
def set_criteria(body: CriteriaIn) -> dict:
    """Switch cull criteria for this event. Flags update at once; album coverage applies on rebuild."""
    c = cat()
    with state.lock:
        if state.worker and state.worker.is_alive():
            raise HTTPException(409, "Wait for the analysis to finish.")
        before = final_selection.criteria(c)
        after = before | {key: value for key, value in body.model_dump().items() if value is not None}
        c.put("criteria", after)
        if c.q("SELECT 1 FROM photos WHERE score IS NOT NULL LIMIT 1") and any(
                before[key] != after[key] for key in ("framing", "no_subject")):
            scoring.score(c, c.get("profile", "balanced"))
    return summary()


@app.post("/api/learn")
def learn() -> dict:
    """Teaches the photographer's taste from this event's picks and rejects, then rescores."""
    c = cat()
    result = scoring.learn(c)
    scoring.score(c, c.get("profile", "balanced"))
    return result


# --- photos ----------------------------------------------------------------------------------

ROW = f"""SELECT p.id, p.rel, p.raw_rel, p.camera, p.captured, p.burst, p.moment, p.chapter, p.duplicate_of,
         CASE WHEN {final_selection.READY} THEN p.score END AS score,
         CASE WHEN {final_selection.READY} THEN p.ai_label END AS ai_label,
         p.label, p.rating, p.color,
         CASE WHEN {final_selection.READY} THEN p.buckets END AS buckets,
         CASE WHEN {final_selection.READY} THEN p.reason END AS reason,
         p.width, p.height, p.error, p.analysed, p.shot, p.pick_tags,
         ({final_selection.READY} AND {final_selection.SELECTED}) AS final_selected,
         (SELECT COUNT(*) FROM faces f WHERE f.photo_id = p.id) AS faces
         FROM photos p WHERE {final_selection.READY}"""
ALL_ROWS = ROW.removesuffix(final_selection.READY) + "1 = 1"


def _rows(sql: str, args: list) -> list[dict]:
    c = cat()
    # Same result as timeline.corrected_times, for the returned rows only (the big view asks for
    # a burst at a time; reading every photo's time for it made each arrow key slow).
    offsets = {r["camera"]: r["offset"] or 0.0 for r in c.q("SELECT camera, offset FROM cameras")}
    out = []
    for r in c.q(sql, args):
        d = dict(r)
        d["buckets"] = json.loads(d["buckets"] or "[]")
        d["final_selected"] = bool(d["final_selected"])
        d["pick_tags"] = json.loads(d["pick_tags"] or "[]") if d["final_selected"] else []
        ready = d["error"] is None and (d["analysed"] or 0) > 0
        d["time"] = (d["captured"] or 0.0) + offsets.get(d["camera"], 0.0) if ready else d["captured"]
        d["name"] = Path(d["rel"]).name
        out.append(d)
    out.sort(key=lambda d: (d["time"] is None, d["time"] or 0, d["rel"]))
    return out


@app.get("/api/photos")
def photos(bucket: str | None = None, person: int | None = None, chapter: int | None = None,
           camera: str | None = None) -> list[dict]:
    sql, args = (ALL_ROWS if bucket in (None, "all") else ROW), []
    if bucket == "final":
        sql += f" AND {final_selection.SELECTED}"
    elif bucket == "my_pick":
        sql += " AND p.label = 'pick'"
    elif bucket == "my_reject":
        sql += " AND p.label = 'reject'"
    elif bucket == "undecided":
        sql += f" AND ({UNCATEGORIZED})"
    elif bucket == "exposure":
        sql += """ AND EXISTS (SELECT 1 FROM json_each(p.buckets) AS flag
                   WHERE flag.value IN ('exposure', 'overexposure', 'underexposure')
                   AND NOT EXISTS (SELECT 1 FROM photo_category_hides h
                                   WHERE h.photo_id = p.id AND h.bucket = flag.value))"""
    elif bucket not in (None, "all"):
        _check_review_bucket(bucket)
        sql += " AND EXISTS (SELECT 1 FROM json_each(p.buckets) WHERE value = ?)"
        args.append(bucket)
    if bucket not in (None, "all", "final"):
        sql += """ AND NOT EXISTS (
            SELECT 1 FROM photo_category_hides h WHERE h.photo_id = p.id AND h.bucket IN (?, ?)
        )"""
        args.extend((bucket, "exposure" if bucket in ("overexposure", "underexposure") else bucket))
    if person is not None:
        sql += " AND p.id IN (SELECT photo_id FROM faces WHERE person_id = ?)"
        args.append(person)
    if chapter is not None:
        sql += " AND p.chapter = ?"
        args.append(chapter)
    if camera:
        sql += " AND p.camera = ?"
        args.append(camera)
    return _rows(sql, args)


@app.get("/api/photo/{pid}")
def photo(pid: int) -> dict:
    c = cat()
    rows = c.q(
        f"SELECT p.*, ({final_selection.READY} AND {final_selection.SELECTED}) AS final_selected FROM photos p WHERE id=?",
        (pid,),
    )
    if not rows:
        raise HTTPException(404, "Photo not found.")
    r = dict(rows[0])
    faces = [dict(f) | {"box": json.loads(f["box"])} for f in c.q(
        """SELECT f.id, f.box, f.size, f.blink, f.speech, f.smile, f.gaze_away, f.sharpness, f.person_id,
           pe.name AS person, pe.vip FROM faces f LEFT JOIN people pe ON pe.id = f.person_id
           WHERE f.photo_id=? ORDER BY f.size DESC""", (pid,))]
    burst = [d["id"] for d in _rows(ROW + " AND p.burst = ?", [r["burst"]])] if r["burst"] else [pid]
    moment = [d["id"] for d in _rows(ROW + " AND p.moment = ?", [r["moment"]])] if r["moment"] else [pid]
    reference = r["duplicate_of"] or pid
    similar = [d["id"] for d in _rows(ROW + " AND (p.id=? OR p.duplicate_of=?)", [reference, reference])]
    ready = bool(r["analysed"] and r["error"] is None)
    return {
        "id": pid, "rel": r["rel"], "raw_rel": r["raw_rel"], "camera": r["camera"], "lens": r["lens"],
        "iso": r["iso"], "exposure": r["exposure"], "features": json.loads(r["features"] or "{}"),
        "faces": faces, "burst": burst, "moment": moment, "similar": similar, "reason": r["reason"],
        "buckets": json.loads(r["buckets"] or "[]") if ready else [],
        "ai_label": r["ai_label"] if ready else None, "score": r["score"] if ready else None,
        "final_selected": bool(r["final_selected"]), "analysed": r["analysed"], "error": r["error"],
        "shot": r["shot"] if ready else None,
        "pick_tags": json.loads(r["pick_tags"] or "[]") if r["final_selected"] else [],
    }


@app.get("/img/face/{face_id}")
def face_crop(face_id: int, eyes: bool = Query(False)) -> Response:
    """A face (or just its eyes) cropped from the preview, for checking focus and blinks at 100%."""
    c = cat()
    rows = c.q("SELECT photo_id, box FROM faces WHERE id=?", (face_id,))
    if not rows:
        raise HTTPException(404)
    img = cv2.imread(str(c.cache_path(rows[0]["photo_id"], "preview")))
    if img is None:
        raise HTTPException(404)
    x, y, w, h = json.loads(rows[0]["box"])
    if eyes:
        y0, y1, x0, x1 = y + int(h * 0.15), y + int(h * 0.55), x - int(w * 0.05), x + int(w * 1.05)
    else:
        pad = int(max(w, h) * 0.25)
        y0, y1, x0, x1 = y - pad, y + h + pad, x - pad, x + w + pad
    crop = img[max(0, y0): max(1, y1), max(0, x0): max(1, x1)]
    if crop.size == 0:
        raise HTTPException(404)
    scale = 320 / max(crop.shape[:2])
    crop = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA)
    ok, buf = cv2.imencode(".webp", crop, [cv2.IMWRITE_WEBP_QUALITY, 85])
    return Response(buf.tobytes(), media_type="image/webp")


@app.get("/img/{pid}/{kind}")
def image(pid: int, kind: str) -> FileResponse:
    if kind not in ("thumb", "preview"):
        raise HTTPException(404)
    path = cat().cache_path(pid, kind)
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


Unit = Annotated[float, Field(ge=0, le=1)]
Crop = Literal["original", "3:2", "4:5", "1:1", "16:9"]


class FaceEffect(BaseModel):
    box: tuple[Unit, Unit, Unit, Unit]
    light: int = Field(0, ge=-100, le=100)
    eyes: int = Field(0, ge=0, le=100)


class PortraitSettings(BaseModel):
    fine: int = Field(14, ge=0, le=100)
    medium: int = Field(42, ge=0, le=100)
    broad: int = Field(27, ge=0, le=100)
    protection: int = Field(78, ge=0, le=100)
    feather: int = Field(50, ge=0, le=100)
    opacity: int = Field(70, ge=0, le=100)
    brightness: int = Field(0, ge=-100, le=100)
    warmth: int = Field(0, ge=-100, le=100)
    contrast: int = Field(0, ge=-100, le=100)
    face_box: tuple[Unit, Unit, Unit, Unit] | None = None


class DevelopIn(BaseModel):
    exposure: float = Field(0, ge=-2, le=2)
    warmth: int = Field(0, ge=-30, le=30)
    skin: int = Field(0, ge=0, le=100)
    contrast: int = Field(0, ge=-100, le=100)
    highlights: int = Field(0, ge=-100, le=100)
    shadows: int = Field(0, ge=-100, le=100)
    saturation: int = Field(0, ge=-100, le=100)
    crop: Crop = "original"
    face_crop: bool = False
    spots: list[tuple[Unit, Unit] | tuple[Unit, Unit, Annotated[float, Field(gt=0, le=0.035)]]] = Field(
        default_factory=list, max_length=20
    )
    background: int = Field(0, ge=0, le=100)
    background_colour: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    background_asset: str | None = Field(None, pattern=r"^[0-9a-f]{64}$")
    cutout: bool = False
    face_effects: list[FaceEffect] = Field(default_factory=list, max_length=50)
    portrait_settings: PortraitSettings | None = None
    edit_modes: list[Literal["edit", "retouch"]] | None = Field(None, max_length=2)


def _develop_source(c: Catalog, pid: int) -> Path:
    rows = c.q("SELECT rel FROM photos WHERE id = ?", (pid,))
    if not rows:
        raise HTTPException(404, "Photo not found.")
    folder = c.folder.resolve()
    source = (folder / rows[0]["rel"]).resolve()
    if not source.is_relative_to(folder) or not source.is_file():
        raise HTTPException(404, "The original photo is unavailable.")
    return source


@app.get("/api/develop/{pid}")
def develop_options(pid: int) -> dict:
    c = cat()
    source = _develop_source(c, pid)
    try:
        with Image.open(c.cache_path(pid, "preview")) as preview:
            image = preview.convert("RGB")
            exposure, warmth = develop.suggest(image)
            faces = exporter.face_boxes(c, pid, preview.size)
    except OSError as exc:
        raise HTTPException(409, "Analyse this photo before editing.") from exc
    edits = exporter.photo_recipes(c, pid)
    batch = c.get("batch_edit")
    defaults = None
    if batch:
        camera = c.q("SELECT camera FROM photos WHERE id=?", (pid,))[0]["camera"]
        defaults = {**exporter.resolved_tone(c, image, batch["look"], camera, batch["auto_tone"]),
                    "crop": batch["crop"], "face_crop": batch["face_crop"], "skin": batch["skin"],
                    "portrait_settings": portrait.PRESETS.get(batch.get("portrait_preset"))}
    return {"name": source.name, "exposure": exposure, "warmth": warmth, "faces": faces[:50],
            "retouch": develop.MASK.is_file(), "saved": edits.get(pid), "defaults": defaults,
            "portrait_presets": portrait.PRESETS}


class LookIn(BaseModel):
    name: str = Field("Neutral", min_length=1, max_length=50)


class StyleIn(DevelopIn):
    name: str = Field("", max_length=50)


@app.get("/api/edit-styles")
def edit_styles() -> dict:
    c = cat()
    styles = exporter.style_data(c)
    return {"built_in": list(develop.LOOKS), "saved": sorted(styles["presets"]), "examples": len(styles["examples"]),
            "portrait_presets": list(portrait.PRESETS)}


@app.get("/api/edit-backgrounds")
def edit_backgrounds() -> list[dict]:
    return [dict(row) for row in cat().q("SELECT id, name FROM edit_backgrounds ORDER BY name")]


@app.post("/api/edit-backgrounds")
async def add_edit_background(request: Request, name: str = Query("Background", min_length=1, max_length=100)) -> dict:
    c = cat()
    content = io.BytesIO()
    async for chunk in request.stream():
        if content.tell() + len(chunk) > 20 * 1024 ** 2:
            raise HTTPException(413, "Background images can be up to 20 MB.")
        content.write(chunk)
    from starlette.concurrency import run_in_threadpool

    def prepare():
        try:
            content.seek(0)
            with Image.open(content, formats=["JPEG", "PNG", "WEBP"]) as source:
                if source.width * source.height > 40_000_000:
                    raise ValueError("Background dimensions exceed the supported size.")
                source.draft("RGB", (3072, 3072))
                image = ImageOps.exif_transpose(source).convert("RGB")
                image.thumbnail((3072, 3072), Image.Resampling.LANCZOS)
                output = io.BytesIO()
                image.save(output, "JPEG", quality=95)
                return output.getvalue()
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            raise HTTPException(422, "Choose a readable JPEG, PNG or WebP background under 40 megapixels.") from exc

    data = await run_in_threadpool(prepare)
    identity = hashlib.sha256(data).hexdigest()
    with c.lock:
        if c is not cat():
            raise HTTPException(409, "The event changed while importing the background.")
        if not c.q("SELECT id FROM edit_backgrounds WHERE id=?", (identity,)):
            if c.q("SELECT COUNT(*) AS total FROM edit_backgrounds")[0]["total"] >= 20:
                raise HTTPException(422, "This event already has 20 saved backgrounds.")
            c.x("INSERT INTO edit_backgrounds(id, name, image) VALUES (?, ?, ?)", (identity, name, data))
    return {"id": identity}


@app.post("/api/develop/{pid}/look")
def preview_look(pid: int, body: LookIn) -> dict:
    c = cat()
    _develop_source(c, pid)
    styles = exporter.style_data(c)
    if body.name not in {"learned", *develop.LOOKS, *styles["presets"]}:
        raise HTTPException(404, "This look is unavailable.")
    camera = c.q("SELECT camera FROM photos WHERE id=?", (pid,))[0]["camera"]
    with Image.open(c.cache_path(pid, "preview")) as preview:
        return exporter.resolved_tone(c, preview.convert("RGB"), body.name, camera, styles=styles)


@app.post("/api/develop/{pid}/style")
def remember_style(pid: int, body: StyleIn) -> dict:
    c = cat()
    _develop_source(c, pid)
    name = body.name.strip()
    if name.casefold() in {item.casefold() for item in ("learned", *develop.LOOKS)}:
        raise HTTPException(422, "Choose a different look name.")
    with Image.open(c.cache_path(pid, "preview")) as preview:
        exposure, warmth = develop.suggest(preview.convert("RGB"))
    camera = c.q("SELECT camera FROM photos WHERE id=?", (pid,))[0]["camera"]
    offsets = [round(body.exposure - exposure, 2), body.warmth - warmth, body.contrast,
               body.highlights, body.shadows, body.saturation]
    with c.lock:
        styles = exporter.style_data(c)
        if name:
            if name not in styles["presets"] and len(styles["presets"]) >= 100:
                raise HTTPException(422, "This event already has 100 saved looks.")
            styles["presets"][name] = offsets
        else:
            examples = styles["examples"]
            examples.pop(str(pid), None)
            if len(examples) >= 100:
                examples.pop(next(iter(examples)))
            examples[str(pid)] = {"camera": camera, "exposure": exposure, "warmth": warmth, "offsets": offsets}
        c.put("edit_styles", styles)
    return edit_styles()


@app.delete("/api/develop/{pid}/style")
def forget_style(pid: int) -> dict:
    c = cat()
    with c.lock:
        styles = exporter.style_data(c)
        styles["examples"].pop(str(pid), None)
        c.put("edit_styles", styles)
    return edit_styles()


@app.get("/api/develop/{pid}/spots")
def suggest_spots(pid: int) -> dict:
    c = cat()
    _develop_source(c, pid)
    try:
        with Image.open(c.cache_path(pid, "preview")) as preview:
            points = develop.spot_suggestions(preview.convert("RGB"), exporter.face_boxes(c, pid, preview.size))
    except (OSError, RuntimeError, ValueError) as exc:
        raise HTTPException(422, "Could not check facial skin for spots.") from exc
    return {"spots": points}


@app.put("/api/develop/{pid}/recipe")
def save_edit(pid: int, body: DevelopIn) -> dict:
    c = cat()
    _develop_source(c, pid)
    if exporter.requires_mask(body.model_dump()) and not develop.MASK.is_file():
        raise HTTPException(503, "The segmentation model is missing.")
    if body.background_asset and not c.q("SELECT id FROM edit_backgrounds WHERE id=?", (body.background_asset,)):
        raise HTTPException(404, "This background is unavailable.")
    c.x("""INSERT INTO photo_edits(photo_id, exposure, warmth, skin, extra) VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(photo_id) DO UPDATE SET exposure=excluded.exposure, warmth=excluded.warmth,
           skin=excluded.skin, extra=excluded.extra""",
        (pid, body.exposure, body.warmth, body.skin,
         body.model_dump_json(exclude={"exposure", "warmth", "skin"}, exclude_defaults=True)))
    return {"saved": True}


@app.delete("/api/develop/{pid}/recipe")
def clear_edit(pid: int) -> dict:
    c = cat()
    _develop_source(c, pid)
    c.x("DELETE FROM photo_edits WHERE photo_id=?", (pid,))
    return {"saved": False}


@app.post("/api/develop/{pid}")
def develop_photo(pid: int, body: DevelopIn, full_size: bool = False, skin_mask: bool = False) -> Response:
    c = cat()
    source = _develop_source(c, pid)
    recipe = body.model_dump(exclude={"edit_modes"})
    if exporter.requires_mask(recipe) and not develop.MASK.is_file():
        raise HTTPException(503, "The segmentation model is missing.")
    try:
        if full_size:
            photo = develop.load_original(source)
        else:
            with Image.open(c.cache_path(pid, "preview")) as preview:
                photo = preview.convert("RGB")
                photo.thumbnail((1400, 1400))
        profile = photo.info.get("icc_profile")
        if skin_mask and body.portrait_settings:
            result = develop.portrait_retouch(photo, recipe["portrait_settings"],
                                              exporter.recipe_faces(c, pid, recipe), overlay=True)
        else:
            result = exporter.render_photo(c, pid, photo, recipe)
        out = io.BytesIO()
        image_format = "PNG" if result.mode == "RGBA" else "JPEG"
        develop.save_render(result, out, image_format, 95 if full_size else 88, profile)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (OSError, RuntimeError) as exc:
        raise HTTPException(422, "Could not render this photo. Check that the source and model are readable.") from exc
    return Response(out.getvalue(), media_type=f"image/{image_format.lower()}", headers={"Cache-Control": "no-store"})


class DecideIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=20000)
    label: str | None = Field("keep", pattern="^(pick|reject|keep)$")
    rating: int | None = Field(None, ge=0, le=5)
    color: str | None = Field("keep", pattern="^(red|yellow|green|blue|purple|none|keep)$")
    clear: bool = False


def _decide(c: Catalog, ids: list[int], **changes) -> None:
    try:
        c.decide(ids, **changes)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post("/api/decide")
def decide(body: DecideIn) -> dict:
    label = None if body.clear else body.label
    color = None if body.color == "none" else body.color
    _decide(cat(), body.ids, label=label, rating=body.rating, color=color)
    return {"ok": True}


class BattleIn(BaseModel):
    ids: set[int] = Field(min_length=1, max_length=6)
    compared: set[int] = Field(default_factory=set, max_length=6)


@app.post("/api/battle/{pid}")
def battle(pid: int, body: BattleIn) -> dict:
    with state.lock:
        c = cat()
        with c.lock:
            if final_selection.limit(c) is None:
                raise HTTPException(409, "Set a limit for Final Selection first.")
            anchors = c.q("SELECT burst, moment, duplicate_of FROM photos WHERE id=?", (pid,))
            if not anchors:
                raise HTTPException(404, "Photo not found.")
            anchor = anchors[0]
            group = c.q(f"""SELECT p.id, p.label, m.omitted FROM photos p
                LEFT JOIN final_members m ON m.photo_id=p.id
                WHERE {final_selection.READY} AND (p.id=? OR p.moment=? OR p.burst=?
                      OR p.id=? OR p.duplicate_of=?)""",
                (pid, anchor["moment"], anchor["burst"], anchor["duplicate_of"], anchor["duplicate_of"] or pid))
            group_ids = {row["id"] for row in group}
            if len(group) < 2 or not (body.ids | body.compared) <= group_ids:
                raise HTTPException(422, "Choose frames from the same Battle Mode group.")
            automatic = [row["id"] for row in group if row["label"] is None and row["omitted"] == 0]
            _decide(c, sorted(body.ids), label="pick", replace_automatic=automatic, compared=sorted(body.compared))
            return _summary(c)


@app.post("/api/accept-burst/{pid}")
def accept_burst(pid: int) -> dict:
    """Accept clean suggestions and leave every other frame and existing decision alone."""
    c = cat()
    rows = c.q("SELECT burst FROM photos WHERE id=?", (pid,))
    if not rows:
        raise HTTPException(404, "Photo not found.")
    burst = rows[0]["burst"]
    keep = [r["id"] for r in c.q(
        """SELECT id FROM photos WHERE (burst = ? OR (? IS NULL AND id = ?))
           AND ai_label = 'pick' AND label IS NULL""", (burst, burst, pid))]
    if keep:
        _decide(c, keep, label="pick")
    return {"picked": keep, "rejected": []}


@app.post("/api/undo")
def undo() -> dict:
    c = cat()
    last = c.q("SELECT action FROM history ORDER BY id DESC LIMIT 1")
    if last and last[0]["action"] == "export":
        return {"undone": "export", "moved": exporter.undo_last_export(c)}
    try:
        done = c.undo()
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    if not done:
        return {"undone": None, "photos": []}
    payload = done["payload"]
    if done["action"] == "decide":
        decisions = payload if isinstance(payload, list) else payload["photos"]
        ids = [p["id"] for p in decisions]
    elif done["action"] == "category_hide":
        ids = [payload["photo_id"]]
    else:
        ids = []
    return {"undone": done["action"], "photos": ids}  # the review app returns to these photos


# --- people, cameras, chapters ----------------------------------------------------------------


@app.get("/api/people")
def people_list() -> list[dict]:
    return [dict(row) for row in cat().q("""
        SELECT pe.*, COALESCE(totals.photo_count, 0) AS photo_count
        FROM people pe
        LEFT JOIN (
            SELECT person_id, COUNT(DISTINCT photo_id) AS photo_count
            FROM faces WHERE person_id IS NOT NULL GROUP BY person_id
        ) totals ON totals.person_id = pe.id
        ORDER BY pe.vip DESC, photo_count DESC, pe.id
    """)]


class PersonIn(BaseModel):
    name: str | None = Field(None, max_length=60)
    vip: bool | None = None


@app.put("/api/people/{person_id}")
def person_update(person_id: int, body: PersonIn) -> dict:
    c = cat()
    if body.name is not None:
        c.x("UPDATE people SET name=? WHERE id=?", (body.name.strip() or None, person_id))
    if body.vip is not None:
        c.x("UPDATE people SET vip=? WHERE id=?", (1 if body.vip else 0, person_id))
        scoring.score(c, c.get("profile", "balanced"))  # VIPs count for more
    return {"ok": True}


class PriorityPeopleIn(BaseModel):
    ids: set[int]


@app.put("/api/priority-people")
def priority_people(body: PriorityPeopleIn) -> dict:
    with state.lock:
        if state.worker and state.worker.is_alive():
            raise HTTPException(409, "Wait for analysis to finish before choosing important people.")
        c = cat()
        rows = c.q("SELECT id, vip FROM people")
        if body.ids - {row["id"] for row in rows}:
            raise HTTPException(409, "The people list changed. Reopen the picker and try again.")
        changes = [(int(row["id"] in body.ids), row["id"]) for row in rows
                   if bool(row["vip"]) != (row["id"] in body.ids)]
        if changes:
            c.many("UPDATE people SET vip=? WHERE id=?", changes)
            scoring.score(c, c.get("profile", "balanced"))
        maximum = final_selection.limit(c)
        if maximum is not None:
            final_selection.configure(c, maximum, regenerate=True)
        return summary()


@app.get("/api/cameras")
def cameras() -> list[dict]:
    c = cat()
    counts = {r["camera"]: r["n"] for r in c.q("SELECT camera, COUNT(*) AS n FROM photos GROUP BY camera")}
    return [dict(r) | {"photos": counts.get(r["camera"], 0)} for r in c.q("SELECT * FROM cameras ORDER BY camera")]


class AnchorIn(BaseModel):
    main_photo: int
    other_photo: int


@app.post("/api/cameras/anchor")
def camera_anchor(body: AnchorIn) -> dict:
    c = cat()
    offset = timeline.anchor(c, body.main_photo, body.other_photo)
    pipeline.finish(c, pipeline.Progress(), c.get("profile", "balanced"))
    return {"offset": offset}


@app.get("/api/function-coverage")
def function_coverage() -> list[dict]:
    c = cat()
    with c.lock:
        rows = [dict(row) for row in c.q(f"""
            SELECT p.id, p.rel, p.chapter, d.scene, ({final_selection.READY} AND {final_selection.SELECTED}) AS selected
            FROM photos p LEFT JOIN deep d ON d.photo_id = p.id
        """)]
        functions = final_selection.wedding_functions(c, rows)
    counts = {}
    for row in rows:
        name = functions[row["id"]]
        if name:
            item = counts.setdefault(name, {"name": name, "photos": 0, "selected": 0})
            item["photos"] += 1
            item["selected"] += bool(row["selected"])
    return [counts[name] for name, _ in final_selection.FUNCTIONS if name in counts]


@app.get("/api/chapters")
def chapters() -> list[dict]:
    c = cat()
    counts = {r["chapter"]: r["n"] for r in c.q("SELECT chapter, COUNT(*) AS n FROM photos GROUP BY chapter")}
    return [dict(r) | {"photos": counts.get(r["id"], 0)} for r in c.q("SELECT * FROM chapters ORDER BY start")]


class ChapterIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)


@app.put("/api/chapters/{chapter_id}")
def chapter_name(chapter_id: int, body: ChapterIn) -> dict:
    cat().x("UPDATE chapters SET name=?, user_named=1 WHERE id=?", (body.name.strip(), chapter_id))
    return {"ok": True}


class HighlightsIn(BaseModel):
    count: int = Field(60, ge=5, le=300)


@app.post("/api/highlights")
def highlights(body: HighlightsIn) -> dict:
    return {"ids": story.highlights(cat(), body.count)}


class HighlightsExportIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=1000)
    per_chapter: bool = False


@app.post("/api/highlights/export")
def highlights_export(body: HighlightsExportIn) -> dict:
    if not cat().folder.is_dir():
        raise HTTPException(409, "Reconnect or relink the originals before exporting.")
    try:
        return exporter.export_highlights(cat(), body.ids, body.per_chapter)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(409, str(exc)) from exc


# --- export and ingest ------------------------------------------------------------------------


class BatchEditIn(BaseModel):
    auto_tone: bool = True
    skin: int = Field(0, ge=0, le=100)
    look: str = Field("Neutral", max_length=50)
    crop: Crop = "original"
    face_crop: bool = False
    portrait_preset: Literal["Natural", "Editorial", "Soft portrait"] | None = None


@app.get("/api/batch-edit")
def batch_edit() -> dict:
    return cat().get("batch_edit", BatchEditIn().model_dump())


@app.put("/api/batch-edit")
def save_batch_edit(body: BatchEditIn) -> dict:
    c = cat()
    styles = exporter.style_data(c)
    if body.look not in {"learned", *develop.LOOKS, *styles["presets"]}:
        raise HTTPException(422, "Choose a saved or built-in look.")
    c.put("batch_edit", body.model_dump())
    return body.model_dump()


class ExportIn(BatchEditIn):
    files: Literal["both", "raw", "jpeg", "edited", "gallery", "tiff", "webp", "png"] = "both"
    use_ai: bool = False
    sidecars: bool = True
    folder: str | None = None
    max_edge: int | None = Field(None, ge=256, le=30000)
    quality: int = Field(95, ge=50, le=100)
    editor: Literal["lightroom", "metadata"] = "lightroom"


def _run_export(c: Catalog, body: ExportIn, progress=None) -> dict:
    if not c.folder.is_dir():
        raise ValueError("Reconnect or relink the originals before exporting.")
    destination = Path(body.folder) if body.folder else None
    if body.files in {"edited", "gallery", "tiff", "webp", "png"}:
        result = exporter.export_edited(c, destination, auto_tone=body.auto_tone, skin=body.skin,
                                        sidecars=body.sidecars and body.files != "gallery", progress=progress,
                                        group_functions=body.files == "gallery",
                                        format="jpeg" if body.files in {"edited", "gallery"} else body.files,
                                        max_edge=body.max_edge, quality=body.quality, look=body.look,
                                        crop=body.crop, face_crop=body.face_crop, portrait_preset=body.portrait_preset)
        if body.files == "gallery":
            c.put("gallery_export", {"manifest": result.pop("manifest"), "result": result})
            with state.lock:
                if not state.gallery_job["running"] and state.gallery_job.get("event") == str(c.folder.resolve()):
                    state.gallery_job = {"running": False}
        return result
    return exporter.export(c, destination, body.files, body.use_ai, body.sidecars, progress, editor=body.editor)


@app.post("/api/export")
def export(body: ExportIn) -> dict:
    try:
        return _run_export(cat(), body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/api/export-job")
def export_job() -> dict:
    with state.lock:
        job = state.export_job
        if job.get("event") != str(cat().folder.resolve()):
            saved = cat().get("gallery_export", {})
            return {"running": job["running"], **({"result": saved["result"]} if saved else {})}
        return dict(job)


@app.post("/api/export-job")
def start_export_job(body: ExportIn) -> dict:
    with state.lock:
        if state.gallery_job["running"]:
            raise HTTPException(409, "Wait for the gallery upload to finish before exporting again.")
        if state.export_job["running"]:
            raise HTTPException(409, "An export is already running.")
        c = cat()
        if state.worker and state.worker.is_alive():
            raise HTTPException(409, "Wait for analysis to finish before exporting.")
        job = state.export_job = {"event": str(c.folder.resolve()), "running": True, "done": 0, "total": 0, "result": None, "error": None}

        def progress(done, total):
            with state.lock:
                job.update(done=done, total=total)

        def work():
            try:
                result = _run_export(c, body, progress)
                with state.lock:
                    job["result"] = result
            except (OSError, ValueError, RuntimeError) as exc:
                with state.lock:
                    job["error"] = str(exc)
            finally:
                with state.lock:
                    job["running"] = False

        threading.Thread(target=work, daemon=True).start()
        return dict(job)


class SlateConnectionIn(BaseModel):
    token: str = Field(min_length=1, max_length=2048)


def _slate_bookings(token: str, q: str, offset: int) -> dict:
    try:
        return slate_web.api(token, "/bookings?" + urlencode({"q": q, "offset": offset, "limit": 50}))
    except slate_web.SlateError as exc:
        raise HTTPException(exc.status if 400 <= exc.status <= 599 else 502, str(exc)) from exc


@app.post("/api/slate/connection")
def connect_slate(body: SlateConnectionIn) -> dict:
    token = body.token.strip()
    bookings = _slate_bookings(token, "", 0)
    with state.lock:
        if state.gallery_job["running"]:
            raise HTTPException(409, "Wait for the gallery upload before changing the Slate connection.")
        state.slate_token = token
    return bookings


@app.get("/api/slate/bookings")
def slate_bookings(q: str = Query("", max_length=150), offset: int = Query(0, ge=0, le=100_000)) -> dict:
    if not (token := state.slate_token):
        raise HTTPException(401, "Copy a Slate Cull connection code from the booking's Photos tab.")
    return _slate_bookings(token, q, offset)


class GalleryUploadIn(BatchEditIn):
    booking_id: UUID
    render_first: bool = False


class AlbumExportIn(BaseModel):
    booking_id: UUID
    layout: str = Field("", pattern="^(|single|pair)$")


@app.post("/api/slate/album")
def export_album(body: AlbumExportIn) -> dict:
    if not (token := state.slate_token):
        raise HTTPException(401, "Connect Slate web to load the submitted album selection.")
    c = cat()
    booking_id = str(body.booking_id)
    try:
        selection = slate_web.api(token, f"/bookings/{booking_id}/album")
        if not selection["submitted_at"]:
            raise HTTPException(409, "The couple has not submitted their album selection.")
        return albums.export(c, albums.match(c, booking_id, selection["photos"]), body.layout)
    except slate_web.SlateError as exc:
        raise HTTPException(exc.status if 400 <= exc.status <= 599 else 502, str(exc)) from exc
    except (OSError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/slate/upload")
def gallery_upload() -> dict:
    with state.lock:
        c = cat()
        job = state.gallery_job if state.gallery_job.get("event") == str(c.folder.resolve()) else {}
        result = c.get("gallery_export", {}).get("result", {})
        return {**job, "exported": result.get("photos", 0), "failed": len(result.get("failed", []))}


@app.post("/api/slate/upload")
def start_gallery_upload(body: GalleryUploadIn) -> dict:
    with state.lock:
        if state.gallery_job["running"] or state.export_job["running"]:
            raise HTTPException(409, "Wait for the current export or upload to finish.")
        if not (token := state.slate_token):
            raise HTTPException(401, "Connect to Slate web before uploading.")
        c = cat()
        if state.worker and state.worker.is_alive():
            raise HTTPException(409, "Wait for analysis to finish before uploading.")
        delivery = c.get("gallery_export", {})
        manifest = delivery.get("manifest", [])
        selected = {row["id"] for row in exporter.keepers(c, use_ai=False)}
        if not selected:
            raise HTTPException(409, "Add photos to Final Selection before uploading.")
        if not body.render_first and not manifest:
            raise HTTPException(409, "Export Final Selection as client gallery JPEGs first.")
        if not body.render_first and (delivery["result"]["failed"] or {item["id"] for item in manifest} != selected):
            raise HTTPException(409, "Export the current Final Selection and resolve any failed files before uploading.")
        booking_id = str(body.booking_id)
        url = f"{slate_web.ORIGIN}/bookings/{booking_id}?tab=photos"
        c.put("booking_link", url)
        job = state.gallery_job = {"running": True, "done": 0, "total": len(selected), "error": None,
                                   "rendering": body.render_first,
                                   "url": url, "event": str(c.folder.resolve())}

        def progress(done):
            with state.lock:
                job["done"] = done

        def work():
            try:
                files = manifest
                if body.render_first:
                    result = _run_export(c, ExportIn(files="gallery", **body.model_dump(exclude={"booking_id", "render_first"})),
                                         lambda done, total: progress(done))
                    files = c.get("gallery_export")["manifest"]
                    if result["failed"] or {item["id"] for item in files} != selected:
                        raise ValueError("Delivery stopped during rendering. Check Final Selection and any unreadable originals.")
                    with state.lock:
                        job.update(rendering=False, done=0)
                slate_web.upload(c, token, booking_id, files, progress)
                slate_web.report_storage(token, booking_id, c.folder)
            except (OSError, RuntimeError, ValueError) as exc:
                with state.lock:
                    job["error"] = str(exc)
            finally:
                with state.lock:
                    job["running"] = False

        threading.Thread(target=work, daemon=True).start()
        return dict(job)


class IngestIn(BaseModel):
    card: str
    event: str
    backup: str | None = None
    subfolder: str | None = None


@app.post("/api/ingest")
def start_ingest(body: IngestIn) -> dict:
    card, event = Path(body.card), Path(body.event)
    if not card.is_dir():
        raise HTTPException(404, "Card folder not found.")
    backup = Path(body.backup) if body.backup else None
    try:
        roots = ingest.import_roots(card, event, backup, body.subfolder)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    def work() -> None:
        def tick(done: int, total: int) -> None:
            state.ingest_progress.update(done=done, total=total)

        try:
            rep = ingest.ingest(card, event, backup, body.subfolder or None, tick)
            if backup is not None:
                with state.lock:
                    current_catalog = state.cat
                    if current_catalog is None or current_catalog.folder.resolve() != event.resolve():
                        current_catalog = Catalog(event.resolve())
                    checklist.remember_mirrors(current_catalog, roots[0], roots[1])
            state.ingest_progress["report"] = rep.__dict__
        except (ValueError, OSError) as exc:
            state.ingest_progress["report"] = {"copied": 0, "skipped": 0, "failed": [str(exc)]}
        finally:
            state.ingest_progress["running"] = False

    with state.lock:
        if state.ingest_progress["running"]:
            raise HTTPException(409, "A card is already being copied.")
        state.ingest_progress.update(running=True, done=0, total=0, report=None)
        threading.Thread(target=work, daemon=True).start()
    return {"started": True}


@app.get("/api/ingest")
def ingest_status() -> dict:
    return state.ingest_progress


# --- folder-watch tethering ------------------------------------------------------------------


class TetherIn(BaseModel):
    watch: str = Field(min_length=1, max_length=1000)
    backup: str | None = Field(None, max_length=1000)
    subfolder: str | None = Field(None, max_length=120)


def _tether_analyse(c: Catalog) -> bool:
    """Called by the watcher when new frames landed: analyse them unless analysis is already running.
    Never waits for the app lock (a request holding it may be stopping this watcher)."""
    if not state.lock.acquire(blocking=False):
        return False
    try:
        if state.cat is not c:
            return True  # the event was closed; nothing to analyse here
        if state.worker and state.worker.is_alive():
            return False  # try again on a later check
        state.cancel.clear()
        progress = state.progress = pipeline.Progress()
        eco = pipeline.on_battery()

        def work() -> None:
            try:
                pipeline.run(c, progress, state.cancel, c.get("profile", "balanced"), eco)
            except Exception as exc:
                progress.stage = "error"
                progress.message = f"Analysis stopped: {exc}"

        state.worker = threading.Thread(target=work, daemon=True)
        state.worker.start()
        return True
    finally:
        state.lock.release()


def _start_tether(c: Catalog, watch: Path, backup: Path | None, subfolder: str | None) -> tether.Watcher:
    def new_frames() -> bool:
        if watcher.backup_root is not None:
            checklist.remember_mirrors(c, watcher.event_root, watcher.backup_root)
        return _tether_analyse(c)

    watcher = tether.Watcher(watch, c.folder, backup, subfolder, on_new=new_frames)
    watcher.start()
    state.tether = watcher
    c.put("tether", {"watch": str(watcher.watch), "backup": str(backup) if backup else None,
                     "subfolder": watcher.subfolder, "active": True})
    return watcher


def _stop_tether(*, save: bool = True) -> None:
    watcher, state.tether = state.tether, None
    if watcher is None:
        return
    watcher.stop()
    if save and state.cat is not None:
        watcher.flush_analysis()  # frames imported in the last seconds still get scored
        config = state.cat.get("tether") or {}
        state.cat.put("tether", {**config, "active": False})


def _resume_tether(c: Catalog) -> None:
    """Restarts the watch an event had when the app closed; the manifest prevents double imports."""
    config = c.get("tether") or {}
    if not config.get("active") or not Path(config.get("watch") or "").is_dir():
        return
    backup = Path(config["backup"]) if config.get("backup") else None
    try:
        _start_tether(c, Path(config["watch"]), backup, config.get("subfolder"))
    except (OSError, ValueError):
        c.put("tether", {**config, "active": False})


@app.post("/api/tether")
def start_tether(body: TetherIn) -> dict:
    with state.lock:
        c = cat()
        watch = Path(body.watch).expanduser()
        if not watch.is_dir():
            raise HTTPException(404, "Camera folder not found.")
        backup = Path(body.backup).expanduser() if body.backup else None
        if backup is not None and not backup.is_dir():
            raise HTTPException(404, "Backup folder not found.")
        _stop_tether(save=False)
        try:
            _start_tether(c, watch, backup, body.subfolder or None)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    return tether_status()


@app.delete("/api/tether")
def stop_tether() -> dict:
    with state.lock:
        _stop_tether()
    return tether_status()


@app.get("/api/tether")
def tether_status() -> dict:
    c = cat()
    config = c.get("tether") or {}
    watcher = state.tether
    status = watcher.status() if watcher else tether.WatchStatus()
    subfolder = watcher.subfolder if watcher else config.get("subfolder")
    scored, photos, suggestions = 0, 0, []
    if subfolder:
        prefix = f"{subfolder}/"
        where = "substr(p.rel, 1, ?) = ?"
        counts = c.q(f"""SELECT COUNT(*) AS n, SUM(p.score IS NOT NULL AND {final_selection.READY}) AS scored
                         FROM photos p WHERE {where}""", (len(prefix), prefix))[0]
        photos, scored = counts["n"], counts["scored"] or 0
        suggestions = [dict(r) for r in c.q(
            f"""SELECT p.id, p.rel, p.score FROM photos p
                WHERE {where} AND p.ai_label = 'pick' AND {final_selection.READY}
                ORDER BY COALESCE(p.captured, 0) DESC, p.id DESC LIMIT 4""", (len(prefix), prefix))]
    return {
        "running": status.running, "watch": str(watcher.watch) if watcher else config.get("watch"),
        "backup": config.get("backup"), "subfolder": subfolder,
        "seen": status.seen, "waiting": status.waiting, "ingested": status.ingested,
        "backed_up": status.backed_up, "photos": photos, "scored": scored,
        "failed": status.failed[-5:], "last_capture": status.last_capture, "suggestions": suggestions,
        "analysing": bool(state.worker and state.worker.is_alive()),
    }
