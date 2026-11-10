"""Step 4 - build the detector training set you own outright (no WIDER weights or licence risk).

  python -m detector.prepare_training --out ../data/det_train \\
      --pseudo ../data/det_pseudo/pseudo.jsonl \\
      --labels ../data/det_labels/labels.json --map ../data/det_labels/photo_map.csv \\
      --openimages <folder with images/ + oidv7 face boxes CSV>        (optional, CC-BY)

What it writes (RetinaFace-style label.txt, the format libfacedetection.train / YuNet training reads):
  <out>/images/<id>.jpg   training images, made the same way the runtime detector sees photos:
                          one copy downscaled to 1280 px (big faces) + native-resolution 960 px tiles (small faces)
  <out>/label.txt         "# images/<id>.jpg" then one line per face:
                          x y w h  l0x l0y 0.0 ... l4x l4y 0.0  1.0     (landmarks -1 when unknown)
                          ignore regions are written with w,h negative so the loader can skip them
Your corrected labels (step 3) are held out by default: they are the TEST set, not training data.
Then fine-tune YuNet (MIT) with libfacedetection.train (github.com/ShiqiYu/libfacedetection.train):
  python tools/train.py configs/yunet_n.py --cfg-options data.train.ann_file=<out>/label.txt data.train.img_prefix=<out>
  python tools/yunet2onnx.py ... -> models/yunet_wedding.onnx, then point FACE_DETECTOR_MODEL at it after
  eval_detector.py shows it beats FaceFinder on your test set.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path

import cv2
import numpy as np

from facetrain.detect import imread_any

TILE, FULL = 960, 1280


def write_items(img, faces, ignore, base_id, out_img, lines, rng, tiles_per_photo):
    H, W = img.shape[:2]
    faces = np.array(faces, np.float32).reshape(-1, 14)
    ignore = np.array(ignore, np.float32).reshape(-1, 4)

    def emit(name, crop, ox, oy, s):
        cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(str(out_img / name))
        lines.append(f"# images/{name}")
        h, w = crop.shape[:2]
        for f in faces:
            x, y, bw, bh = (f[0] - ox) * s, (f[1] - oy) * s, f[2] * s, f[3] * s
            if x < 0 or y < 0 or x + bw > w or y + bh > h or min(bw, bh) < 6:
                continue
            lm = [(f[4 + 2 * k] - ox) * s if f[4 + 2 * k] >= 0 else -1 for k in range(5)]
            lmy = [(f[5 + 2 * k] - oy) * s if f[5 + 2 * k] >= 0 else -1 for k in range(5)]
            pts = " ".join(f"{lm[k]:.1f} {lmy[k]:.1f} 0.0" for k in range(5))
            lines.append(f"{x:.1f} {y:.1f} {bw:.1f} {bh:.1f} {pts} 1.0")
        for g in ignore:
            x, y, bw, bh = (g[0] - ox) * s, (g[1] - oy) * s, g[2] * s, g[3] * s
            if x + bw > 0 and y + bh > 0 and x < w and y < h:
                lines.append(f"{x:.1f} {y:.1f} {-bw:.1f} {-bh:.1f} " + " ".join(["-1 -1 0.0"] * 5) + " 0.0")

    s = min(1.0, FULL / max(H, W))
    emit(f"{base_id}_full.jpg", cv2.resize(img, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA), 0, 0, s)
    small = [f for f in faces if min(f[2], f[3]) * s < 32]   # faces the full copy shrinks too much
    for t, f in enumerate(rng.sample(small, min(tiles_per_photo, len(small)))):
        x0 = int(np.clip(f[0] + f[2] / 2 - TILE / 2 + rng.uniform(-200, 200), 0, max(W - TILE, 0)))
        y0 = int(np.clip(f[1] + f[3] / 2 - TILE / 2 + rng.uniform(-200, 200), 0, max(H - TILE, 0)))
        emit(f"{base_id}_t{t}.jpg", img[y0:y0 + TILE, x0:x0 + TILE], x0, y0, 1.0)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", required=True)
    p.add_argument("--pseudo", default=None, help="pseudo.jsonl from pseudo_label.py")
    p.add_argument("--labels", default=None, help="Label Studio export (only with --use-test-labels)")
    p.add_argument("--map", default=None)
    p.add_argument("--use-test-labels", action="store_true", help="also train on your corrected labels (no test set left)")
    p.add_argument("--openimages", default=None, help="folder: images/*.jpg + faces.csv (ImageID,XMin,XMax,YMin,YMax)")
    p.add_argument("--tiles-per-photo", type=int, default=3)
    a = p.parse_args()
    out = Path(a.out); (out / "images").mkdir(parents=True, exist_ok=True)
    rng, lines, counts = random.Random(0), [], {"pseudo": 0, "labels": 0, "openimages": 0}

    if a.pseudo:
        for line in open(a.pseudo, encoding="utf-8"):
            r = json.loads(line)
            img = imread_any(r["path"])
            if img is not None and r["faces"]:
                write_items(img, r["faces"], r["ignore"], f"p_{r['id']}", out / "images", lines, rng, a.tiles_per_photo)
                counts["pseudo"] += 1
    if a.use_test_labels and a.labels and a.map:
        from detector.eval_detector import load_labels
        id_map = {r["id"]: r["path"] for r in csv.DictReader(open(a.map, encoding="utf-8"))}
        for pid, (g, ign) in load_labels(a.labels, id_map).items():
            img = imread_any(id_map[pid])
            faces = [[*b, *([-1.0] * 10)] for b in g]
            if img is not None and faces:
                write_items(img, faces, ign.tolist(), f"l_{pid}", out / "images", lines, rng, a.tiles_per_photo)
                counts["labels"] += 1
    if a.openimages:
        root = Path(a.openimages)
        by = {}
        for r in csv.DictReader(open(root / "faces.csv", encoding="utf-8")):
            by.setdefault(r["ImageID"], []).append(r)
        for iid, rows in by.items():
            img = imread_any(root / "images" / f"{iid}.jpg")
            if img is None:
                continue
            H, W = img.shape[:2]
            faces = [[float(r["XMin"]) * W, float(r["YMin"]) * H, (float(r["XMax"]) - float(r["XMin"])) * W,
                      (float(r["YMax"]) - float(r["YMin"])) * H, *([-1.0] * 10)] for r in rows]
            write_items(img, faces, [], f"o_{iid}", out / "images", lines, rng, a.tiles_per_photo)
            counts["openimages"] += 1
    (out / "label.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    n_img = sum(1 for x in lines if x.startswith("#"))
    print(f"Training images: {n_img} (from photos: {counts}); faces: {sum(1 for x in lines if not x.startswith('#') and not x.endswith(' 0.0'))}"
          f" -> {out / 'label.txt'}")


if __name__ == "__main__":
    main()
