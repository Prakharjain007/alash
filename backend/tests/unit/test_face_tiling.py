"""When the costly tile pass runs (infra fix 1). Synthetic detection rows only, no images or models."""

import numpy as np

from app.features.faces.providers import _Cfg, unmirror, wants_tiles


def cfg(**overrides: object) -> _Cfg:
    base = _Cfg(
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
    for key, value in overrides.items():
        setattr(base, key, value)
    return base


def row(x: float, y: float, size: float, score: float = 0.9) -> list[float]:
    return [x, y, size, size, *([0.0] * 10), score]


def rows(*items: list[float]) -> np.ndarray:
    return np.array(items, np.float32).reshape(-1, 15)


# A 24 MP original (6000 px long side) is worked at 2048 px: factor ~0.34.
FACTOR = 2048 / 6000


def test_portrait_with_large_faces_skips_tiles() -> None:
    couple = rows(row(1000, 800, 600), row(2200, 820, 580))
    assert wants_tiles(couple, FACTOR, cfg()) is False


def test_no_faces_skips_tiles() -> None:
    assert wants_tiles(rows(), FACTOR, cfg()) is False


def test_group_shot_runs_tiles() -> None:
    group = rows(*[row(300 + i * 500, 1500, 300) for i in range(6)])
    assert wants_tiles(group, FACTOR, cfg()) is True
    assert wants_tiles(group[:5], FACTOR, cfg()) is False


def test_one_small_face_runs_tiles() -> None:
    # 150 px on the original is ~51 px at work size, under the 64 px tile threshold
    assert wants_tiles(rows(row(1000, 800, 600), row(4000, 300, 150)), FACTOR, cfg()) is True


def test_low_confidence_boxes_do_not_trigger_tiles() -> None:
    decor = rows(*[row(300 + i * 500, 300, 120, score=0.35) for i in range(8)])
    assert wants_tiles(decor, FACTOR, cfg()) is False


def test_mirror_duplicates_are_counted_once() -> None:
    three = [row(300 + i * 1500, 1500, 300) for i in range(3)]
    shifted = [row(304 + i * 1500, 1502, 300) for i in range(3)]  # same faces from the mirrored pass
    assert wants_tiles(rows(*three, *shifted), FACTOR, cfg()) is False


def test_modes_override_the_decision() -> None:
    couple = rows(row(1000, 800, 600))
    assert wants_tiles(couple, FACTOR, cfg(tile_mode="always")) is True
    group = rows(*[row(300 + i * 500, 1500, 300) for i in range(8)])
    assert wants_tiles(group, FACTOR, cfg(tile_mode="never")) is False


def test_unmirror_maps_boxes_and_swaps_landmarks() -> None:
    width = 1000
    # face at x=100..200 in the original appears at x=800..900 in the mirrored image
    lm = [830.0, 50.0, 870.0, 50.0, 850.0, 70.0, 835.0, 90.0, 865.0, 90.0]  # left eye is the image-left one
    mirrored = np.array([[800, 40, 100, 100, *lm, 0.9]], np.float32)
    back = unmirror(mirrored, width)
    assert back[0, 0] == 100
    assert back[0, 4] < back[0, 6]  # eyes stay ordered left to right after the swap
    assert back[0, 4] == 130 and back[0, 6] == 170
    assert mirrored[0, 0] == 800  # input untouched
