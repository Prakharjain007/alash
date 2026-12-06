"""The production face engine (FaceFinder + fine-tuned AuraFace) on synthetic images only.

Needs the model files from ml/ (not in the repo); skipped when they are missing. Never uses real
photos: the inputs are generated noise and flat colour, so detection should find nothing and the
embedder is exercised directly on random crops.
"""

import os
from pathlib import Path

import numpy as np
import pytest

from app.features.faces.providers import OnnxFaceEngine, _Cfg, fuse_boxes

ML = Path(__file__).resolve().parents[3] / "ml"
DETECTOR = Path(os.environ.get("FACE_TEST_DETECTOR", ML / "models" / "yunet.onnx"))
EMBEDDER = Path(os.environ.get("FACE_TEST_EMBEDDER", ML / "runs" / "round2" / "finetuned.onnx"))

pytestmark = pytest.mark.skipif(
    not (DETECTOR.exists() and EMBEDDER.exists()), reason="face model files are not on this machine"
)


@pytest.fixture(scope="module")
def engine() -> OnnxFaceEngine:
    cfg = _Cfg(
        work_side=2048,
        tile=960,
        overlap=160,
        small=64,
        mirror=True,
        fuse_iou=0.45,
        det_score=0.6,
        min_face=20,
        match_px=24,
        min_blur=15.0,
        min_quality=0.25,
    )
    return OnnxFaceEngine(str(DETECTOR), str(EMBEDDER), "alash-face-r2", cfg)


def test_no_faces_in_synthetic_images(engine: OnnxFaceEngine) -> None:
    rng = np.random.default_rng(0)
    noise = rng.integers(0, 256, (3000, 4000, 3), dtype=np.uint8)  # 12 MP: exercises tiles + mirror
    flat = np.full((800, 600, 3), (40, 90, 160), np.uint8)
    assert engine.analyze(noise) == []
    assert engine.analyze(flat) == []


def test_faceprints_are_512d_unit_vectors_and_mirror_invariant(engine: OnnxFaceEngine) -> None:
    rng = np.random.default_rng(1)
    crops = [rng.integers(0, 256, (112, 112, 3), dtype=np.uint8) for _ in range(3)]
    vectors = engine._embed(crops)
    assert vectors.shape == (3, 512)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-4)
    # mirror averaging: a crop and its mirror image get the same faceprint
    mirrored = engine._embed([np.ascontiguousarray(c[:, ::-1]) for c in crops])
    assert np.allclose((vectors * mirrored).sum(1), 1.0, atol=1e-3)


def test_selfie_skips_tiles_only_for_large_confident_faces(
    engine: OnnxFaceEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    image = np.full((640, 640, 3), 128, dtype=np.uint8)
    face = np.array(
        [[160, 140, 200, 240, 210, 210, 300, 210, 255, 250, 218, 300, 290, 300, 0.95]],
        dtype=np.float32,
    )
    passes: list[bool] = []

    def detect(_image: np.ndarray, *, tiled: bool = True) -> np.ndarray:
        passes.append(tiled)
        return face

    monkeypatch.setattr(engine, "detect", detect)
    assert len(engine.analyze_selfie(image)) == 1
    assert passes == [False]

    face[0, 14] = 0.7
    passes.clear()
    assert len(engine.analyze_selfie(image)) == 1
    assert passes == [False, True]


def test_box_fusion_merges_overlaps_and_keeps_separate_faces() -> None:
    def row(x: float, y: float, s: float, score: float) -> list[float]:
        return [x, y, s, s, *([0.0] * 10), score]

    rows = np.array([row(100, 100, 50, 0.9), row(104, 102, 50, 0.8), row(400, 100, 50, 0.7)], np.float32)
    fused = fuse_boxes(rows, 0.45)
    assert len(fused) == 2
    assert fused[0, 14] == pytest.approx(0.9)  # fused score is the best one
    assert 100 < fused[0, 0] < 104  # box is the score-weighted average
