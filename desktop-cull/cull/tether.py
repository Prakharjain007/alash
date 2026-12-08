"""Folder-watch tethering: import each frame the camera software writes into a folder while shooting.

EOS Utility, Nikon Camera Control, Sony Imaging Edge and most tether tools save every capture into a
folder on the laptop. The watcher polls that folder (standard library only, so it behaves the same on
every file system, including network shares where change notifications are unreliable) and treats a
file as finished when its size and modification time are unchanged across two checks, it is older
than the settle time, and the camera software no longer holds it open. Finished files go through the
same verified copy as a card import (`ingest.copy_one`): the event copy and the optional backup copy
are checked by checksum before they appear, and both import manifests record them.

The watch folder is only read. Restarting resumes from the import manifest: a file already recorded
with matching copies is not hashed or copied again, and anything else falls back to the card-import
identity rule (same relative path and same BLAKE2b means already imported). RAW and JPEG of one shot
keep their relative path, so they stay paired in the event exactly as after a card import; when one
half of a pair is still being written, the finished half waits for it.
"""

from __future__ import annotations

import os
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from cull import ingest
from cull.media import RASTER, RAW

EXTENSIONS = RASTER | RAW | ingest.VIDEO
PLUGGED_POLL, BATTERY_POLL = 2.0, 5.0  # seconds between folder checks
PLUGGED_ANALYSE, BATTERY_ANALYSE = 10.0, 60.0  # least seconds between analysis passes


def default_subfolder(now: datetime | None = None) -> str:
    return f"Tethered {(now or datetime.now()):%Y-%m-%d}"


def check_folders(watch: Path, event: Path, backup: Path | None, subfolder: str) -> list[Path]:
    """Validates the setup and returns the import roots (event first, then backup).

    Raises `ValueError` when the watch folder overlaps the event or the backup, which would make
    the event scan pick up the camera's own files or import the watcher's copies again.
    """
    watch, event = watch.resolve(), event.resolve()
    for other in (event, backup.resolve() if backup else None):
        if other is not None and (watch.is_relative_to(other) or other.is_relative_to(watch)):
            raise ValueError("Choose a camera folder outside the event folder and the backup drive.")
    return ingest.import_roots(watch, event, backup, subfolder)


@dataclass
class _Seen:
    size: int
    mtime_ns: int


@dataclass
class WatchStatus:
    running: bool = False
    seen: int = 0
    waiting: int = 0
    ingested: int = 0
    backed_up: int = 0
    failed: list[str] = field(default_factory=list)
    last_error: str | None = None
    last_capture: str | None = None


def _locked(path: Path) -> bool:
    """True while another program holds the file open for writing (Windows refuses a second
    read-write open then). POSIX has no mandatory locks, so stability checks carry the decision."""
    try:
        fd = os.open(path, os.O_RDWR | getattr(os, "O_BINARY", 0))
    except PermissionError:
        return os.access(path, os.W_OK)  # a read-only file can't be opened for writing but isn't busy
    except OSError:
        return True
    os.close(fd)
    return False


