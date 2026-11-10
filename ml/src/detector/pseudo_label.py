"""Step 5 - self-training labels from unlabelled wedding photos (no drawing needed).

  python -m detector.pseudo_label --parent "D:/training data" --per-wedding 400 --out ../data/det_pseudo

Two independent FaceFinder runs per photo (standard work size 2048, and a second view at 3072 with no
mirror) must agree (IoU >= 0.6) and both be confident (>= 0.85) for a face to become a label. Faces only one
run finds, or found with medium confidence, become IGNORE regions: training neither rewards nor punishes them.
Output (never printed): <out>/pseudo.jsonl  {"id", "path", "faces": [[x,y,w,h, 10 landmarks]], "ignore": [[x,y,w,h]]}
Correct a sample in Label Studio (make_label_set.py) before trusting it for training.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from facepipe.config import PipeConfig
from facepipe.detector import FaceFinder
from facetrain.detect import imread_any

from detector.common import iou, sample_photos


def run(det, img):
    faces = det(img)
    boxes = np.array([f.box for f in faces], np.float32).reshape(-1, 4)
    lms = np.array([f.landmarks.reshape(-1) for f in faces], np.float32).reshape(-1, 10)
    scores = np.array([f.score for f in faces], np.float32)
    return boxes, lms, scores


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--parent", action="append", required=True)
    p.add_argument("--per-wedding", type=int, default=400)
    p.add_argument("--out", required=True)
    p.add_argument("--sure", type=float, default=0.85)
    p.add_argument("--agree-iou", type=float, default=0.6)
    a = p.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    det_a = FaceFinder(PipeConfig(det_score=0.4))
    det_b = FaceFinder(PipeConfig(det_score=0.4, work_side=3072, mirror=False))
    n_lab = n_ign = n_ph = 0
    with open(out / "pseudo.jsonl", "w", encoding="utf-8") as fh:
        for pid, path in sample_photos(a.parent, a.per_wedding, seed=1):
            img = imread_any(path)
            if img is None:
                continue
            ba, la, sa = run(det_a, img)
            bb, _, sb = run(det_b, img)
            m = iou(ba, bb) if len(ba) and len(bb) else np.zeros((len(ba), len(bb)))
            faces, ignore = [], []
            for i in range(len(ba)):
                j = int(np.argmax(m[i])) if m.shape[1] else -1
                agree = j >= 0 and m[i, j] >= a.agree_iou
                if agree and sa[i] >= a.sure and sb[j] >= a.sure:
                    faces.append([*map(float, ba[i]), *map(float, la[i])])
                else:
                    ignore.append([*map(float, ba[i])])
            for j in range(len(bb)):   # faces only the second view found
                if not m.shape[0] or m[:, j].max() < a.agree_iou:
                    ignore.append([*map(float, bb[j])])
            fh.write(json.dumps({"id": pid, "path": path, "faces": faces, "ignore": ignore}) + "\n")
            n_lab += len(faces); n_ign += len(ignore); n_ph += 1
            if n_ph % 100 == 0:
                print(f"  {n_ph} photos: {n_lab} confident faces, {n_ign} ignore regions", flush=True)
    print(f"Done: {n_ph} photos, {n_lab} confident faces (labels), {n_ign} ignore regions -> {out / 'pseudo.jsonl'}")


if __name__ == "__main__":
    main()
