"""Wedding-specific data augmentation on aligned 112x112 BGR crops.

Simulates what goes wrong at Indian weddings:
  dim halls / night functions   -> low light + sensor noise
  stage and LED lighting        -> strong colour casts
  back-row / far faces          -> downscale-upscale (low resolution)
  camera shake, motion          -> gaussian / motion blur
  WhatsApp-forwarded selfies    -> heavy JPEG compression
  veils, dupattas, sehra        -> semi-transparent fabric over part of the face
  sunglasses, hands, flowers    -> hard occlusions
  makeup                        -> contrast / saturation shifts
  on-camera flash, spotlights   -> over-exposure with clipped highlights
  back rows in 24 MP group shots -> tiny faces: downscale, sensor noise and JPEG at the small size
  anything else in front        -> random erasing (cutout)
"""
from __future__ import annotations

import random

import cv2
import numpy as np


def _p(prob: float) -> bool:
    return random.random() < prob


def geometric(img, allow_flip: bool = True):
    if allow_flip and _p(0.5):
        img = img[:, ::-1]
    if _p(0.5):
        ang = random.uniform(-8, 8)
        sc = random.uniform(0.93, 1.07)
        tx, ty = random.uniform(-4, 4), random.uniform(-4, 4)
        M = cv2.getRotationMatrix2D((56, 56), ang, sc)
        M[:, 2] += (tx, ty)
        img = cv2.warpAffine(np.ascontiguousarray(img), M, (112, 112), borderMode=cv2.BORDER_REFLECT)
    return np.ascontiguousarray(img)


def low_light(img):
    f = img.astype(np.float32) / 255.0
    f = np.power(f, random.uniform(1.4, 2.8)) * random.uniform(0.5, 0.9)
    noise = np.random.normal(0, random.uniform(0.01, 0.04), f.shape).astype(np.float32)
    return np.clip((f + noise) * 255, 0, 255).astype(np.uint8)


def color_cast(img):
    gains = np.array([random.uniform(0.6, 1.4) for _ in range(3)], np.float32)
    return np.clip(img.astype(np.float32) * gains, 0, 255).astype(np.uint8)


def makeup_jitter(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] *= random.uniform(0.7, 1.4)
    hsv[..., 2] = (hsv[..., 2] - 128) * random.uniform(0.8, 1.25) + 128 + random.uniform(-20, 20)
    return cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR)


def low_res(img):
    s = random.randint(16, 48)
    small = cv2.resize(img, (s, s), interpolation=cv2.INTER_AREA)
    return cv2.resize(small, (112, 112), interpolation=random.choice([cv2.INTER_LINEAR, cv2.INTER_CUBIC]))


def blur(img):
    if _p(0.5):
        k = random.choice([3, 5, 7])
        return cv2.GaussianBlur(img, (k, k), 0)
    k = random.choice([5, 7, 9])
    kernel = np.zeros((k, k), np.float32)
    kernel[k // 2, :] = 1.0 / k
    M = cv2.getRotationMatrix2D((k / 2 - 0.5, k / 2 - 0.5), random.uniform(0, 180), 1.0)
    kernel = cv2.warpAffine(kernel, M, (k, k))
    kernel /= max(kernel.sum(), 1e-6)
    return cv2.filter2D(img, -1, kernel)


def back_row(img):
    """A real back-row face: only 12-32 px in the photo, noisy and JPEG-compressed at that size, then
    upscaled by the aligner. Harsher and more realistic than a clean downscale."""
    s = random.randint(12, 32)
    small = cv2.resize(img, (s, s), interpolation=cv2.INTER_AREA).astype(np.float32)
    small += np.random.normal(0, random.uniform(2, 8), small.shape).astype(np.float32)
    small = np.clip(small, 0, 255).astype(np.uint8)
    ok, enc = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, random.randint(40, 85)])
    small = cv2.imdecode(enc, cv2.IMREAD_COLOR) if ok else small
    return cv2.resize(small, (112, 112), interpolation=random.choice([cv2.INTER_LINEAR, cv2.INTER_CUBIC]))


