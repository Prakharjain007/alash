"""Card import: copy a memory card into the event folder, optionally to a backup drive at the same
time, and check every copy against the card by checksum. The card is only read, never changed.

Copies are written to a temporary name and renamed only after the checksum matches, so a pulled
card or a full drive never leaves a half-written photo that looks complete. A file already present
with the same content is skipped, which makes a re-run after an interruption resume where it was.
"""

from __future__ import annotations

import hashlib
from contextlib import ExitStack
import json
import os
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PureWindowsPath

from cull.media import RASTER, RAW

VIDEO = {".mp4", ".mov", ".mts", ".m2ts", ".avi", ".mxf"}
CHUNK = 4 * 1024 * 1024


@dataclass
class IngestReport:
    copied: int = 0
    skipped: int = 0
    failed: list[str] = field(default_factory=list)
    bytes: int = 0
    seconds: float = 0.0


def _hash(path: Path) -> str:
    h = hashlib.blake2b(digest_size=20)
    with path.open("rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def _copy_verified(src: Path, dests: list[Path], source_digest: str) -> None:
    """Writes every destination in one read of the source, then re-reads each to verify."""
    temps: list[Path] = []
    try:
        with ExitStack() as stack, src.open("rb") as f:
            handles = []
            for destination in dests:
                destination.parent.mkdir(parents=True, exist_ok=True)
                handle = stack.enter_context(tempfile.NamedTemporaryFile(
                    dir=destination.parent, suffix=".partial", delete=False))
                temps.append(Path(handle.name))
                handles.append(handle)
            for block in iter(lambda: f.read(CHUNK), b""):
                for handle in handles:
                    handle.write(block)
            for handle in handles:
                handle.flush()
                os.fsync(handle.fileno())
        if any(_hash(temp) != source_digest for temp in temps):
            raise OSError(f"Copy of {src.name} didn't match the card")
        for temp, destination in zip(temps, dests):
            if destination.exists():
                raise FileExistsError(f"Destination appeared during import: {destination.name}")
            shutil.copystat(src, temp)
            os.replace(temp, destination)
    finally:
        for temp in temps:
            temp.unlink(missing_ok=True)


def import_roots(card: Path, event: Path, backup: Path | None, subfolder: str | None) -> list[Path]:
    card = card.resolve()
    name = subfolder or f"{datetime.now():%Y-%m-%d} {card.name or 'card'}".strip()
    win = PureWindowsPath(name)
    if len(win.parts) != 1 or win.drive or win.is_reserved() or name in {".", ".."}:
        raise ValueError("Choose a single folder name for the card import.")
    roots = []
    for base in (event, backup):
        if base is None:
            continue
        base = base.resolve()
        root = (base / name).resolve()
        if root.parent != base or root.is_relative_to(card) or card.is_relative_to(root):
            raise ValueError("The import destination must be separate from the source card.")
        if any(root.is_relative_to(other) or other.is_relative_to(root) for other in roots):
            raise ValueError("The backup must use a separate destination.")
        roots.append(root)
    return roots


def write_manifest(root: Path, card: Path, verified: list[dict]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    manifest_file = root / "import-manifest.json"
    try:
        previous = json.loads(manifest_file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        previous = {"files": []}
    entries = previous.get("files") if isinstance(previous, dict) else None
    if not isinstance(entries, list) or any(
        not isinstance(entry, dict) or not isinstance(entry.get("file"), str) for entry in entries
    ):
        raise ValueError("The previous import manifest is invalid.")
    # Keep earlier verification records when today's card contains only a later batch.
    records = {entry["file"]: entry for entry in entries + verified}
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=root,
                                         suffix=".partial", delete=False) as handle:
            temp = Path(handle.name)
            json.dump({"card": str(card), "at": datetime.now().isoformat(timespec="seconds"),
                       "files": list(records.values())}, handle, indent=1)
        temp.replace(manifest_file)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def copy_one(card: Path, roots: list[Path], src: Path) -> tuple[dict, bool]:
    """Copies one file from `card` to the same relative path under every root, verified by checksum.

    A destination that already holds the same content is left alone (the identity rule: relative
    path plus BLAKE2b). Returns the manifest entry and whether anything was written. Raises
    `OSError` (including `FileExistsError` for a different file at the same path).
    """
    rel = src.relative_to(card)
    dests = [root / rel for root in roots]
    digest = _hash(src)
    pending = []
    for root, destination in zip(roots, dests):
        if destination.is_symlink() or not destination.parent.resolve().is_relative_to(root):
            raise OSError(f"Destination points outside the import folder: {destination.name}")
        if not destination.exists():
            pending.append(destination)
        elif _hash(destination) != digest:
            raise FileExistsError(f"A different file already exists: {destination.name}")
    if pending:
        _copy_verified(src, pending, digest)
    return {"file": rel.as_posix(), "blake2b": digest, "size": src.stat().st_size}, bool(pending)


def read_manifest(root: Path) -> dict[str, dict]:
    """Verified entries already recorded under an import root, by relative path (empty when none)."""
    try:
        data = json.loads((root / "import-manifest.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}
    entries = data.get("files") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return {}
    return {e["file"]: e for e in entries if isinstance(e, dict) and isinstance(e.get("file"), str)}


def ingest(card: Path, event: Path, backup: Path | None = None, subfolder: str | None = None,
           progress=None) -> IngestReport:
    """Copies photos and videos from `card` into `event/<subfolder>` (default: today's date and the
    card's folder name), mirrored into `backup` when given."""
    t0 = time.time()
    report = IngestReport()
    roots = import_roots(card, event, backup, subfolder)
    files = [p for p in card.rglob("*") if p.is_file() and not p.is_symlink() and not p.name.startswith("._")
             and p.suffix.lower() in RASTER | RAW | VIDEO]
    manifest = []
    for i, src in enumerate(sorted(files)):
        rel = src.relative_to(card)
        try:
            entry, copied = copy_one(card, roots, src)
            if copied:
                report.copied += 1
                report.bytes += entry["size"]
            else:
                report.skipped += 1
            manifest.append(entry)
        except OSError as exc:
            report.failed.append(f"{rel.as_posix()}: {exc}")
        if progress:
            progress(i + 1, len(files))
    report.seconds = time.time() - t0
    for root in roots:
        try:
            write_manifest(root, card, manifest)
        except (OSError, ValueError) as exc:
            report.failed.append(f"Import manifest in {root}: {exc}")
    return report
