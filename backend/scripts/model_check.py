"""Checks the face model on this machine: same numbers as the dev PC, and how fast it runs.

No photos are involved: it embeds fixed synthetic crops and times detection on a synthetic
2048 px image. Run it on a new server (for example the ARM beta server) and compare the
fingerprint with the reference in docs/DEPLOYMENT.md. Values should agree to about 3 decimals;
bigger differences mean the model files or ONNX Runtime build differ.

    uv run python scripts/model_check.py
    docker compose run --rm --no-deps api uv run --no-sync python scripts/model_check.py
"""

import platform
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings
from app.features.faces.providers import OnnxFaceEngine, get_engine


def main() -> int:
    engine = get_engine()
    if not isinstance(engine, OnnxFaceEngine):
        print("FACE_PROVIDER is not onnx: nothing to check")
        return 1
    rng = np.random.default_rng(0)
    crops = [rng.integers(0, 256, (112, 112, 3), dtype=np.uint8) for _ in range(4)]
    probe = np.random.default_rng(1).standard_normal(512).astype(np.float32)
    vectors = engine._embed(crops)
    fingerprint = [round(float(v[: len(probe)] @ probe[: v.shape[0]]), 4) for v in vectors]

    image = np.random.default_rng(2).integers(0, 256, (1365, 2048, 3), dtype=np.uint8)
    engine.analyze(image)  # warm-up
    start = time.perf_counter()
    for _ in range(3):
        engine.analyze(image)
    per_photo = (time.perf_counter() - start) / 3

    print(f"machine      {platform.machine()} / {platform.processor() or platform.platform()}")
    print(f"model        {get_settings().face_model_version} (dim {vectors.shape[1]})")
    print(f"fingerprint  {fingerprint}")
    print(f"analysis     {per_photo:.2f} s per 2048 px photo")
    return 0


if __name__ == "__main__":
    sys.exit(main())
