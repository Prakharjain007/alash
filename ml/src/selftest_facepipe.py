"""End-to-end self-test of facepipe on the synthetic weddings (known identities in truth.json). Numbers only.

For every person in a wedding: one of their faces acts as the selfie, the rest of their photos are the targets.
Reports photo-level precision / recall of "Your photos" and of "Your photos + Maybe you".
"""
from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facepipe.config import PipeConfig  # noqa: E402
from facepipe.detector import FaceFinder  # noqa: E402
from facepipe.embedder import Embedder  # noqa: E402
from facepipe.event_index import build_index, list_photos  # noqa: E402
from facepipe.search import search  # noqa: E402

ML = Path(__file__).resolve().parents[1]


def main(model=None):
    root = ML / "data" / "fake_weddings"
    truth = json.loads((root / "truth.json").read_text())
    cfg = PipeConfig()
    if model:
        cfg.recog_model = model
    finder, emb = FaceFinder(cfg), Embedder(cfg)
    tot = defaultdict(float)
    for wed in sorted(d for d in root.iterdir() if d.is_dir()):
        photos = list_photos(wed)
        t0 = time.time()
        idx = build_index(photos, cfg, finder, emb, threads=4, log=lambda m: None)
        dt = (time.time() - t0) / len(photos)
        # label every detected face with the nearest truth centre (if inside its box)
        lab = np.full(len(idx.face_photo), -1)
        n_truth = sum(len(truth.get(p, [])) for p in photos)
        for i, (pi, b) in enumerate(zip(idx.face_photo, idx.boxes)):
            for cx, cy, pid in truth.get(idx.photos[pi], []):
                if b[0] <= cx <= b[0] + b[2] and b[1] <= cy <= b[1] + b[3]:
                    lab[i] = pid
        found = int((lab >= 0).sum())
        g = idx.group
        pure = [len(set(lab[g == k])) == 1 for k in np.unique(g[g >= 0])]
        stats = defaultdict(float)
        for pid in np.unique(lab[lab >= 0]):
            faces = np.flatnonzero(lab == pid)
            if len(faces) < 3:
                continue
            q = faces[np.argmax(idx.quality[faces])]               # the "selfie"
            target = set(int(idx.face_photo[f]) for f in faces) - {int(idx.face_photo[q])}
            r = search(idx.emb, idx.face_photo, idx.matchable, idx.group, idx.th, idx.emb[q:q + 1], cfg)
            sure = {p for p, _ in r["sure"]} - {int(idx.face_photo[q])}
            both = sure | {p for p, _ in r["maybe"]} - {int(idx.face_photo[q])}
            for name, got in (("sure", sure), ("both", both)):
                stats[f"{name}_tp"] += len(got & target); stats[f"{name}_n"] += len(got)
            stats["targets"] += len(target); stats["people"] += 1
        print(f"{wed.name}: {len(photos)} photos, {dt:.2f}s/photo | faces detected+labelled {found}/{n_truth} "
              f"| groups {len(pure)} (pure {100 * np.mean(pure) if pure else 0:.0f}%) | th sure {idx.th['sure']:.3f} "
              f"maybe {idx.th['maybe']:.3f} [{idx.th['source']}]")
        for name in ("sure", "both"):
            P = stats[f"{name}_tp"] / max(stats[f"{name}_n"], 1); R = stats[f"{name}_tp"] / max(stats["targets"], 1)
            print(f"   {'Your photos' if name == 'sure' else '+ Maybe you'}: precision {100 * P:.1f}%  recall {100 * R:.1f}%"
                  f"  ({int(stats['people'])} people searched)")
        for k, v in stats.items():
            tot[k] += v
    return tot


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
