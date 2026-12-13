"""Keep a local catalog and its review previews independent of the originals."""

import json
import re
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from uuid import uuid4

PREVIEW = re.compile(r"[0-9]+-(?:thumb|preview)\.jpg")


def libraries(home: Path) -> dict:
    file = home / "libraries.json"
    if not file.is_file():
        return {}
    return json.loads(file.read_text(encoding="utf-8"))


def remember(home: Path, folder: Path, store: Path, engine: str, previous=None):
    entries = libraries(home)
    if previous is not None:
        entries.pop(str(previous), None)
    entries[str(folder)] = {"id": store.name, "engine": engine}
    home.mkdir(parents=True, exist_ok=True)
    temporary = home / "libraries.partial"
    temporary.write_text(json.dumps(entries), encoding="utf-8")
    temporary.replace(home / "libraries.json")


def local_store(home: Path, folder: Path, engine: str) -> Path | None:
    item = libraries(home).get(str(folder))
    if not item:
        return None
    if item["engine"] != engine:
        raise ValueError(f"Open Slate with the {item['engine']} engine for this catalog.")
    identity = item["id"]
    if not re.fullmatch(r"[0-9a-f]{32}", identity):
        raise ValueError("The saved catalog location is invalid.")
    path = home / "catalogs" / identity
    if not (path / "catalog.db").is_file():
        raise ValueError("The saved local catalog is missing. Restore a backup to reopen this event.")
    return path


def copy_previews(source: Path, target: Path) -> int:
    target.mkdir(exist_ok=True)
    count = 0
    if source.is_dir():
        for path in source.iterdir():
            if PREVIEW.fullmatch(path.name) and not path.is_symlink() and path.is_file():
                shutil.copy2(path, target / path.name)
                count += 1
    return count


def restore(home: Path, source: Path, engine: str) -> tuple[Path, int]:
    source = source.resolve(strict=True)
    if source.is_dir():
        source = source / "catalog.db"
    descriptor = source.parent / "slate-catalog.json"
    if descriptor.is_file() and json.loads(descriptor.read_text(encoding="utf-8"))["engine"] != engine:
        raise ValueError("This backup uses another analysis engine. Reopen Slate with that engine before restoring.")
    root = home / "catalogs"
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="restore-", dir=root) as temporary:
        prepared = Path(temporary) / "catalog"
        prepared.mkdir()
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
            original.execute("PRAGMA trusted_schema=OFF")
            if original.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ValueError("This catalog did not pass its integrity check.")
            photos = {row[1] for row in original.execute("PRAGMA table_info(photos)")}
            if not {"id", "rel", "analysed", "label", "rating", "buckets"} <= photos:
                raise ValueError("Choose a Slate catalog database or a Slate backup folder.")
            with closing(sqlite3.connect(prepared / "catalog.db")) as target:
                original.backup(target)
        previews = copy_previews(source.parent / "cache", prepared / "cache")
        store = root / uuid4().hex
        prepared.rename(store)
    return store, previews


def check_originals(cat, folder: Path) -> dict:
    matched = missing = different = 0
    for row in cat.q("SELECT rel, raw_rel, size, mtime FROM photos"):
        file = (folder / row["rel"]).resolve()
        if not file.is_relative_to(folder) or not file.is_file():
            missing += 1
            continue
        stat = file.stat()
        if (row["size"] is not None and stat.st_size != row["size"]) or (
            row["mtime"] is not None and abs(stat.st_mtime - row["mtime"]) > 2
        ):
            different += 1
            continue
        matched += 1
    return {"matched": matched, "missing": missing, "different": different}
