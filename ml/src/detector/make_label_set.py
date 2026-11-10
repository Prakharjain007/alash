"""Step 3a - wedding test set for the detector, pre-annotated so you only correct boxes.

  python -m detector.make_label_set --parent "D:/training data" --per-wedding 25 --out ../data/det_labels

Writes (all on this PC, never printed):
  <out>/tasks.json      Label Studio import file: one task per photo with FaceFinder boxes as pre-annotations
  <out>/photo_map.csv   neutral id (W01_0007) -> real path; the deny rules keep Claude from reading it
How to label (you do the looking, Claude never sees the photos):
  1. pip install label-studio ; set LABEL_STUDIO_LOCAL_FILES_SERVING_ENABLED=true and
     LABEL_STUDIO_LOCAL_FILES_DOCUMENT_ROOT=D:\\ ; run `label-studio start`
  2. New project -> Labeling setup: "Object detection with bounding boxes", one label: face
  3. Settings -> Cloud storage -> Add Source Storage -> Local files -> the wedding folder
  4. Import tasks.json, then for each photo: delete wrong boxes, draw missed faces (also behind veils, hands,
     dupattas, backlit stages), tick "ignore" faces too blurry for anyone to recognise
  5. Export -> JSON -> save as <out>/labels.json and run eval_detector.py
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from urllib.parse import quote

from facetrain.detect import imread_any

from detector.common import finder, sample_photos


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--parent", action="append", required=True, help="folder whose sub-folders are weddings")
    p.add_argument("--per-wedding", type=int, default=25)
    p.add_argument("--out", required=True)
    p.add_argument("--score", type=float, default=0.5, help="pre-annotation score (lower = more boxes to delete)")
    a = p.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    det = finder(a.score)
    tasks, n_boxes = [], 0
    photos = sample_photos(a.parent, a.per_wedding)
    with open(out / "photo_map.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "path"])
        for pid, path in photos:
            img = imread_any(path)
            if img is None:
                continue
            H, W = img.shape[:2]
            results = []
            for k, f in enumerate(det(img)):
                x, y, bw, bh = (float(v) for v in f.box)
                results.append({"id": f"{pid}_{k}", "type": "rectanglelabels", "from_name": "label", "to_name": "image",
                                "original_width": W, "original_height": H,
                                "value": {"x": 100 * x / W, "y": 100 * y / H, "width": 100 * bw / W,
                                          "height": 100 * bh / H, "rotation": 0, "rectanglelabels": ["face"]},
                                "score": f.score})
            n_boxes += len(results)
            tasks.append({"data": {"image": "/data/local-files/?d=" + quote(str(Path(path).as_posix()).split(":", 1)[-1].lstrip("/")),
                                   "photo_id": pid},
                          "predictions": [{"model_version": "facefinder", "result": results}]})
            w.writerow([pid, path])
    (out / "tasks.json").write_text(json.dumps(tasks), encoding="utf-8")
    print(f"{len(tasks)} photos from {len({t['data']['photo_id'][:3] for t in tasks})} weddings, "
          f"{n_boxes} pre-annotated faces -> {out / 'tasks.json'}")


if __name__ == "__main__":
    main()
