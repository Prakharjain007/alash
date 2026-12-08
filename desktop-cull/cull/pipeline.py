"""Runs a full pass over an event: find photos, analyse new ones in parallel, then build the
timeline, people, scores and chapters.

Built for 8 GB laptops: worker count follows CPU cores and free memory, halves on battery, and each
worker holds only small models (about 45 MB). Finished photos are saved as they complete, so a crash
or a closed lid loses at most the photos in flight.
"""

from __future__ import annotations

import multiprocessing as mp
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from cull import analysis, deep, final_selection, people, quality, scenes, scoring, story, timeline
from cull.catalog import Catalog
from cull.media import discover


SAVE_BATCH = 32  # photos per catalog transaction while analysing
SAVE_EVERY = 1.0  # seconds; the review app sees new photos at least this often


@dataclass
class Progress:
    stage: str = "idle"
    done: int = 0
    total: int = 0
    errors: int = 0
    workers: int = 0
    started: float = 0.0
    finished: float = 0.0
    message: str = ""
    per_second: float = 0.0
    log: list[str] = field(default_factory=list)
    timings: dict[str, float] = field(default_factory=dict)


def on_battery() -> bool:
    """True when the computer reports it is running on battery (unknown counts as plugged in)."""
    try:
        import psutil

        battery = psutil.sensors_battery()
    except Exception:
        return False
    return battery is not None and not battery.power_plugged


