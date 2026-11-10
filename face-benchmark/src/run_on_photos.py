"""Speed + face count on full-size photos, and visual check.

  python src/run_on_photos.py                      # synthetic 24 MP crowd photos made from WIDER val
  python src/run_on_photos.py "D:/path/to/wedding" # your own photos (JPG), first 50

Configurations (how each would really run on a 24 MP original):
  A   YuNet on image downscaled to 2048 px long side
  A+  YuNet 2048 px pass + native-resolution tiles (catches back rows)
  B   RetinaFace-R34 on image downscaled to 2048 px
  B+  RetinaFace-R34 on image downscaled to 3072 px
Also times AuraFace per face (align + embed).
Annotated images go to results/annotated/.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

from pipeline import ROOT, AuraFace, FaceFinder, RetinaFace, YuNet, YuNetTiled, align

CONFIGS = {
    "A   YuNet@2048": lambda: YuNet(max_side=2048),
    "A+  YuNet@2048+native tiles": lambda: YuNetTiled(upscale=1.0, tile=1280, overlap=200, max_side=2048),
    "A++ FaceFinder (2048 + native tiles + mirror, fused)": lambda: FaceFinder(),
    "B   RetinaFace-R34@2048": lambda: RetinaFace(max_side=2048),
    "B+  RetinaFace-R34@3072": lambda: RetinaFace(max_side=3072),
}
SCORE = 0.6  # operating threshold for counting faces


def synthetic_photos(n=5):
    """Crowd scenes from WIDER val, upscaled to 6000x4000 (like a 24 MP original)."""
    src = ROOT / "data" / "WIDER_val" / "images"
    picks = sorted((src / "12--Group").glob("*.jpg"))[:n] or sorted(src.rglob("*.jpg"))[:n]
    for p in picks:
        img = cv2.imread(str(p))
        yield p.name, cv2.resize(img, (6000, 4000), interpolation=cv2.INTER_CUBIC)


def own_photos(folder, n=50):
    for p in sorted(Path(folder).glob("*.[jJ][pP]*[gG]"))[:n]:
        yield p.name, cv2.imread(str(p))


def main():
    photos = list(own_photos(sys.argv[1]) if len(sys.argv) > 1 else synthetic_photos())
    out_dir = ROOT / "results" / "annotated"; out_dir.mkdir(parents=True, exist_ok=True)
    aura = AuraFace()
    report = {"photos": len(photos), "source": sys.argv[1] if len(sys.argv) > 1 else "synthetic 24MP from WIDER 12--Group"}
    for key, make in CONFIGS.items():
        det = make()
        det(photos[0][1])  # warm-up
        t_det, t_emb, faces = 0.0, 0.0, 0
        for name, img in photos:
            t0 = time.perf_counter(); b, s, l = det(img); t_det += time.perf_counter() - t0
            keep = s >= SCORE; b, l = b[keep], l[keep]; faces += len(b)
            t0 = time.perf_counter()
            if len(l):
                aura.embed([align(img, x) for x in l])
            t_emb += time.perf_counter() - t0
            vis = img.copy()
            for x1, y1, x2, y2 in b.astype(int):
                cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 255, 0), 6)
            tag = key.split()[0].replace("+", "plus")
            cv2.imwrite(str(out_dir / f"{Path(name).stem}_{tag}.jpg"),
                        cv2.resize(vis, None, fx=0.35, fy=0.35), [cv2.IMWRITE_JPEG_QUALITY, 80])
        n = len(photos)
        report[key] = {"faces found (score>=0.6)": faces, "faces per photo": faces / n,
                       "detect s/photo": t_det / n, "embed ms/face": 1000 * t_emb / max(faces, 1),
                       "total s/photo": (t_det + t_emb) / n}
        print(key, report[key])
    (ROOT / "results" / "photos_speed.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
