"""Build a tiny nested-folder dataset from HSFace (synthetic, MIT) to smoke-test the pipeline.
Each face is placed on a larger random background so the detector + alignment path is exercised."""
import random
import sys
from pathlib import Path

import cv2
import lmdb
import msgpack
import numpy as np

src = r"D:\Photo Culling\ml\data\vec2face\HSFaces\hsface10k.lmdb"
dst = Path(r"D:\Photo Culling\ml\data\smoke_folders")
people, per = int(sys.argv[1]) if len(sys.argv) > 1 else 40, 8
env = lmdb.open(src, subdir=False, readonly=True, lock=False)
rng = random.Random(1)
with env.begin() as txn:
    keys = msgpack.unpackb(txn.get(b"__keys__"))
    by = {}
    for k in keys:
        kb = k if isinstance(k, bytes) else str(k).encode()
        lab = msgpack.unpackb(txn.get(kb))[1]
        if 5000 <= lab < 5000 + people:   # people NOT used by --lmdb-classes 200
            by.setdefault(lab, []).append(kb)
    labels = sorted(by)
    for lab in labels:
        for j, kb in enumerate(by[lab][:per]):
            face = cv2.imdecode(np.frombuffer(msgpack.unpackb(txn.get(kb))[0], np.uint8), 1)
            face = cv2.resize(face, (224, 224))
            canvas = np.full((640, 640, 3), rng.randint(40, 200), np.uint8)
            canvas += np.random.randint(0, 30, canvas.shape, dtype=np.uint8)
            y, x = rng.randint(50, 360), rng.randint(50, 360)
            canvas[y:y + 224, x:x + 224] = face
            sub = dst / f"person_{lab}" / ("haldi" if j % 2 else "")
            sub.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(sub / f"img_{j}.jpg"), canvas)
print("people:", len(labels), "->", dst)
