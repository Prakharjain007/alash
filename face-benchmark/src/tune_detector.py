"""Improve the face FINDER using only commercially clean parts.

Building blocks (each run once per image, cached):
  yunet@1x, yunet@1x mirrored,
  yunet@1.5x / 2x / 3x tiles (+ mirrored 2x),
  scrfd500m@1x and @2x tiles   (Apache-2.0, trained on CC-BY Open Images only)
Combinations are then scored on WIDER FACE val with the same metrics as
eval_detection.py / improve_detection.py.

  --split dev   : 300 val images NOT in the 1000-image test set -> pick settings here
  --split test  : the same 1000 images used for every earlier number -> final report

usage:
  python src/tune_detector.py --split dev
  python src/tune_detector.py --split test --variants "A+ baseline" "<best from dev>"
"""
from __future__ import annotations

import argparse
import json
import pickle
import random
import time
from pathlib import Path

import cv2
import numpy as np
from tqdm import tqdm

from eval_detection import BUCKETS, DATA, average_precision, iou, load_gt, match
from improve_detection import recall_at_precision
from pipeline import MODELS, ROOT, YuNet, _session, nms

RES = ROOT / "results"
EMPTY = (np.zeros((0, 4)), np.zeros(0))


# ------------------------------------------------------------------ SCRFD-500M
class SCRFD500:
    """jeandudey/scrfd-500m-bn: fixed 640x640 input, 2 anchors/cell, sigmoid scores, no landmarks."""

    def __init__(self, score_thr: float = 0.3):
        self.sess = _session(MODELS / "scrfd_500m_bn-fp32.onnx")
        self.thr = score_thr
        self.centers = {}
        for s in (8, 16, 32):
            n = 640 // s
            ys, xs = np.mgrid[:n, :n]
            c = np.stack([xs, ys], -1).reshape(-1, 2).astype(np.float32) * s
            self.centers[s] = np.repeat(c, 2, axis=0)

    def _run640(self, tile: np.ndarray):
        canvas = np.full((640, 640, 3), 127.5, np.float32)
        canvas[: tile.shape[0], : tile.shape[1]] = tile
        x = ((canvas[..., ::-1] - 127.5) / 128.0).transpose(2, 0, 1)[None]
        outs = self.sess.run(None, {"image": np.ascontiguousarray(x, dtype=np.float32)})
        boxes, scores = [], []
        for k, s in enumerate((8, 16, 32)):
            sc = outs[k][0, :, 0]; d = outs[3 + k][0] * s
            m = sc > self.thr
            c = self.centers[s][m]
            boxes.append(np.hstack([c - d[m, :2], c + d[m, 2:]])); scores.append(sc[m])
        b, sc = np.concatenate(boxes), np.concatenate(scores)
        keep = nms(b, sc, 0.4)
        return b[keep], sc[keep]

    def __call__(self, img: np.ndarray, scale: float = 1.0, overlap: int = 128):
        if scale != 1.0:
            img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
        H, W = img.shape[:2]
        step = 640 - overlap
        bs, ss = [], []
        for y0 in range(0, max(H - overlap, 1), step):
            for x0 in range(0, max(W - overlap, 1), step):
                b, s = self._run640(img[y0:y0 + 640, x0:x0 + 640].astype(np.float32))
                if len(b):
                    bs.append(b + [x0, y0, x0, y0]); ss.append(s)
        if not bs:
            return EMPTY
        b, s = np.concatenate(bs) / scale, np.concatenate(ss)
        keep = nms(b, s, 0.4)
        return b[keep], s[keep]


# ------------------------------------------------------------------ YuNet passes
def yunet_pass(yn: YuNet, img, scale=1.0, tile=960, overlap=160):
    big = img if scale == 1.0 else cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
    H, W = big.shape[:2]
    if scale == 1.0:
        b, s, _ = yn._run(big)
        return b, s
    step = tile - overlap
    bs, ss = [], []
    for y0 in range(0, max(H - overlap, 1), step):
        for x0 in range(0, max(W - overlap, 1), step):
            b, s, _ = yn._run(big[y0:y0 + tile, x0:x0 + tile])
            if len(b):
                bs.append(b + [x0, y0, x0, y0]); ss.append(s)
    if not bs:
        return EMPTY
    b, s = np.concatenate(bs) / scale, np.concatenate(ss)
    keep = nms(b, s, 0.3)
    return b[keep], s[keep]


def unflip(b, W):
    b = b.copy(); x1 = W - b[:, 2]; x2 = W - b[:, 0]; b[:, 0], b[:, 2] = x1, x2
    return b


def raw_passes(img, yn, sc):
    W = img.shape[1]; fl = img[:, ::-1].copy()
    out, t = {}, {}

    def run(name, fn):
        t0 = time.perf_counter(); out[name] = fn(); t[name] = time.perf_counter() - t0

    run("y1", lambda: yunet_pass(yn, img, 1.0))
    run("y1f", lambda: (lambda r: (unflip(r[0], W), r[1]))(yunet_pass(yn, fl, 1.0)))
    run("y1.5", lambda: yunet_pass(yn, img, 1.5))
    run("y2", lambda: yunet_pass(yn, img, 2.0))
    run("y2f", lambda: (lambda r: (unflip(r[0], W), r[1]))(yunet_pass(yn, fl, 2.0)))
    run("y3", lambda: yunet_pass(yn, img, 3.0))
    run("s1", lambda: sc(img, 1.0))
    run("s2", lambda: sc(img, 2.0))
    return out, t


# ------------------------------------------------------------------ merging
def size_filter(b, s, max_h):
    if max_h is None or len(b) == 0:
        return b, s
    k = (b[:, 3] - b[:, 1]) < max_h
    return b[k], s[k]


