"""Check that the GPU detector finds the same faces as the CPU (OpenCV) detector. Prints numbers only.

  python compare_detectors.py --folder <photos> [--sample 40] [--min-face 40]
"""
from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facetrain.detect import FaceDetector, imread_any  # noqa: E402
from facetrain.detect_gpu import GpuFaceDetector  # noqa: E402

ML = Path(__file__).resolve().parents[1]
EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


def iou(a, b):
    ax2, ay2, bx2, by2 = a[0] + a[2], a[1] + a[3], b[0] + b[2], b[1] + b[3]
    iw = max(0.0, min(ax2, bx2) - max(a[0], b[0]))
    ih = max(0.0, min(ay2, by2) - max(a[1], b[1]))
    inter = iw * ih
    return inter / (a[2] * a[3] + b[2] * b[3] - inter + 1e-9)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--folder", action="append", required=True)
    p.add_argument("--sample", type=int, default=0)
    p.add_argument("--min-face", type=float, default=40)
    p.add_argument("--min-score", type=float, default=0.6)
    a = p.parse_args()
    photos = sorted(q for f in a.folder for q in Path(f).rglob("*") if q.suffix.lower() in EXT and q.is_file())
    if a.sample and len(photos) > a.sample:
        photos = random.Random(1).sample(photos, a.sample)
    model = ML / "models" / "yunet.onnx"
    cpu = FaceDetector(model, score_thr=0.6, min_face=a.min_face)
    gpu = GpuFaceDetector(model, score_thr=0.6, min_face=a.min_face)
    gpu.detect(np.zeros((3000, 4000, 3), np.uint8))  # warm-up (cuDNN autotune)

    n_cpu = n_gpu = matched = 0
    lm_err, sc_err, iou_all = [], [], []
    t_cpu = t_gpu = 0.0
    identical_photos = 0
    big = 0
    for q in photos:
        img = imread_any(q)
        if img is None:
            continue
        big += max(img.shape[:2]) > 1600
        t = time.perf_counter(); fc = [f for f in cpu.detect(img) if f.score >= a.min_score]; t_cpu += time.perf_counter() - t
        t = time.perf_counter(); fg = [f for f in gpu.detect(img) if f.score >= a.min_score]; t_gpu += time.perf_counter() - t
        n_cpu += len(fc); n_gpu += len(fg)
        used, m_here = set(), 0
        for f in fc:
            best, bj = 0.0, -1
            for j, g in enumerate(fg):
                if j in used:
                    continue
                v = iou(f.box, g.box)
                if v > best:
                    best, bj = v, j
            if best >= 0.5:
                used.add(bj); matched += 1; m_here += 1
                g = fg[bj]
                lm_err.append(float(np.abs(f.landmarks - g.landmarks).mean() / max(f.size, 1)))
                sc_err.append(abs(f.score - g.score)); iou_all.append(best)
        identical_photos += (m_here == len(fc) == len(fg))
    n = len(photos)
    print(f"photos: {n} (large, tiled: {big})")
    print(f"faces CPU: {n_cpu}   faces GPU: {n_gpu}   matched: {matched}")
    print(f"CPU faces also found by GPU: {100 * matched / max(n_cpu, 1):.2f}%   "
          f"GPU faces also found by CPU: {100 * matched / max(n_gpu, 1):.2f}%")
    print(f"photos with identical face sets: {identical_photos}/{n}")
    if iou_all:
        print(f"box IoU mean {np.mean(iou_all):.4f} (min {np.min(iou_all):.3f}); landmark error mean "
              f"{100 * np.mean(lm_err):.3f}% of face size (max {100 * np.max(lm_err):.2f}%); "
              f"score diff mean {np.mean(sc_err):.5f} (max {np.max(sc_err):.4f})")
    print(f"time per photo: CPU {t_cpu / max(n, 1):.2f}s (1 thread)   GPU {t_gpu / max(n, 1):.2f}s   "
          f"speed-up x{t_cpu / max(t_gpu, 1e-9):.1f}")


if __name__ == "__main__":
    main()
