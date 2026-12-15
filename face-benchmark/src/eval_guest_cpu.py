"""Can the guest AI pipeline run on CPU? Times every step with the backend's own code. Numbers only.

Inputs are public WIDER FACE val images and synthetic faceprints; never wedding photos.

  1. Find Me selfie: decode + detect + align + faceprint (OnnxFaceEngine.analyze_selfie), on WIDER
     images that hold one large face (a stand-in for a phone selfie).
  2. Event search: faces.service.search over a synthetic event of 5k / 20k / 50k faceprints
     (512-d, with people groups, as in production).
  3. People groups for an event (faces.service.group_people), a background job.
  4. Upload detection on a 24 MP photo (6000 x 4000, a WIDER image upscaled), old vs adaptive tiling,
     for a group shot and for a portrait.

usage (from the repo root):
  backend\\.venv\\Scripts\\python.exe face-benchmark\\src\\eval_guest_cpu.py
"""
from __future__ import annotations

import json
import os
import platform
import random
import statistics
import sys
import time
import uuid
from pathlib import Path

os.environ.setdefault("ENV", "development")
os.environ.setdefault("SECRET_KEY", "benchmark-only-secret-key-not-used-0123456789abcdef")
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://bench@localhost:5433/bench_unused")

import cv2  # noqa: E402
import numpy as np  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "backend"))
from app.features.faces.providers import OnnxFaceEngine, _Cfg  # noqa: E402
from app.features.faces.service import EventIndex, group_people, search  # noqa: E402

DATA = REPO / "face-benchmark" / "data"
OUT = REPO / "face-benchmark" / "results" / "guest_cpu.json"
DETECTOR = REPO / "ml" / "models" / "yunet.onnx"
EMBEDDER = REPO / "ml" / "runs" / "round2" / "finetuned.onnx"


def engine_for(**overrides: object) -> OnnxFaceEngine:
    cfg = _Cfg(work_side=2048, tile=960, overlap=160, small=64, mirror=True, fuse_iou=0.45, det_score=0.6,
               min_face=20, match_px=24, min_blur=15.0, min_quality=0.25)
    for key, value in overrides.items():
        setattr(cfg, key, value)
    return OnnxFaceEngine(str(DETECTOR), str(EMBEDDER), "bench", cfg)


def load_gt() -> dict[str, np.ndarray]:
    lines = (DATA / "wider_face_split" / "wider_face_val_bbx_gt.txt").read_text().splitlines()
    out, i = {}, 0
    while i < len(lines):
        name = lines[i].strip(); n = int(lines[i + 1]); i += 2
        rows = []
        for _ in range(max(n, 1)):
            v = lines[i].split(); i += 1
            if n:
                rows.append([float(v[2]), float(v[3]), int(v[7])])  # w, h, invalid
        out[name] = np.array(rows, dtype=np.float32).reshape(-1, 3)
    return out


def ms(samples: list[float]) -> dict[str, float]:
    s = sorted(samples)
    return {"median_ms": round(1000 * statistics.median(s), 1),
            "p95_ms": round(1000 * s[min(len(s) - 1, int(0.95 * len(s)))], 1), "runs": len(s)}


def synthetic_index(n: int, rng: np.random.Generator) -> EventIndex:
    people = max(1, n // 12)  # ~12 faces a person in a wedding
    centres = rng.standard_normal((people, 512)).astype(np.float32)
    person = rng.integers(0, people, n)
    matrix = centres[person] + 0.9 * rng.standard_normal((n, 512)).astype(np.float32)
    matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
    photo_ids = [uuid.uuid4() for _ in range(n // 4 + 1)]
    return EventIndex(
        stamp=(n, None, 0), face_ids=[uuid.uuid4() for _ in range(n)],
        photo_ids=[photo_ids[i // 4] for i in range(n)], matrix=matrix,
        matchable=rng.random(n) > 0.2, person=np.where(rng.random(n) > 0.3, person, -1).astype(np.int64),
        sure=0.45, maybe=0.33,
    )


def main() -> None:
    rng = np.random.default_rng(0)
    gt = load_gt()
    img_dir = DATA / "WIDER_val" / "images"
    results: dict[str, object] = {
        "machine": {"cpu": platform.processor(), "logical_cores": os.cpu_count()},
    }

    # 1. selfies: one valid face, at least 200 px high
    selfie_names = [n for n, r in gt.items() if len(r) == 1 and r[0, 2] == 0 and r[0, 1] >= 200]
    random.Random(0).shuffle(selfie_names)
    engine = engine_for()
    times, found = [], 0
    for name in selfie_names[:40]:
        data = (img_dir / name).read_bytes()
        t0 = time.perf_counter()
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        faces = engine.analyze_selfie(img)
        times.append(time.perf_counter() - t0)
        found += int(len(faces) >= 1)
    results["selfie"] = {**ms(times[2:]), "images": len(times), "face_found": found}
    print("selfie", results["selfie"], flush=True)

    # 2. search inside one event
    search_rows = {}
    for n in (5_000, 20_000, 50_000):
        index = synthetic_index(n, rng)
        query = index.matrix[0] + 0.3 * rng.standard_normal(512).astype(np.float32)
        query /= np.linalg.norm(query)
        times = []
        for _ in range(12):
            t0 = time.perf_counter(); search(index, [query, index.matrix[1]]); times.append(time.perf_counter() - t0)
        search_rows[f"{n} faces"] = {**ms(times[2:]), "index_mb": round(index.matrix.nbytes / 1e6, 1)}
        print("search", n, search_rows[f"{n} faces"], flush=True)
    results["search_two_selfies"] = search_rows

    # 3. people groups (background job)
    group_rows = {}
    for n in (5_000, 20_000):
        index = synthetic_index(n, rng)
        t0 = time.perf_counter(); groups = group_people(index.matrix, index.photo_ids, 0.5)
        group_rows[f"{n} faces"] = {"seconds": round(time.perf_counter() - t0, 2), "groups": len(groups)}
        print("groups", n, group_rows[f"{n} faces"], flush=True)
    results["people_groups"] = group_rows

    # 4. 24 MP upload detection, old vs adaptive
    def pick(min_faces: int, max_faces: int) -> list[str]:
        names = [n for n, r in gt.items() if min_faces <= int((r[:, 2] == 0).sum()) <= max_faces
                 and (max_faces > 2 or r[:, 1].max() >= 150)]
        random.Random(1).shuffle(names)
        return names[:5]

    shots = {"group shot (15-60 faces)": pick(15, 60), "portrait (1-2 large faces)": pick(1, 2)}
    detect_rows = {}
    for label, names in shots.items():
        for mode, overrides in {"old": {"tile_mode": "always", "mirror_tiles": True},
                                "adaptive": {}}.items():
            eng = engine_for(**overrides)
            times = []
            for name in names:
                small = cv2.imread(str(img_dir / name))
                big = cv2.resize(small, (6000, 4000), interpolation=cv2.INTER_CUBIC)
                t0 = time.perf_counter(); eng.analyze(big); times.append(time.perf_counter() - t0)
            detect_rows[f"{label}, {mode}"] = {"median_s": round(statistics.median(times), 2), "runs": len(times)}
            print("detect", label, mode, detect_rows[f"{label}, {mode}"], flush=True)
    results["upload_24mp"] = detect_rows

    OUT.write_text(json.dumps(results, indent=2))
    print("saved", OUT)


if __name__ == "__main__":
    main()