class Watcher:
    """Polls one camera folder and imports finished files into the event (and backup) roots.

    `poll_once` does one check and is what the tests drive; `start` runs it on a daemon thread.
    `on_new` is called from the watcher thread with no arguments whenever files were imported and
    analysis is due; it returns False when the analyser is busy, and it is tried again later.
    """

    def __init__(self, watch: Path, event: Path, backup: Path | None = None, subfolder: str | None = None, *,
                 settle: float = 1.0, on_new: Callable[[], bool] | None = None,
                 clock: Callable[[], float] = time.time, battery: Callable[[], bool] | None = None) -> None:
        self.watch = watch.resolve()
        self.subfolder = subfolder or default_subfolder()
        self.roots = check_folders(self.watch, event, backup, self.subfolder)
        self.event_root = self.roots[0]
        self.backup_root = self.roots[1] if len(self.roots) > 1 else None
        self.settle = settle
        self.on_new = on_new
        self.clock = clock
        if battery is None:
            from cull.pipeline import on_battery

            battery = on_battery
        self.battery = battery
        self.lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last: dict[str, _Seen] = {}
        self._done: dict[str, _Seen] = {}
        self._failed: dict[str, _Seen] = {}
        self._errors: deque[str] = deque(maxlen=20)
        self._pending_analysis = False
        self._last_analysis = 0.0
        self.last_capture: str | None = None
        self._seen = self._waiting = 0
        self.ingested = len(ingest.read_manifest(self.event_root))
        self.backed_up = len(ingest.read_manifest(self.backup_root)) if self.backup_root else 0
        self._manifests = [ingest.read_manifest(root) for root in self.roots]

    # --- scanning -------------------------------------------------------------------------------

    def _candidates(self) -> dict[str, tuple[Path, _Seen]]:
        found: dict[str, tuple[Path, _Seen]] = {}
        for path in self.watch.rglob("*"):
            name = path.name
            if name.startswith((".", "~")) or path.suffix.lower() not in EXTENSIONS:
                continue
            try:
                if not path.is_file() or path.is_symlink():
                    continue
                st = path.stat()
            except OSError:
                continue  # removed or renamed between listing and stat
            found[path.relative_to(self.watch).as_posix()] = (path, _Seen(st.st_size, st.st_mtime_ns))
        return found

    def _already_imported(self, rel: str, seen: _Seen) -> bool:
        """Restart fast path: recorded in every manifest at this size, and every copy matches."""
        for root, manifest in zip(self.roots, self._manifests):
            entry = manifest.get(rel)
            if entry is None or entry.get("size") != seen.size:
                return False
            try:
                st = (root / rel).stat()
            except OSError:
                return False
            if st.st_size != seen.size or abs(st.st_mtime_ns - seen.mtime_ns) > 2_000_000_000:
                return False
        return True

    def poll_once(self) -> int:
        """One check of the camera folder. Returns how many files were imported."""
        now = self.clock()
        found = self._candidates()
        ready: list[str] = []
        waiting: set[str] = set()
        for rel, (path, seen) in found.items():
            if self._done.get(rel) == seen or self._failed.get(rel) == seen:
                continue
            previous = self._last.get(rel)
            self._last[rel] = seen
            if seen.size == 0 or previous != seen or now - seen.mtime_ns / 1e9 < self.settle or _locked(path):
                waiting.add(rel)
            else:
                ready.append(rel)
        for rel in list(self._last):
            if rel not in found:
                del self._last[rel]
        # Keep RAW+JPEG together: a finished file waits while a same-name sibling is still being written.
        busy_stems = {rel.rsplit(".", 1)[0].casefold() for rel in waiting}
        held = [rel for rel in ready if rel.rsplit(".", 1)[0].casefold() in busy_stems]
        ready = sorted(rel for rel in ready if rel not in held)

        imported, entries = 0, []
        for rel in ready:
            path, seen = found[rel]
            if self._already_imported(rel, seen):
                self._done[rel] = seen
                continue
            try:
                entry, _copied = ingest.copy_one(self.watch, self.roots, path)
            except OSError as exc:
                self._failed[rel] = seen
                self._errors.append(f"{rel}: {exc}")
                continue
            self._done[rel] = seen
            entries.append(entry)
            imported += 1
            self.last_capture = rel
        if entries:
            for root, manifest in zip(self.roots, self._manifests):
                try:
                    ingest.write_manifest(root, self.watch, entries)
                except (OSError, ValueError) as exc:
                    self._errors.append(f"Import manifest in {root}: {exc}")
                manifest.update({e["file"]: e for e in entries})
            with self.lock:
                self.ingested = len(self._manifests[0])
                self.backed_up = len(self._manifests[1]) if self.backup_root else 0
                self._pending_analysis = True
        with self.lock:
            self._waiting = len(waiting) + len(held)
            self._seen = len(found)
        self._maybe_analyse()
        return imported

    def _maybe_analyse(self) -> None:
        if not self._pending_analysis or self.on_new is None:
            return
        gap = BATTERY_ANALYSE if self.battery() else PLUGGED_ANALYSE
        now = time.monotonic()
        if self._last_analysis and now - self._last_analysis < gap:
            return
        if self.on_new():
            self._pending_analysis = False
            self._last_analysis = now

    def flush_analysis(self) -> None:
        """Asks for analysis now if anything imported hasn't been handed over yet (used on stop)."""
        self._last_analysis = 0.0
        self._maybe_analyse()

    # --- thread ---------------------------------------------------------------------------------

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="tether-watch", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 10.0) -> None:
        self._stop.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout)

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.poll_once()
            except Exception as exc:  # noqa: BLE001  (a vanished drive or share: keep watching, report it)
                self._errors.append(f"{type(exc).__name__}: {exc}"[:300])
            self._stop.wait(BATTERY_POLL if self.battery() else PLUGGED_POLL)

    def status(self) -> WatchStatus:
        with self.lock:
            return WatchStatus(
                running=self.running, seen=self._seen, waiting=self._waiting,
                ingested=self.ingested, backed_up=self.backed_up, failed=list(self._errors),
                last_error=self._errors[-1] if self._errors else None, last_capture=self.last_capture)