def flash(img):
    """On-camera flash or a stage spotlight: brighter, flatter, highlights clipped, sometimes from one side."""
    f = img.astype(np.float32) * random.uniform(1.25, 1.8) + random.uniform(10, 40)
    if _p(0.5):
        ramp = np.linspace(random.uniform(0.7, 1.0), random.uniform(1.0, 1.4), 112, dtype=np.float32)
        f *= (ramp[None, :, None] if _p(0.5) else ramp[None, ::-1, None])
    return np.clip(f, 0, 255).astype(np.uint8)


def cutout(img):
    """Random erasing of one block (not a whole half of the face)."""
    out = img.copy()
    h, w = random.randint(16, 44), random.randint(16, 44)
    y, x = random.randint(0, 112 - h), random.randint(0, 112 - w)
    out[y:y + h, x:x + w] = np.random.randint(0, 255, (h, w, 3), dtype=np.uint8) if _p(0.5) else img.mean((0, 1))
    return out


def jpeg(img):
    ok, enc = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, random.randint(20, 70)])
    return cv2.imdecode(enc, cv2.IMREAD_COLOR) if ok else img


def veil(img):
    """Semi-transparent fabric over the top or one side of the face."""
    out = img.astype(np.float32)
    mask = np.zeros((112, 112), np.float32)
    mode = random.choice(["top", "side", "lower"])
    if mode == "top":
        mask[: random.randint(25, 55), :] = 1
    elif mode == "side":
        w = random.randint(20, 45)
        if _p(0.5):
            mask[:, :w] = 1
        else:
            mask[:, 112 - w:] = 1
    else:
        mask[random.randint(70, 90):, :] = 1
    mask = cv2.GaussianBlur(mask, (15, 15), 0)
    color = np.array([random.randint(60, 255) for _ in range(3)], np.float32)
    texture = np.random.normal(0, 18, (112, 112, 1)).astype(np.float32)
    fabric = np.clip(color + texture, 0, 255)
    alpha = random.uniform(0.25, 0.6) * mask[..., None]
    return np.clip(out * (1 - alpha) + fabric * alpha, 0, 255).astype(np.uint8)


def hard_occlusion(img):
    out = img.copy()
    if _p(0.4):  # sunglasses band
        y = random.randint(40, 50)
        out[y:y + random.randint(12, 18), 22:90] = random.randint(0, 40)
    else:  # hand / flowers / mic: random rectangle (not covering both eyes)
        h, w = random.randint(15, 40), random.randint(15, 40)
        y, x = random.randint(55, 112 - h), random.randint(0, 112 - w)
        out[y:y + h, x:x + w] = np.random.randint(0, 255, 3)
    return out


def augment(img: np.ndarray, strength: float = 1.0, allow_flip: bool = True) -> np.ndarray:
    """Random wedding-style augmentation. strength=0 -> flip/shift only.
    allow_flip=False when the caller already decided the flip (clean-teacher distillation sees the same flip)."""
    img = geometric(img, allow_flip)
    s = strength
    if _p(0.25 * s):
        img = low_light(img)
    if _p(0.25 * s):
        img = color_cast(img)
    if _p(0.25 * s):
        img = makeup_jitter(img)
    elif _p(0.12 * s):
        img = flash(img)
    if _p(0.18 * s):
        img = low_res(img)
    elif _p(0.10 * s):
        img = back_row(img)
    if _p(0.15 * s):
        img = blur(img)
    if _p(0.12 * s):
        img = veil(img)
    if _p(0.08 * s):
        img = hard_occlusion(img)
    elif _p(0.08 * s):
        img = cutout(img)
    if _p(0.25 * s):
        img = jpeg(img)
    if _p(0.05 * s):
        img = cv2.cvtColor(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    return img