def plan_workers(eco: bool = False) -> int:
    """Cores minus one, at most one per 0.4 GB of free memory, halved on battery or in eco mode.
    CULL_WORKERS overrides it (benchmarks)."""
    if os.environ.get("CULL_WORKERS"):
        return max(1, int(os.environ["CULL_WORKERS"]))
    cores = os.cpu_count() or 2
    n = max(1, cores - 1)
    try:
        import psutil

        free_gb = psutil.virtual_memory().available / 2**30
        n = min(n, max(1, int(free_gb / 0.4)))  # a worker peaks near 250 MB with models loaded
    except Exception:
        pass
    eco = eco or on_battery()
    if eco:
        n = max(1, n // 2)
    return min(n, 8)


def _expects_work(cat: Catalog, version: int, retry_failed: bool) -> bool:
    """True when the catalog already lists photos to analyse, or is empty (a first open always has
    work). A reopened, finished event starts no workers unless the scan finds new photos."""
    rows = cat.q("""SELECT EXISTS(SELECT 1 FROM photos WHERE analysed < ? OR (? AND error IS NOT NULL)) AS todo,
                           NOT EXISTS(SELECT 1 FROM photos) AS empty""", (version, retry_failed))
    return bool(rows[0]["todo"] or rows[0]["empty"])


def run(cat: Catalog, progress: Progress, cancel: threading.Event, profile: str = "balanced",
        eco: bool = False, *, retry_failed: bool = False) -> Progress:
    if cat.engine.deep and not deep.available(auraface=cat.engine.auraface):
        progress.stage = "error"
        progress.message = "Missing DINOv2, SigLIP 2 or the selected AuraFace checkpoint. Check model setup."
        return progress
    progress.stage, progress.started, progress.message = "scanning", time.time(), "Finding photos"
    phase_start = time.perf_counter()
    version = analysis.VERSION + int(cat.engine.deep)
    n = plan_workers(eco)
    ctx = mp.get_context("spawn")
    # Workers take a second or more to start (Python, OpenCV, the face detector). When there is surely
    # work to do they start now and load while the folder is scanned, instead of after it.
    pool = ctx.Pool(n, initializer=analysis.init_worker) if _expects_work(cat, version, retry_failed) else None
    try:
        sources = discover(cat.folder)
        cat.sync_sources(sources)
        todo = cat.q("""SELECT id, rel, raw_rel FROM photos
                        WHERE analysed < ? OR (? AND error IS NOT NULL) ORDER BY rel""",
                     (version, retry_failed))
        progress.total, progress.done, progress.errors = len(todo), 0, 0
        progress.message = f"{len(sources)} photos, {len(todo)} to analyse"
        progress.timings["discover"] = time.perf_counter() - phase_start
        phase_start = time.perf_counter()
        if todo:
            progress.stage = "analysing"
            progress.workers = n
            cache = str(cat.dir / "cache")
            tasks = [(r["id"], str(cat.folder / r["rel"]), str(cat.folder / r["raw_rel"]) if r["raw_rel"] else None, cache)
                     for r in todo]
            if pool is None:
                pool = ctx.Pool(n, initializer=analysis.init_worker)
            t0 = time.time()
            # Finished photos are written in small batches (one disk sync each, at most SAVE_EVERY
            # seconds apart), so a crash still loses only a second or so of work.
            pending: list[tuple[int, dict | None, str | None]] = []
            flushed = time.monotonic()
            # Small chunks keep every worker busy to the end of the event and results arriving steadily.
            chunk = max(1, min(4, len(tasks) // (n * 8)))
            try:
                for photo_id, result, error in pool.imap_unordered(analysis.analyse, tasks, chunksize=chunk):
                    if cancel.is_set():
                        progress.stage, progress.message = "cancelled", "Stopped. Finished photos are kept."
                        return progress
                    pending.append((photo_id, result, error))
                    if error:
                        progress.errors += 1
                        progress.log.append(error)
                    progress.done += 1
                    progress.per_second = progress.done / max(0.001, time.time() - t0)
                    if len(pending) >= SAVE_BATCH or time.monotonic() - flushed >= SAVE_EVERY:
                        cat.save_results(pending, version)
                        pending, flushed = [], time.monotonic()
            finally:
                cat.save_results(pending, version)
    finally:
        if pool is not None:
            pool.terminate()
            pool.join()
    progress.timings["read_photos"] = time.perf_counter() - phase_start
    if cat.engine.deep:
        phase_start = time.perf_counter()
        try:
            deep.run(cat, progress, cancel)
        except Exception as exc:
            progress.stage = "error"
            progress.message = "The enhanced model pass stopped. Completed batches are saved. Check the models and retry."
            progress.log.append(f"{type(exc).__name__}: {exc}"[:300])
            return progress
        finally:
            progress.timings["models"] = time.perf_counter() - phase_start
        if cancel.is_set():
            progress.stage, progress.message = "cancelled", "Stopped. Finished photos are kept."
            return progress
    return finish(cat, progress, profile)


def finish(cat: Catalog, progress: Progress, profile: str = "balanced") -> Progress:
    """Everything after per-photo analysis; quick, so it reruns after any change of settings."""
    prof = scoring.PROFILES[profile]
    phase_start = time.perf_counter()
    progress.stage, progress.message = "timeline", "Aligning camera clocks"
    timeline.estimate_offsets(cat)
    progress.message = "Grouping bursts"
    eng = cat.engine
    timeline.group(cat, prof.burst_window, prof.burst_hash if eng.use_dhash else 64,
                   prof.burst_cosine + eng.burst_cosine_shift)
    progress.timings["grouping"] = time.perf_counter() - phase_start
    phase_start = time.perf_counter()
    progress.stage, progress.message = "people", "Finding people"
    people.cluster(cat)
    progress.timings["people"] = time.perf_counter() - phase_start
    phase_start = time.perf_counter()
    story.chapters(cat)
    if cat.engine.deep:
        deep.label_chapters(cat)
    elif scenes.available():
        progress.stage, progress.message = "scenes", "Naming chapters"
        scenes.label_chapters(cat)
    coverage_time = time.perf_counter() - phase_start
    progress.stage, progress.message = "scoring", "Checking subjects and framing"
    phase_start = time.perf_counter()
    quality.backfill(cat)  # catalogs analysed before these checks: measured once from the previews
    progress.timings["subject_and_framing"] = time.perf_counter() - phase_start
    progress.message = "Choosing keepers"
    phase_start = time.perf_counter()
    counts = scoring.score(cat, profile)
    progress.timings["rank_and_flags"] = time.perf_counter() - phase_start
    phase_start = time.perf_counter()
    final_selection.populate(cat)
    progress.timings["coverage_and_selection"] = coverage_time + time.perf_counter() - phase_start
    cat.put("last_analysis_timings", progress.timings)
    cat.put("similarity_rules_v3", True)
    progress.stage, progress.finished = "done", time.time()
    progress.message = f"{counts.get('ai_pick', 0)} suggested keepers"
    return progress


def run_cli(folder: str, profile: str = "balanced") -> None:
    """`python -m cull.pipeline <folder>`: analyse an event without the review app."""
    cat = Catalog(Path(folder))
    progress = Progress()
    run(cat, progress, threading.Event(), profile)
    secs = progress.finished - progress.started
    print(f"{progress.total} analysed, {progress.errors} errors, {secs:.1f} s "
          f"({progress.per_second:.1f} photos/s, {progress.workers} workers). {progress.message}")


if __name__ == "__main__":
    import sys

    run_cli(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "balanced")
