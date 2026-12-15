"""Infra fix 1 check: does adaptive tiling keep recall while cutting detection time?

Runs the backend's production engine (backend/app/features/faces/providers.py) on WIDER FACE val
(public dataset, internal evaluation only) in three settings and prints numbers only:

  old       every photo tiled, tiles mirrored too (the setting before fix 1)
  adaptive  tiles only on group shots or when a small face is seen; tiles not mirrored (new default)
  never     full passes only (lower bound)

Metric: AP at IoU >= 0.5 per face-height bucket (same rules as eval_detection.py), ms per image,
and the share of images that ran the tile pass. WIDER images are ~1 MP, so tiles here are 2x
upscaled; on 24 MP wedding originals the tile pass costs far more, so the time saved is larger.

usage (from the repo root):
  backend\\.venv\\Scripts\\python.exe face-benchmark\\src\\eval_tiling.py --n 1000
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))
from app.features.faces import providers  # noqa: E402
from app.features.faces.providers import OnnxFaceEngine, _Cfg  # noqa: E402

DATA = REPO / "face-benchmark" / "data"
OUT = REPO / "face-benchmark" / "results" / "tiling.json"
DETECTOR = REPO / "ml" / "models" / "yunet.onnx"
EMBEDDER = REPO / "ml" / "runs" / "round2" / "finetuned.onnx"  # loaded by the engine, unused here
BUCKETS = {"all": (10, 1e9), "tiny 10-20px": (10, 20), "small 20-40px": (20, 40),
           "medium 40-80px": (40, 80), "large >80px": (80, 1e9)}
SETTINGS = {
    "old": {"tile_mode": "always", "mirror_tiles": True},
    "adaptive": {"tile_mode": "adaptive", "mirror_tiles": False},
    "never": {"tile_mode": "never", "mirror_tiles": False},
}


def load_gt() -> dict[str, np.ndarray]:
    lines = (DATA / "wider_face_split" / "wider_face_val_bbx_gt.txt").read_text().splitlines()
    out, i = {}, 0
    while i < len(lines):
        name = lines[i].strip(); n = int(lines[i + 1]); i += 2
        rows = []
        for _ in range(max(n, 1)):
            v = lines[i].split(); i += 1
            if n:
                x, y, w, h = map(float, v[:4])
                rows.append([x, y, x + w, y + h, int(v[7])])
        out[name] = np.array(rows, dtype=np.float32).reshape(-1, 5)
    return out


def iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ix1 = np.maximum(a[:, None, 0], b[None, :, 0]); iy1 = np.maximum(a[:, None, 1], b[None, :, 1])
    ix2 = np.minimum(a[:, None, 2], b[None, :, 2]); iy2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(ix2 - ix1, 0, None) * np.clip(iy2 - iy1, 0, None)
    area_a = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1]); area_b = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return inter / (area_a[:, None] + area_b[None, :] - inter + 1e-9)


def match(dets, scores, gt, lo, hi):
    h = gt[:, 3] - gt[:, 1]
    ign_gt = (gt[:, 4] > 0) | (h < lo) | (h >= hi)
    order = np.argsort(-scores); dets, scores = dets[order], scores[order]
    used = np.zeros(len(gt), bool)
    ious = iou(dets, gt[:, :4]) if len(gt) and len(dets) else np.zeros((len(dets), len(gt)))
    res = []
    for d in range(len(dets)):
        cand = np.where(~ign_gt & ~used & (ious[d] >= 0.5))[0] if len(gt) else []
        if len(cand):
            used[cand[np.argmax(ious[d, cand])]] = True
            res.append((scores[d], 1, 0)); continue
        if len(gt) and np.any(ign_gt & (ious[d] >= 0.5)):
            res.append((scores[d], 0, 1))
        else:
            dh = dets[d, 3] - dets[d, 1]
            res.append((scores[d], 0, int(dh < lo * 0.8 or dh >= hi * 1.25)))
    return res, int((~ign_gt).sum())


def average_precision(records, n_gt):
    r = np.array([x for x in records if not x[2]], dtype=np.float64).reshape(-1, 3)
    if n_gt == 0:
        return float("nan"), float("nan")
    r = r[np.argsort(-r[:, 0])]
    tp = np.cumsum(r[:, 1]); fp = np.cumsum(1 - r[:, 1])
    rec = tp / n_gt; prec = tp / np.maximum(tp + fp, 1e-9)
    mprec = np.concatenate([[0], prec, [0]]); mrec = np.concatenate([[0], rec, [rec[-1] if len(rec) else 0]])
    for i in range(len(mprec) - 2, -1, -1):
        mprec[i] = max(mprec[i], mprec[i + 1])
    idx = np.where(mrec[1:] != mrec[:-1])[0]
    return float(np.sum((mrec[idx + 1] - mrec[idx]) * mprec[idx + 1])), float(rec[-1]) if len(rec) else 0.0


def engine_for(**overrides: object) -> OnnxFaceEngine:
    cfg = _Cfg(work_side=2048, tile=960, overlap=160, small=64, mirror=True, fuse_iou=0.45, det_score=0.6,
               min_face=20, match_px=24, min_blur=15.0, min_quality=0.25)
    for key, value in overrides.items():
        setattr(cfg, key, value)
    return OnnxFaceEngine(str(DETECTOR), str(EMBEDDER), "bench", cfg)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=1000, help="random val images (3226 = all)")
    args = parser.parse_args()

    gt = load_gt()
    names = sorted(gt); random.Random(0).shuffle(names); names = names[: args.n]
    img_dir = DATA / "WIDER_val" / "images"

    # count how often the tile pass runs
    calls = {"tiled": 0}
    original = providers.wants_tiles

    def counting(*a, **k):
        decision = original(*a, **k)
        calls["tiled"] += int(decision)
        return decision

    providers.wants_tiles = counting

    results = {}
    for key, overrides in SETTINGS.items():
        engine = engine_for(**overrides)
        calls["tiled"] = 0
        recs = {b: [] for b in BUCKETS}; ngt = {b: 0 for b in BUCKETS}
        t_total = 0.0
        for i, name in enumerate(names, 1):
            img = cv2.imread(str(img_dir / name))
            t0 = time.perf_counter(); rows = engine.detect(img); t_total += time.perf_counter() - t0
            boxes = np.stack([rows[:, 0], rows[:, 1], rows[:, 0] + rows[:, 2], rows[:, 1] + rows[:, 3]], 1) \
                if len(rows) else np.zeros((0, 4), np.float32)
            for b, (lo, hi) in BUCKETS.items():
                r, n = match(boxes, rows[:, 14] if len(rows) else np.zeros(0), gt[name], lo, hi)
                recs[b] += r; ngt[b] += n
            if i % 100 == 0:
                print(f"{key}: {i}/{len(names)}", flush=True)
        row = {"ms_per_image": 1000 * t_total / len(names), "share_tiled": calls["tiled"] / len(names)}
        for b in BUCKETS:
            ap, rc = average_precision(recs[b], ngt[b])
            row[f"AP {b}"] = ap; row[f"maxRecall {b}"] = rc; row[f"faces {b}"] = ngt[b]
        results[key] = row
        print(key, json.dumps({k: round(v, 4) for k, v in row.items()}, indent=1), flush=True)

    results["_images"] = args.n
    OUT.write_text(json.dumps(results, indent=2))
    old, new = results["old"], results["adaptive"]
    print("\nadaptive vs old:")
    print(f"  time per image: {new['ms_per_image']:.0f} ms vs {old['ms_per_image']:.0f} ms "
          f"({old['ms_per_image'] / max(new['ms_per_image'], 1e-9):.1f}x faster), "
          f"{100 * new['share_tiled']:.0f}% of images tiled")
    for b in BUCKETS:
        print(f"  AP {b}: {new[f'AP {b}']:.3f} vs {old[f'AP {b}']:.3f} "
              f"({100 * (new[f'AP {b}'] - old[f'AP {b}']):+.1f} points)")
    print("saved", OUT)


if __name__ == "__main__":
    main()