def merge_nms(parts, thr=0.3):
    b = np.concatenate([p[0] for p in parts]); s = np.concatenate([p[1] for p in parts])
    if len(b) == 0:
        return EMPTY
    k = nms(b, s, thr)
    return b[k], s[k]


def merge_wbf(parts, thr=0.45, mode="max"):
    """Weighted box fusion: overlapping boxes from all passes are averaged (score-weighted).
    mode 'max'   : fused score = best score in the cluster
    mode 'vote'  : fused score = 1 - prod(1 - s)   (agreement between passes raises confidence)
    """
    b = np.concatenate([p[0] for p in parts]); s = np.concatenate([p[1] for p in parts])
    if len(b) == 0:
        return EMPTY
    order = np.argsort(-s); b, s = b[order], s[order]
    used = np.zeros(len(b), bool); ob, os_ = [], []
    ious = iou(b, b)
    for i in range(len(b)):
        if used[i]:
            continue
        m = (~used) & (ious[i] >= thr); used |= m
        w = s[m]
        ob.append((b[m] * w[:, None]).sum(0) / w.sum())
        os_.append(w.max() if mode == "max" else 1 - np.prod(1 - np.clip(w, 0, 0.999)))
    return np.array(ob), np.array(os_)


# name -> (list of (pass, max_face_height_kept or None), merge)
VARIANTS = {
    "A plain yunet":            ([("y1", None)], "nms"),
    "A+ baseline (1x+2x<64)":   ([("y1", None), ("y2", 64)], "nms"),
    "zoom 1.5x":                ([("y1", None), ("y1.5", 64)], "nms"),
    "zoom 2x<48":               ([("y1", None), ("y2", 48)], "nms"),
    "zoom 2x<96":               ([("y1", None), ("y2", 96)], "nms"),
    "zoom 2x+3x":               ([("y1", None), ("y2", 64), ("y3", 32)], "nms"),
    "A+ + mirror":              ([("y1", None), ("y1f", None), ("y2", 64), ("y2f", 64)], "nms"),
    "A+ fused (WBF max)":       ([("y1", None), ("y2", 64)], "wbf-max"),
    "A+ + mirror fused max":    ([("y1", None), ("y1f", None), ("y2", 64), ("y2f", 64)], "wbf-max"),
    "A+ + mirror fused vote":   ([("y1", None), ("y1f", None), ("y2", 64), ("y2f", 64)], "wbf-vote"),
    "2x+3x + mirror fused vote": ([("y1", None), ("y1f", None), ("y2", 64), ("y2f", 64), ("y3", 32)], "wbf-vote"),
    "SCRFD-500M alone 1x+2x":   ([("s1", None), ("s2", 64)], "nms"),
    "A+ + SCRFD fused vote":    ([("y1", None), ("y2", 64), ("s1", None), ("s2", 64)], "wbf-vote"),
    "all fused vote":           ([("y1", None), ("y1f", None), ("y2", 64), ("y2f", 64), ("y3", 32),
                                  ("s1", None), ("s2", 64)], "wbf-vote"),
}


def combine(raw, spec):
    parts, merge = spec
    p = [size_filter(*raw[name], h) for name, h in parts]
    if merge == "nms":
        return merge_nms(p)
    return merge_wbf(p, mode=merge.split("-")[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test"], default="dev")
    ap.add_argument("--variants", nargs="*", default=None)
    args = ap.parse_args()

    gt = load_gt(); names = sorted(gt); random.Random(0).shuffle(names)
    names = names[1000:1300] if args.split == "dev" else names[:1000]
    img_dir = DATA / "WIDER_val" / "images"
    cache = RES / f"cache_tune_{args.split}.pkl"
    if cache.exists():
        raws, times = pickle.loads(cache.read_bytes())
    else:
        yn, sc = YuNet(score_thr=0.3), SCRFD500(score_thr=0.3)
        raws, times = {}, []
        for n in tqdm(names, desc=f"passes ({args.split})"):
            raws[n], t = raw_passes(cv2.imread(str(img_dir / n)), yn, sc); times.append(t)
        cache.write_bytes(pickle.dumps((raws, times)))
    mean_t = {k: 1000 * np.mean([t[k] for t in times]) for k in times[0]}

    variants = {k: v for k, v in VARIANTS.items() if not args.variants or k in args.variants}
    out = {"_split": args.split, "_images": len(names), "_ms_per_pass": mean_t}
    for vname, spec in variants.items():
        recs = {b: [] for b in BUCKETS}; ngt = {b: 0 for b in BUCKETS}
        for n in names:
            boxes, scores = combine(raws[n], spec)
            for b, (lo, hi) in BUCKETS.items():
                r, k = match(boxes, scores, gt[n], lo, hi); recs[b] += r; ngt[b] += k
        row = {"ms_per_image (est.)": float(sum(mean_t[p] for p, _ in spec[0]))}
        for b in BUCKETS:
            row[f"AP {b}"] = average_precision(recs[b], ngt[b])[0]
            row[f"R@P90 {b}"] = recall_at_precision(recs[b], ngt[b], 0.90)
        out[vname] = row
        print(f"{vname:28s} AP all {row['AP all']:.4f}  AP tiny {row['AP tiny 10-20px']:.4f}  "
              f"R@P90 all {row['R@P90 all']:.4f}  R@P90 tiny {row['R@P90 tiny 10-20px']:.4f}  "
              f"AP large {row['AP large >80px']:.4f}  ~{row['ms_per_image (est.)']:.0f} ms")
    (RES / f"tune_detector_{args.split}.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
