"""The project catalog: one SQLite file per event, in `<event>/.studioslate-cull/catalog.db`.

It holds what analysis measured (so a scan resumes after a crash or restart and never redoes
finished photos), the photographer's decisions, people, camera clock offsets, chapters, and an undo
log. Source photos are never written to.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS photos (
    id INTEGER PRIMARY KEY,
    rel TEXT UNIQUE NOT NULL,          -- scored file, relative to the event folder
    raw_rel TEXT,                      -- RAW companion
    size INTEGER, mtime REAL,
    camera TEXT, camera_model TEXT, lens TEXT, iso INTEGER, exposure TEXT,
    width INTEGER, height INTEGER,
    captured REAL,                     -- camera clock
    time_source TEXT,
    analysed INTEGER DEFAULT 0,        -- analysis version done (0: not yet)
    error TEXT,
    features TEXT,                     -- JSON: sharpness, exposure, noise, ...
    dhash TEXT, descriptor BLOB,       -- similarity
    burst INTEGER, moment INTEGER, chapter INTEGER,
    score REAL, ai_label TEXT, buckets TEXT, reason TEXT,
    label TEXT,                        -- user: pick | reject | NULL
    rating INTEGER DEFAULT 0, color TEXT
);
CREATE TABLE IF NOT EXISTS faces (
    id INTEGER PRIMARY KEY,
    photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    box TEXT, size REAL, confidence REAL,
    blink REAL, speech REAL, smile REAL, gaze_away REAL, sharpness REAL,
    embedding BLOB, person_id INTEGER
);
CREATE INDEX IF NOT EXISTS faces_photo ON faces(photo_id);
CREATE TABLE IF NOT EXISTS people (
    id INTEGER PRIMARY KEY, name TEXT, vip INTEGER DEFAULT 0, cover_face INTEGER, size INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS cameras (
    camera TEXT PRIMARY KEY, offset REAL DEFAULT 0, source TEXT DEFAULT 'none', confidence REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS chapters (
    id INTEGER PRIMARY KEY, name TEXT, start REAL, end REAL, label TEXT, user_named INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS deep (
    photo_id INTEGER PRIMARY KEY REFERENCES photos(id) ON DELETE CASCADE,
    aesthetic REAL, p_blurry REAL, p_badexp REAL, scene BLOB
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY, at REAL, action TEXT, payload TEXT
);
"""


