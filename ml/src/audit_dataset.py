"""Measure dataset quality against an answer key (fake weddings only): purity, coverage, similarity stats."""
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ML = Path(__file__).resolve().parents[1]
parent = Path(sys.argv[1])
out = Path(sys.argv[2])
truth = json.loads((parent / "truth.json").read_text())


def label_for(photo, box):
    cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
    best = min(truth[photo], key=lambda t: (t[0] - cx) ** 2 + (t[1] - cy) ** 2)
    return best[2]


rows = list(csv.DictReader(open(out / "manifest.csv", encoding="utf-8")))
for tier in ("gold", "review"):
    by = defaultdict(list)
    for r in rows:
        if r["tier"].startswith(tier):
            by[r["person"]].append(label_for(r["photo"], json.loads(r["box"])))
    if not by:
        continue
    pur = [Counter(v).most_common(1)[0][1] / len(v) for v in by.values()]
    mixed = sum(p < 1 for p in pur)
    true_people = {Counter(v).most_common(1)[0][0] for v in by.values()}
    print(f"{tier:6s}: {len(by)} groups, {sum(len(v) for v in by.values())} faces, purity mean {np.mean(pur)*100:.2f}% "
          f"min {min(pur)*100:.1f}%, mixed groups {mixed}, distinct true people {len(true_people)}")

# similarity stats from the cache: same-photo pairs are guaranteed different people
for w in sorted(d for d in parent.iterdir() if d.is_dir()):
    cache = ML / "cache" / "build" / hashlib.sha1(str(w.resolve()).encode()).hexdigest()[:12]
    faces = [json.loads(l) for l in (cache / "faces.jsonl").read_text().splitlines()]
    faces = [f for f in faces if not f.get("none")]
    z = np.load(cache / "emb_auraface.npz")
    emb = dict(zip(z["ids"], z["emb"]))
    E = np.stack([emb[f["id"]] for f in faces])
    labs = np.array([label_for(f["photo"], f["box"]) for f in faces])
    photos = np.array([f["photo"] for f in faces])
    S = E @ E.T
    iu = np.triu_indices(len(E), 1)
    same = labs[iu[0]] == labs[iu[1]]
    samephoto = photos[iu[0]] == photos[iu[1]]
    gen, imp, cl = S[iu][same], S[iu][~same], S[iu][samephoto]
    q = lambda a, p: np.percentile(a, p)
    print(f"{w.name}: genuine p5/p50 {q(gen,5):.3f}/{q(gen,50):.3f} | impostor p99/p99.9/max {q(imp,99):.3f}/"
          f"{q(imp,99.9):.3f}/{imp.max():.3f} | same-photo (auto impostors) p99/p99.9/max {q(cl,99):.3f}/{q(cl,99.9):.3f}/{cl.max():.3f}")
