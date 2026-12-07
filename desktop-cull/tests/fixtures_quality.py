"""Generated images for the subject, framing and album tests (no real photos)."""

from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageFilter

from tests.test_engine import scene

SIZE = (1500, 1000)


def horizon(angle: float, seed: int = 0) -> Image.Image:
    """Sky over a textured field with a straight horizon, rotated by `angle` degrees."""
    rng = np.random.default_rng(seed)
    w, h = SIZE
    pixels = np.zeros((h, w, 3), np.uint8)
    pixels[: h // 2] = (170, 200, 235)
    pixels[h // 2:] = (70, 110, 60)
    pixels = np.clip(pixels.astype(int) + rng.integers(0, 25, (h, w, 3)), 0, 255).astype(np.uint8)
    rotated = Image.fromarray(pixels).rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor=(120, 120, 120))
    return rotated.crop((150, 100, w - 150, h - 100)).resize(SIZE)


def shallow_depth(seed: int) -> Image.Image:
    """A sharp, small subject on a strongly blurred background (a ring or decor detail shot)."""
    pixels = np.asarray(scene(seed).filter(ImageFilter.GaussianBlur(12))).copy()
    cv2.circle(pixels, (760, 500), 120, (230, 200, 60), 18)
    for i in range(40):
        cv2.line(pixels, (660 + 5 * i, 420), (660 + 5 * i, 580), (30, 30, 30), 1)
    return Image.fromarray(pixels)


def motion_blur(image: Image.Image, length: int = 31) -> Image.Image:
    kernel = np.zeros((length, length), np.float32)
    kernel[length // 2, :] = 1 / length
    return Image.fromarray(cv2.filter2D(np.asarray(image), -1, kernel))


def blank(level: int = 40) -> Image.Image:
    rng = np.random.default_rng(level)
    w, h = SIZE
    small = rng.normal(level, 2, (h // 10, w // 10)).clip(0, 255).astype(np.uint8)
    return Image.fromarray(small).resize(SIZE, Image.Resampling.BICUBIC).convert("RGB")
