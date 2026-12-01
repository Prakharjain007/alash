"""The review app's local server. Listens on 127.0.0.1 only and needs a per-launch token, so other
programs or web pages on the computer can't read the photos or change decisions."""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import threading
from pathlib import Path

import cv2
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from cull import exporter, ingest, pipeline, scoring, story, timeline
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
        self.ingest_progress: dict = {"done": 0, "total": 0, "running": False, "report": None}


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
    if path.startswith(("/api", "/img")):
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
    return page.replace("{{engine}}", current().label)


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
    return [p for p in _recent() if Path(p).is_dir()]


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
    folder = Path(body.path).expanduser()
    if not folder.is_dir():
        raise HTTPException(404, "That folder doesn't exist.")
    with state.lock:
        if state.worker and state.worker.is_alive():
            raise HTTPException(409, "Wait for the current analysis to finish or stop it.")
        state.cat = Catalog(folder)
        state.cat.sync_sources(discover(folder))  # count new photos straight away; analysis comes later
        items = [str(folder)] + [p for p in _recent() if p != str(folder)]
        RECENT.parent.mkdir(parents=True, exist_ok=True)
        RECENT.write_text(json.dumps(items[:10]))
        return summary()


@app.get("/api/summary")
def summary() -> dict:
    c = cat()
    counts: dict[str, int] = {}
    rows = c.q("SELECT buckets, label, ai_label FROM photos WHERE error IS NULL AND analysed > 0")
    for r in rows:
        for b in json.loads(r["buckets"] or "[]"):
            counts[b] = counts.get(b, 0) + 1
        if r["label"]:
            counts[f"my_{r['label']}"] = counts.get(f"my_{r['label']}", 0) + 1
    total = c.q("SELECT COUNT(*) AS n, SUM(error IS NOT NULL) AS e, SUM(analysed = 0) AS todo FROM photos")[0]
    return {
        "folder": str(c.folder),
        "name": c.folder.name,
        "photos": total["n"],
        "errors": total["e"] or 0,
        "pending": total["todo"] or 0,
        "analysed": len(rows),
        "counts": counts,
        "profile": c.get("profile", "balanced"),
        "taste_blend": c.get("taste_blend", 0.0),
        "keepers": len(exporter.keepers(c, use_ai=False)),
    }


# --- analysis --------------------------------------------------------------------------------


class AnalyseIn(BaseModel):
    profile: str = Field("balanced", pattern="^(conservative|balanced|aggressive)$")
    eco: bool = False


@app.post("/api/analyse")
def analyse(body: AnalyseIn) -> dict:
    with state.lock:
        c = cat()
        if state.worker and state.worker.is_alive():
            raise HTTPException(409, "Already analysing.")
        state.cancel.clear()
        progress = state.progress = pipeline.Progress()

        def work() -> None:
            try:
                pipeline.run(c, progress, state.cancel, body.profile, body.eco)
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
    return {k: getattr(p, k) for k in ("stage", "done", "total", "errors", "workers", "message", "per_second")} | {
        "running": bool(state.worker and state.worker.is_alive())}


@app.post("/api/rescore")
def rescore(body: AnalyseIn) -> dict:
    pipeline.finish(cat(), pipeline.Progress(), body.profile)
    return summary()


@app.post("/api/learn")
def learn() -> dict:
    """Teaches the photographer's taste from this event's picks and rejects, then rescores."""
    c = cat()
    result = scoring.learn(c)
    scoring.score(c, c.get("profile", "balanced"))
    return result


# --- photos ----------------------------------------------------------------------------------

ROW = """SELECT p.id, p.rel, p.raw_rel, p.camera, p.captured, p.burst, p.moment, p.chapter, p.score,
         p.ai_label, p.label, p.rating, p.color, p.buckets, p.reason, p.width, p.height,
         (SELECT COUNT(*) FROM faces f WHERE f.photo_id = p.id) AS faces
         FROM photos p WHERE p.error IS NULL AND p.analysed > 0"""


def _rows(sql: str, args: list) -> list[dict]:
    c = cat()
    times = timeline.corrected_times(c)
    out = []
    for r in c.q(sql, args):
        d = dict(r)
        d["buckets"] = json.loads(d["buckets"] or "[]")
        d["time"] = times.get(d["id"], d["captured"])
        d["name"] = Path(d["rel"]).name
        out.append(d)
    out.sort(key=lambda d: (d["time"] or 0, d["rel"]))
    return out


