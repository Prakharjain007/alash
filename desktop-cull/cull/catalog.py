"""The project catalog: one SQLite file per event, in `<event>/.studioslate-cull/catalog.db`.

It holds what analysis measured (so a scan resumes after a crash or restart and never redoes
finished photos), the photographer's decisions, people, camera clock offsets, chapters, and an undo
log. Source photos are never written to.
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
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
    burst INTEGER, moment INTEGER, chapter INTEGER, duplicate_of INTEGER,
    score REAL, ai_label TEXT, buckets TEXT, reason TEXT,
    label TEXT,                        -- user: pick | reject | NULL
    rating INTEGER DEFAULT 0, color TEXT
);
CREATE TABLE IF NOT EXISTS final_members (
    photo_id INTEGER PRIMARY KEY REFERENCES photos(id) ON DELETE CASCADE,
    omitted INTEGER NOT NULL CHECK (omitted IN (0, 1))
);
CREATE TABLE IF NOT EXISTS photo_category_hides (
    photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    bucket TEXT NOT NULL,
    PRIMARY KEY (photo_id, bucket)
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
CREATE TABLE IF NOT EXISTS photo_edits (
    photo_id INTEGER PRIMARY KEY REFERENCES photos(id) ON DELETE CASCADE,
    exposure REAL NOT NULL, warmth INTEGER NOT NULL, skin INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS edit_backgrounds (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, image BLOB NOT NULL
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
        if "extra" not in {column["name"] for column in self.q("PRAGMA table_info(photo_edits)")}:
            self.db.execute("ALTER TABLE photo_edits ADD COLUMN extra TEXT NOT NULL DEFAULT '{}'")
        photo_columns = {column["name"] for column in self.q("PRAGMA table_info(photos)")}
        if "duplicate_of" not in photo_columns:
            self.db.execute("ALTER TABLE photos ADD COLUMN duplicate_of INTEGER")
        if "shot" not in photo_columns:  # portrait | group | candid | detail | wide (cull/quality.py)
            self.db.execute("ALTER TABLE photos ADD COLUMN shot TEXT")
        if "pick_tags" not in photo_columns:  # JSON list: why Final Selection chose this photo
            self.db.execute("ALTER TABLE photos ADD COLUMN pick_tags TEXT")
        for column in ("ai_closed REAL", "ai_talking REAL", "ai_smile REAL"):  # added for the model engines
            try:
                self.db.execute(f"ALTER TABLE faces ADD COLUMN {column}")
            except sqlite3.OperationalError:
                pass
        # The big view and compare look up a photo's burst, moment and repeats on every key press.
        self.db.executescript("""
            CREATE INDEX IF NOT EXISTS photos_burst ON photos(burst);
            CREATE INDEX IF NOT EXISTS photos_moment ON photos(moment);
            CREATE INDEX IF NOT EXISTS photos_duplicate ON photos(duplicate_of);
            CREATE INDEX IF NOT EXISTS faces_person ON faces(person_id);
        """)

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

    def backup_to(self, directory: Path, include_previews: bool = False) -> Path:
        """Publish a verified SQLite snapshot including committed WAL changes."""
        directory = directory.resolve(strict=True)
        if not directory.is_dir():
            raise ValueError("Choose an existing backup folder.")
        if directory.is_relative_to(self.folder.resolve()):
            raise ValueError("Choose a backup folder outside the event folder.")
        with tempfile.TemporaryDirectory(prefix=".slate-backup-", dir=directory) as scratch:
            partial = Path(scratch) / "catalog.db"
            with self.lock:
                target = sqlite3.connect(partial)
                try:
                    self.db.backup(target)
                    if target.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                        raise OSError("The catalog backup did not pass its integrity check.")
                finally:
                    target.close()
            output = Path(tempfile.mkdtemp(prefix=f"Slate-{self.engine.name}-", dir=directory)) / "catalog.db"
            if include_previews:
                from cull.recovery import copy_previews

                copy_previews(self.dir / "cache", output.parent / "cache")
            (output.parent / "slate-catalog.json").write_text(
                json.dumps({"engine": self.engine.name, "originals": str(self.folder)}), encoding="utf-8")
            partial.replace(output)
        return output

    def cache_path(self, photo_id: int, kind: str) -> Path:
        return self.dir / "cache" / f"{photo_id}-{kind}.jpg"

    # --- photos ---------------------------------------------------------------------------------

    def sync_sources(self, sources: list) -> tuple[int, int]:
        """Adds new files and marks changed ones for re-analysis. Returns (added, changed)."""
        known = {r["rel"]: r for r in self.q("SELECT id, rel, raw_rel, size, mtime FROM photos")}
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
            elif (
                row["size"] != stat.st_size
                or row["raw_rel"] != raw_rel
                or abs((row["mtime"] or 0) - stat.st_mtime) > 1
            ):
                rows_changed.append((stat.st_size, stat.st_mtime, raw_rel, row["id"]))
                changed += 1
        if rows_new:
            self.many("INSERT INTO photos(rel, raw_rel, size, mtime) VALUES(?,?,?,?)", rows_new)
        if rows_changed:
            self.many("UPDATE photos SET size=?, mtime=?, raw_rel=?, analysed=0 WHERE id=?", rows_changed)
        return added, changed

    def save_analysis(self, photo_id: int, result: dict, version: int) -> None:
        self.save_results([(photo_id, result, None)], version)

    def save_results(self, results: list[tuple[int, dict | None, str | None]], version: int) -> None:
        """Saves finished photos, (photo_id, result, error) each, in one transaction: one disk sync
        per batch instead of per photo, which matters on USB event drives."""
        if not results:
            return
        with self.lock:
            self.db.execute("BEGIN")
            try:
                for photo_id, result, error in results:
                    if error is not None or result is None:
                        self.db.execute("UPDATE photos SET error=?, analysed=? WHERE id=?",
                                        ((error or "Unknown error")[:300], version, photo_id))
                    else:
                        self._write_analysis(photo_id, result, version)
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.db.execute("COMMIT")

    def _write_analysis(self, photo_id: int, result: dict, version: int) -> None:
        m = result["meta"]
        self.db.execute(
            """UPDATE photos SET camera=?, camera_model=?, lens=?, iso=?, exposure=?, width=?, height=?,
               captured=?, time_source=?, features=?, dhash=?, descriptor=?, analysed=?, error=NULL
               WHERE id=?""",
            (m["camera"], m["camera_model"], m["lens"], m["iso"], m["exposure"], m["width"], m["height"],
             m["captured"], m["time_source"], json.dumps(result["features"]), result["dhash"],
             np.asarray(result["descriptor"], np.float16).tobytes(), version, photo_id),
        )
        self.db.execute("DELETE FROM deep WHERE photo_id=?", (photo_id,))
        self.db.execute("DELETE FROM faces WHERE photo_id=?", (photo_id,))
        self.db.executemany(
            """INSERT INTO faces(photo_id, box, size, confidence, blink, speech, smile, gaze_away,
               sharpness, embedding) VALUES(?,?,?,?,?,?,?,?,?,?)""",
            [(photo_id, json.dumps(f["box"]), f["size"], f["confidence"], f.get("blink"),
              f.get("speech"), f.get("smile"), f.get("gaze_away"), f.get("sharpness"),
              np.asarray(f["embedding"], np.float32).tobytes() if f.get("embedding") is not None else None)
             for f in result["faces"]],
        )

    def save_error(self, photo_id: int, message: str, version: int) -> None:
        self.save_results([(photo_id, None, message)], version)

    # --- decisions and undo ---------------------------------------------------------------------

    def decide(self, ids: list[int], *, label: str | None = "keep", rating: int | None = None,
               color: str | None = "keep", hide_bucket: str | None = None,
               replace_automatic: list[int] | None = None, compared: list[int] | None = None) -> None:
        """Sets decisions atomically, with the configured Final Selection cap."""
        from cull import final_selection

        with self.lock, self.db:
            self.db.execute("BEGIN IMMEDIATE")
            before = []
            # Chunk parameters so large selections also work with SQLite's smaller variable limits.
            picked = set(ids)
            omitted = set(replace_automatic or ()) - picked
            ids = list(dict.fromkeys([*ids, *sorted(omitted)]))
            for start in range(0, len(ids), 500):
                batch = ids[start:start + 500]
                before.extend(dict(r) for r in self.q(
                    f"""SELECT p.id, p.label, p.rating, p.color, m.omitted, p.analysed, p.error
                        FROM photos p LEFT JOIN final_members m ON m.photo_id = p.id
                        WHERE p.id IN ({','.join('?' * len(batch))})""", batch))
            if len(before) != len(ids):
                raise LookupError("Photo not found.")
            configured = final_selection.limit(self) is not None
            if configured and label == "pick" and any((not p["analysed"] or p["error"]) and p["id"] in picked for p in before):
                raise ValueError("Only photos that have been analysed successfully can be selected.")
            if configured and label != "keep":
                final_selection.ensure_capacity(
                    self, {p["id"]: (None, 1) if p["id"] in omitted else (label, 1 if label is None or label == "reject" else None) for p in before}
                )
            hidden = []
            for pid in ids:
                if pid in omitted:
                    self.x("UPDATE final_members SET omitted=1 WHERE photo_id=?", (pid,))
                    continue
                if label != "keep":
                    self.x("UPDATE photos SET label=? WHERE id=?", (label, pid))
                    if configured:
                        if label == "pick":
                            self.x("DELETE FROM final_members WHERE photo_id = ?", (pid,))
                        else:
                            self.x("INSERT OR REPLACE INTO final_members(photo_id, omitted) VALUES(?, 1)", (pid,))
                if rating is not None:
                    self.x("UPDATE photos SET rating=? WHERE id=?", (rating, pid))
                if color != "keep":
                    self.x("UPDATE photos SET color=? WHERE id=?", (color, pid))
                if hide_bucket and not self.q(
                    "SELECT 1 FROM photo_category_hides WHERE photo_id = ? AND bucket = ?", (pid, hide_bucket)
                ):
                    self.x("INSERT INTO photo_category_hides(photo_id, bucket) VALUES(?, ?)", (pid, hide_bucket))
                    hidden.append(pid)
            self.record("decide", {
                "photos": before, "hidden": hidden, "bucket": hide_bucket, "changed_label": label != "keep",
                **({"preferred": sorted(picked), "alternatives": sorted(set(compared) - picked)} if compared else {}),
            })

    def record(self, action: str, payload: Any) -> None:
        self.x("INSERT INTO history(at, action, payload) VALUES(?,?,?)", (time.time(), action, json.dumps(payload)))

    def undo(self) -> dict | None:
        """Reverses the last decision. Exports and ingests are reversed by their own modules."""
        from cull import final_selection

        with self.lock, self.db:
            self.db.execute("BEGIN IMMEDIATE")
            rows = self.q("SELECT * FROM history ORDER BY id DESC LIMIT 1")
            if not rows:
                return None
            last = rows[0]
            payload = json.loads(last["payload"])
            if last["action"] == "decide":
                decisions = payload if isinstance(payload, list) else payload["photos"]
                if isinstance(payload, list) or payload.get("changed_label", True):
                    final_selection.ensure_capacity(
                        self, {p["id"]: (p["label"], p.get("omitted")) for p in decisions}
                    )
                    self.db.executemany(
                        "UPDATE photos SET label=? WHERE id=?", [(p["label"], p["id"]) for p in decisions]
                    )
                    for p in decisions:
                        self.x("DELETE FROM final_members WHERE photo_id = ?", (p["id"],))
                        if p.get("omitted") is not None:
                            self.x("INSERT INTO final_members(photo_id, omitted) VALUES(?, ?)",
                                   (p["id"], p["omitted"]))
                self.db.executemany(
                    "UPDATE photos SET rating=?, color=? WHERE id=?",
                    [(p["rating"], p["color"], p["id"]) for p in decisions],
                )
                if isinstance(payload, dict):
                    self.db.executemany(
                        "DELETE FROM photo_category_hides WHERE photo_id = ? AND bucket = ?",
                        [(pid, payload["bucket"]) for pid in payload["hidden"]],
                    )
            elif last["action"] == "category_hide":
                self.x("DELETE FROM photo_category_hides WHERE photo_id = ? AND bucket = ?",
                       (payload["photo_id"], payload["bucket"]))
            elif last["action"] == "final_configure":
                self.put("final_limit", payload["limit"])
                self.put("final_pending", payload["pending"])
                self.put("final_people_first", payload.get("people_first", False))
                self.x("DELETE FROM final_members")
                self.db.executemany(
                    "INSERT INTO final_members(photo_id, omitted) VALUES(?, ?)", payload["members"]
                )
            self.x("DELETE FROM history WHERE id=?", (last["id"],))
            return {"action": last["action"], "payload": payload}
