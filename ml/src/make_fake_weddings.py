"""Make 2 fake 'weddings' of group photos from synthetic HSFace people (to test cluster_events.py)."""
import random
from pathlib import Path

import cv2
import lmdb
import msgpack
import numpy as np

src = r"D:\Photo Culling\ml\data\vec2face\HSFaces\hsface10k.lmdb"
dst = Path(r"D:\Photo Culling\ml\data\fake_weddings")
rng = random.Random(3)
env = lmdb.open(src, subdir=False, readonly=True, lock=False)
with env.begin() as txn:
    keys = msgpack.unpackb(txn.get(b"__keys__"))
    by = {}
    for k in keys:
        kb = k if isinstance(k, bytes) else str(k).encode()
        lab = msgpack.unpackb(txn.get(kb))[1]
        if 6000 <= lab < 6040:
            by.setdefault(lab, []).append(kb)
    labs = sorted(by)
    truth = {}
    for w, people in (("Wedding_A", labs[:20]), ("Wedding_B", labs[20:40])):
        for n in range(120):
            canvas = np.full((900, 1600, 3), rng.randint(30, 180), np.uint8)
            chosen = rng.sample(people, rng.randint(3, 5))
            placed = []
            for slot, lab in enumerate(chosen):
                face = cv2.imdecode(np.frombuffer(msgpack.unpackb(txn.get(rng.choice(by[lab])))[0], np.uint8), 1)
                s = rng.randint(140, 260)
                face = cv2.resize(face, (s, s))
                x = 40 + slot * 300 + rng.randint(0, 30)
                y = rng.randint(60, 900 - s - 20)
                canvas[y:y + s, x:x + s] = face
                placed.append((x + s / 2, y + s / 2, int(lab)))
            sub = dst / w / ("Haldi" if n % 2 else "Reception")
            sub.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(sub / f"IMG_{n:04d}.jpg"), canvas)
            truth[str(sub / f"IMG_{n:04d}.jpg")] = placed
import json
(dst / "truth.json").write_text(json.dumps(truth))
print("done ->", dst)
