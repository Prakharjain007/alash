"""Calibration must not count one face detected twice as two different people."""

import uuid

import numpy as np

from app.features.faces.service import same_photo_similarities


def _unit(v: np.ndarray) -> np.ndarray:
    return (v / np.linalg.norm(v, axis=1, keepdims=True)).astype(np.float32)


def test_duplicate_detections_are_not_counted_as_two_people() -> None:
    rng = np.random.default_rng(0)
    a = rng.normal(size=512)
    other = rng.normal(size=512)
    # face 0 and face 1: the same face found twice (overlapping boxes, similarity ~0.9); face 2: someone else
    matrix = _unit(np.stack([a, a + 0.35 * rng.normal(size=512), other]))
    photo = uuid.uuid4()
    boxes = np.array(
        [[0.40, 0.30, 0.10, 0.12], [0.41, 0.31, 0.10, 0.12], [0.10, 0.30, 0.10, 0.12]], np.float32
    )
    assert float(matrix[0] @ matrix[1]) > 0.8

    without_boxes = same_photo_similarities(matrix, [photo] * 3)
    with_boxes = same_photo_similarities(matrix, [photo] * 3, boxes)

    assert len(without_boxes) == 3 and without_boxes.max() > 0.8
    assert len(with_boxes) == 2 and with_boxes.max() < 0.3
