"""Find a person in a folder of event photos using a selfie (quick real-world check).

  python match.py --selfie me.jpg --photos "D:/Sharma Wedding" --model auraface
  python match.py --selfie me.jpg --photos "D:/Sharma Wedding" --model ../runs/<run>/best.pt --threshold 0.35

Writes matches.csv (photo, similarity, face box) and copies nothing.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facetrain.data import IMG_EXT  # noqa: E402
from facetrain.detect import FaceDetector, align, imread_any  # noqa: E402
from facetrain.models import build_backbone, embed  # noqa: E402

ML = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--selfie", required=True)
    p.add_argument("--photos", required=True)
    p.add_argument("--model", default="auraface", help="'auraface' or path to best.pt")
    p.add_argument("--threshold", type=float, default=0.35)
    p.add_argument("--out", default="matches.csv")
    a = p.parse_args()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = (build_backbone("auraface", ML / "models" / "auraface" / "glintr100.onnx") if a.model == "auraface"
             else build_backbone("checkpoint", a.model)).to(dev)
    det = FaceDetector(ML / "models" / "yunet.onnx")

    s = imread_any(a.selfie)
    faces = det.detect(s)
    if not faces:
        sys.exit("No face found in the selfie.")
    f = max(faces, key=lambda x: x.size)
    q = embed(model, [align(s, f.landmarks)], dev)[0]

    rows = []
    photos = [x for x in Path(a.photos).rglob("*") if x.suffix.lower() in IMG_EXT]
    for i, ph in enumerate(photos):
        img = imread_any(ph)
        if img is None:
            continue
        fs = det.detect(img)
        if not fs:
            continue
        E = embed(model, [align(img, x.landmarks) for x in fs], dev)
        sims = E @ q
        j = int(np.argmax(sims))
        if sims[j] >= a.threshold:
            rows.append((str(ph), float(sims[j]), [int(v) for v in fs[j].box]))
        if (i + 1) % 50 == 0:
            print(f"{i+1}/{len(photos)} photos scanned, {len(rows)} matches")
    rows.sort(key=lambda r: -r[1])
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["photo", "similarity", "box_xywh"])
        w.writerows(rows)
    print(f"{len(rows)} matching photos out of {len(photos)} -> {a.out}")


if __name__ == "__main__":
    main()
