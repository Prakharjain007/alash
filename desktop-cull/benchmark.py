"""Synthetic speed benchmark (no real photos): full-size camera JPEGs, end to end.

    .venv/Scripts/python.exe benchmark.py --count 300 --size 6000x4000 --workers 1,2,4,auto

Reports photos per second for the whole pass (decode, review copies, statistics, faces where any,
timeline, scoring). Generated images have no faces, so face models add no time here: on real
events with faces, add the per-face cost the report prints from a calibration run.
"""

from __future__ import annotations

import argparse
import os
import shutil
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from PIL import Image


def make(folder: Path, count: int, size: tuple[int, int]) -> None:
    rng = np.random.default_rng(1)
    w, h = size
    base_images = []
    for i in range(min(count, 12)):
        small = rng.integers(0, 255, (h // 16, w // 16, 3), np.uint8)
        img = Image.fromarray(small).resize((w, h), Image.Resampling.BICUBIC)  # smooth, camera-like content
        base_images.append(img)
    t0 = datetime(2026, 12, 5, 10)
    for i in range(count):
        exif = Image.Exif()
        exif[272] = "Bench Body"
        exif.get_ifd(0x8769)[36867] = (t0 + timedelta(seconds=i * 2)).strftime("%Y:%m:%d %H:%M:%S")
        base_images[i % len(base_images)].save(folder / f"IMG_{i:05d}.jpg", quality=92, exif=exif)


def _watch_memory(peak: list[int], stop: threading.Event) -> None:
    """Peak resident memory of this process plus its workers, sampled every 0.2 s."""
    try:
        import psutil
    except ImportError:
        return
    me = psutil.Process()
    while not stop.wait(0.2):
        total = 0
        for proc in [me, *me.children(recursive=True)]:
            try:
                total += proc.memory_info().rss
            except psutil.Error:
                pass
        peak[0] = max(peak[0], total)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=200)
    ap.add_argument("--size", default="6000x4000")
    ap.add_argument("--workers", default="1,auto")
    args = ap.parse_args()
    w, h = (int(v) for v in args.size.lower().split("x"))
    from cull.catalog import Catalog
    from cull.pipeline import Progress, plan_workers, run

    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src"
        src.mkdir()
        t = time.perf_counter()
        make(src, args.count, (w, h))
        print(f"made {args.count} JPEGs of {w}x{h} in {time.perf_counter() - t:.1f} s "
              f"({sum(p.stat().st_size for p in src.iterdir()) / args.count / 1e6:.1f} MB each)")
        for setting in args.workers.split(","):
            os.environ.pop("CULL_WORKERS", None)
            if setting != "auto":
                os.environ["CULL_WORKERS"] = setting
            run_dir = Path(tmp) / f"run-{setting}"
            shutil.copytree(src, run_dir)
            cat = Catalog(run_dir)
            p = Progress()
            peak = [0]
            stop = threading.Event()
            threading.Thread(target=_watch_memory, args=(peak, stop), daemon=True).start()
            start = time.perf_counter()
            run(cat, p, threading.Event())
            secs = time.perf_counter() - start
            stop.set()
            n = plan_workers() if setting == "auto" else int(setting)
            phases = ", ".join(f"{k} {v:.1f}" for k, v in p.timings.items())
            print(f"workers={setting:>4} ({n}): {secs:6.1f} s, {args.count / secs:5.1f} photos/s, "
                  f"5,000 photos in about {5000 / (args.count / secs) / 60:.1f} min, "
                  f"peak memory {peak[0] / 2**20:.0f} MB ({phases})")
            stages = ", ".join(f"{name} {value:.2f} s" for name, value in p.timings.items())
            print(f"    stages: {stages}")
            if p.timings.get("read_photos"):
                print(f"    analysis wall time per photo: {1000 * p.timings['read_photos'] / args.count:.1f} ms "
                      f"(includes worker start-up); event pass: "
                      f"{sum(v for k, v in p.timings.items() if k not in ('discover', 'read_photos')):.2f} s")
            cat.db.close()


if __name__ == "__main__":
    main()
