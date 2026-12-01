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

from cull import analysis, deep, people, scenes, scoring, story, timeline
from cull.catalog import Catalog
from cull.media import discover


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
        battery = psutil.sensors_battery()
        if battery is not None and not battery.power_plugged:
            eco = True
    except Exception:
        pass
    if eco:
        n = max(1, n // 2)
    return min(n, 8)


def run(cat: Catalog, progress: Progress, cancel: threading.Event, profile: str = "balanced",
        eco: bool = False) -> Progress:
    progress.stage, progress.started, progress.message = "scanning", time.time(), "Finding photos"
    sources = discover(cat.folder)
    added, changed = cat.sync_sources(sources)
    todo = cat.q("SELECT id, rel, raw_rel FROM photos WHERE analysed < ? ORDER BY rel", (analysis.VERSION,))
    progress.total, progress.done, progress.errors = len(todo), 0, 0
    progress.message = f"{len(sources)} photos, {len(todo)} to analyse"
    if todo:
        progress.stage = "analysing"
        n = plan_workers(eco)
        progress.workers = n
        cache = str(cat.dir / "cache")
        tasks = [(r["id"], str(cat.folder / r["rel"]), str(cat.folder / r["raw_rel"]) if r["raw_rel"] else None, cache)
                 for r in todo]
        ctx = mp.get_context("spawn")
        t0 = time.time()
        with ctx.Pool(n, initializer=analysis.init_worker) as pool:
            for photo_id, result, error in pool.imap_unordered(analysis.analyse, tasks, chunksize=4):
                if cancel.is_set():
                    pool.terminate()
                    progress.stage, progress.message = "cancelled", "Stopped. Finished photos are kept."
                    return progress
                if error:
                    cat.save_error(photo_id, error, analysis.VERSION)
                    progress.errors += 1
                    progress.log.append(error)
                else:
                    cat.save_analysis(photo_id, result, analysis.VERSION)  # type: ignore[arg-type]
                progress.done += 1
                progress.per_second = progress.done / max(0.001, time.time() - t0)
    if cat.engine.deep:
        if not deep.available():
            progress.stage, progress.message = "error", "Model files missing: run tools/export_models.py once."
            return progress
        deep.run(cat, progress, cancel)
        if cancel.is_set():
            progress.stage, progress.message = "cancelled", "Stopped. Finished photos are kept."
            return progress
    return finish(cat, progress, profile)


def finish(cat: Catalog, progress: Progress, profile: str = "balanced") -> Progress:
    """Everything after per-photo analysis; quick, so it reruns after any change of settings."""
    prof = scoring.PROFILES[profile]
    progress.stage, progress.message = "timeline", "Aligning camera clocks"
    timeline.estimate_offsets(cat)
    progress.message = "Grouping bursts"
    eng = cat.engine
    timeline.group(cat, prof.burst_window, prof.burst_hash if eng.use_dhash else 64,
                   prof.burst_cosine + eng.burst_cosine_shift)
    progress.stage, progress.message = "people", "Finding people"
    people.cluster(cat)
    progress.stage, progress.message = "scoring", "Choosing keepers"
    counts = scoring.score(cat, profile)
    story.chapters(cat)
    if cat.engine.deep:
        deep.label_chapters(cat)
    elif scenes.available():
        progress.stage, progress.message = "scenes", "Naming chapters"
        scenes.label_chapters(cat)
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