@app.get("/api/photos")
def photos(bucket: str | None = None, person: int | None = None, chapter: int | None = None,
           camera: str | None = None) -> list[dict]:
    sql, args = ROW, []
    if bucket == "my_pick":
        sql += " AND p.label = 'pick'"
    elif bucket == "my_reject":
        sql += " AND p.label = 'reject'"
    elif bucket == "undecided":
        sql += " AND p.label IS NULL"
    elif bucket:
        sql += " AND p.buckets LIKE ?"
        args.append(f'%"{bucket}"%')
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
    rows = c.q("SELECT * FROM photos WHERE id=?", (pid,))
    if not rows:
        raise HTTPException(404, "Photo not found.")
    r = dict(rows[0])
    faces = [dict(f) | {"box": json.loads(f["box"])} for f in c.q(
        """SELECT f.id, f.box, f.size, f.blink, f.speech, f.smile, f.gaze_away, f.sharpness, f.person_id,
           pe.name AS person, pe.vip FROM faces f LEFT JOIN people pe ON pe.id = f.person_id
           WHERE f.photo_id=? ORDER BY f.size DESC""", (pid,))]
    burst = [d["id"] for d in _rows(ROW + " AND p.burst = ?", [r["burst"]])] if r["burst"] else [pid]
    moment = [d["id"] for d in _rows(ROW + " AND p.moment = ?", [r["moment"]])] if r["moment"] else [pid]
    return {
        "id": pid, "rel": r["rel"], "raw_rel": r["raw_rel"], "camera": r["camera"], "lens": r["lens"],
        "iso": r["iso"], "exposure": r["exposure"], "features": json.loads(r["features"] or "{}"),
        "faces": faces, "burst": burst, "moment": moment, "reason": r["reason"],
        "buckets": json.loads(r["buckets"] or "[]"), "ai_label": r["ai_label"], "score": r["score"],
    }


@app.get("/img/{pid}/{kind}")
def image(pid: int, kind: str) -> FileResponse:
    if kind not in ("thumb", "preview"):
        raise HTTPException(404)
    path = cat().cache_path(pid, kind)
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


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


class DecideIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=20000)
    label: str | None = Field("keep", pattern="^(pick|reject|keep)$")
    rating: int | None = Field(None, ge=0, le=5)
    color: str | None = Field("keep", pattern="^(red|yellow|green|blue|purple|none|keep)$")
    clear: bool = False


@app.post("/api/decide")
def decide(body: DecideIn) -> dict:
    label = None if body.clear else body.label
    color = None if body.color == "none" else body.color
    cat().decide(body.ids, label=label, rating=body.rating, color=color)
    return {"ok": True}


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
        c.decide(keep, label="pick")
    return {"picked": keep, "rejected": []}


@app.post("/api/undo")
def undo() -> dict:
    c = cat()
    last = c.q("SELECT action FROM history ORDER BY id DESC LIMIT 1")
    if last and last[0]["action"] == "export":
        return {"undone": "export", "moved": exporter.undo_last_export(c)}
    done = c.undo()
    return {"undone": done["action"] if done else None}


# --- people, cameras, chapters ----------------------------------------------------------------


@app.get("/api/people")
def people_list() -> list[dict]:
    return [dict(r) for r in cat().q("SELECT * FROM people ORDER BY vip DESC, size DESC")]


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
    try:
        return exporter.export_highlights(cat(), body.ids, body.per_chapter)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(409, str(exc)) from exc


# --- export and ingest ------------------------------------------------------------------------


class ExportIn(BaseModel):
    files: str = Field("both", pattern="^(both|raw|jpeg)$")
    use_ai: bool = False
    sidecars: bool = True
    folder: str | None = None


@app.post("/api/export")
def export(body: ExportIn) -> dict:
    try:
        return exporter.export(cat(), Path(body.folder) if body.folder else None, body.files, body.use_ai, body.sidecars)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(409, str(exc)) from exc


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
        ingest.import_roots(card, event, backup, body.subfolder)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    def work() -> None:
        def tick(done: int, total: int) -> None:
            state.ingest_progress.update(done=done, total=total)

        try:
            rep = ingest.ingest(card, event, backup, body.subfolder or None, tick)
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