class Catalog:
    """Thread-safe wrapper: the review server and the analysis thread share one catalog."""

    def __init__(self, folder: Path, store: Path | None = None):
        """`store` keeps the catalog and cache somewhere else (training runs leave events untouched)."""
        self.folder = folder
        from cull.engines import current

        self.engine = current()
        self.dir = store or folder / self.engine.store
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "cache").mkdir(exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.dir / "catalog.db", check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        for column in ("ai_closed REAL", "ai_talking REAL", "ai_smile REAL"):  # added for the model engines
            try:
                self.db.execute(f"ALTER TABLE faces ADD COLUMN {column}")
            except sqlite3.OperationalError:
                pass

    # --- helpers --------------------------------------------------------------------------------

    def q(self, sql: str, args: tuple | list = ()) -> list[sqlite3.Row]:
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def x(self, sql: str, args: tuple | list = ()) -> int:
        with self.lock:
            cur = self.db.execute(sql, args)
            return cur.lastrowid or cur.rowcount

    def many(self, sql: str, rows: list) -> None:
        with self.lock:
            self.db.execute("BEGIN")
            self.db.executemany(sql, rows)
            self.db.execute("COMMIT")

    def get(self, key: str, default: Any = None) -> Any:
        row = self.q("SELECT value FROM meta WHERE key=?", (key,))
        return json.loads(row[0]["value"]) if row else default

    def put(self, key: str, value: Any) -> None:
        self.x("INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
               (key, json.dumps(value)))

    def cache_path(self, photo_id: int, kind: str) -> Path:
        return self.dir / "cache" / f"{photo_id}-{kind}.jpg"

    # --- photos ---------------------------------------------------------------------------------

    def sync_sources(self, sources: list) -> tuple[int, int]:
        """Adds new files and marks changed ones for re-analysis. Returns (added, changed)."""
        known = {r["rel"]: r for r in self.q("SELECT id, rel, size, mtime FROM photos")}
        added = changed = 0
        rows_new, rows_changed = [], []
        for s in sources:
            rel = s.path.relative_to(self.folder).as_posix()
            stat = s.path.stat()
            raw_rel = s.raw.relative_to(self.folder).as_posix() if s.raw else None
            row = known.get(rel)
            if row is None:
                rows_new.append((rel, raw_rel, stat.st_size, stat.st_mtime))
                added += 1
            elif row["size"] != stat.st_size or abs((row["mtime"] or 0) - stat.st_mtime) > 1:
                rows_changed.append((stat.st_size, stat.st_mtime, raw_rel, row["id"]))
                changed += 1
        if rows_new:
            self.many("INSERT INTO photos(rel, raw_rel, size, mtime) VALUES(?,?,?,?)", rows_new)
        if rows_changed:
            self.many("UPDATE photos SET size=?, mtime=?, raw_rel=?, analysed=0 WHERE id=?", rows_changed)
        return added, changed

    def save_analysis(self, photo_id: int, result: dict, version: int) -> None:
        with self.lock:
            self.db.execute("BEGIN")
            m = result["meta"]
            self.db.execute(
                """UPDATE photos SET camera=?, camera_model=?, lens=?, iso=?, exposure=?, width=?, height=?,
                   captured=?, time_source=?, features=?, dhash=?, descriptor=?, analysed=?, error=NULL
                   WHERE id=?""",
                (m["camera"], m["camera_model"], m["lens"], m["iso"], m["exposure"], m["width"], m["height"],
                 m["captured"], m["time_source"], json.dumps(result["features"]), result["dhash"],
                 np.asarray(result["descriptor"], np.float16).tobytes(), version, photo_id),
            )
            self.db.execute("DELETE FROM faces WHERE photo_id=?", (photo_id,))
            for f in result["faces"]:
                emb = f.get("embedding")
                self.db.execute(
                    """INSERT INTO faces(photo_id, box, size, confidence, blink, speech, smile, gaze_away,
                       sharpness, embedding) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (photo_id, json.dumps(f["box"]), f["size"], f["confidence"], f.get("blink"),
                     f.get("speech"), f.get("smile"), f.get("gaze_away"), f.get("sharpness"),
                     np.asarray(emb, np.float32).tobytes() if emb is not None else None),
                )
            self.db.execute("COMMIT")

    def save_error(self, photo_id: int, message: str, version: int) -> None:
        self.x("UPDATE photos SET error=?, analysed=? WHERE id=?", (message[:300], version, photo_id))

    # --- decisions and undo ---------------------------------------------------------------------

    def decide(self, ids: list[int], *, label: str | None = "keep", rating: int | None = None,
               color: str | None = "keep") -> None:
        """Sets pick/reject, stars or colour on photos, remembering the previous values for undo."""
        before = [dict(r) for r in self.q(
            f"SELECT id, label, rating, color FROM photos WHERE id IN ({','.join('?' * len(ids))})", ids)]
        with self.lock:
            self.db.execute("BEGIN")
            for pid in ids:
                if label != "keep":
                    self.db.execute("UPDATE photos SET label=? WHERE id=?", (label, pid))
                if rating is not None:
                    self.db.execute("UPDATE photos SET rating=? WHERE id=?", (rating, pid))
                if color != "keep":
                    self.db.execute("UPDATE photos SET color=? WHERE id=?", (color, pid))
            self.db.execute("INSERT INTO history(at, action, payload) VALUES(?,?,?)",
                            (time.time(), "decide", json.dumps(before)))
            self.db.execute("COMMIT")

    def record(self, action: str, payload: Any) -> None:
        self.x("INSERT INTO history(at, action, payload) VALUES(?,?,?)", (time.time(), action, json.dumps(payload)))

    def undo(self) -> dict | None:
        """Reverses the last decision. Exports and ingests are reversed by their own modules."""
        rows = self.q("SELECT * FROM history ORDER BY id DESC LIMIT 1")
        if not rows:
            return None
        last = rows[0]
        payload = json.loads(last["payload"])
        if last["action"] == "decide":
            self.many("UPDATE photos SET label=?, rating=?, color=? WHERE id=?",
                      [(p["label"], p["rating"], p["color"], p["id"]) for p in payload])
        self.x("DELETE FROM history WHERE id=?", (last["id"],))
        return {"action": last["action"], "payload": payload}
