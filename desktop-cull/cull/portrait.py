"""Texture-preserving portrait retouch driven by semantic skin and facial landmarks."""

import cv2
import numpy as np
from PIL import Image, ImageOps


PRESETS = {
    "Natural": {"fine": 14, "medium": 42, "broad": 27, "protection": 78, "feather": 50, "opacity": 70},
    "Editorial": {"fine": 7, "medium": 29, "broad": 38, "protection": 88, "feather": 48, "opacity": 68},
    "Soft portrait": {"fine": 24, "medium": 63, "broad": 47, "protection": 72, "feather": 64, "opacity": 78},
}


def crop_region(size, face):
    width, height = size
    x, y, w, h = face
    return (max(0, round((x - w * .23) * width)), max(0, round((y - h * .23) * height)),
            min(width, round((x + w * 1.23) * width)), min(height, round((y + h * 1.23) * height)))


def alpha_mask(rgb, skin, features, settings):
    """Feather inward, excluding features and strong local colour details from the skin mask."""
    allowed = np.zeros(skin.shape, np.uint8)
    cv2.fillConvexPoly(allowed, cv2.convexHull(features[0]), 255)
    protected = np.zeros_like(allowed)
    for group in features[1:]:
        cv2.fillConvexPoly(protected, cv2.convexHull(group), 255)
    padding = max(1, round(min(skin.shape) * .016))
    protected = cv2.dilate(protected, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * padding + 1,) * 2))
    # Preserve details with unusually strong local colour such as lipstick, sindoor or jewellery.
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    chroma = lab[..., 1:] - 128
    local = cv2.GaussianBlur(chroma, (0, 0), max(1., min(skin.shape) * .032))
    vivid_detail = (np.linalg.norm(chroma, axis=-1) > 27) & (np.linalg.norm(chroma - local, axis=-1) > 12)
    mask = np.clip((skin - .78) / .18, 0, 1) * (allowed != 0) * (protected == 0) * ~vivid_detail
    if settings["feather"]:
        sigma = max(.6, min(skin.shape) * settings["feather"] / 4800)
        mask = np.minimum(mask, cv2.GaussianBlur(mask, (0, 0), sigma))
    return mask * (settings["opacity"] / 100)


def luma_delta(rgb, settings):
    """Reduce three bands of local luminance without replacing the original texture."""
    level = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    scale = min(level.shape)
    fine, medium, broad = (cv2.GaussianBlur(level, (0, 0), max(.65, scale * fraction))
                           for fraction in (.005, .018, .055))
    delta = np.zeros_like(level)
    tolerance = 20 - settings["protection"] * .14
    for detail, key in ((level - fine, "fine"), (fine - medium, "medium"), (medium - broad, "broad")):
        # Small variations get the full setting. Strong edges survive at every scale.
        weight = np.exp(-np.square(detail / tolerance))
        delta -= detail * weight * (settings[key] / 100) * .88
    # Local enhancements affect skin only and taper near white and black.
    luminance = level / 255
    headroom = 4 * luminance * (1 - luminance)
    delta += (settings["brightness"] * .24 + settings["contrast"] * (luminance - .5) * .45) * headroom
    return delta, headroom


def apply(image, settings, faces, session, *, overlay=False):
    if not faces or not settings["opacity"]:
        return image
    output = image.copy()
    for face in faces:
        box = crop_region(image.size, face)
        region = image.crop(box)
        if min(region.size) * min(1., 1400 / max(image.size)) < 32:
            continue
        sample = ImageOps.contain(region, (512, 512))
        rgb = np.asarray(sample)
        features = session.portrait_features(rgb)
        if features is None:
            continue
        skin = session.face_skin_confidence(rgb)
        if skin.shape != rgb.shape[:2]:
            skin = cv2.resize(skin, sample.size)
        mask = alpha_mask(rgb, skin, features, settings)
        if not np.any(mask > .03):
            continue
        matte = Image.fromarray(np.rint(mask * 255).astype(np.uint8)).resize(region.size, Image.Resampling.BILINEAR)
        if overlay:
            changed = Image.new("RGB", region.size, "#48e6b7")
        else:
            delta, headroom = luma_delta(rgb, settings)
            tint = headroom * (settings["warmth"] * .13)
            adjustment = np.stack((delta + tint, delta, delta - tint), axis=-1)
            variation = cv2.resize(adjustment, region.size)
            changed = Image.fromarray(np.clip(np.rint(np.asarray(region, np.float32) + variation), 0, 255).astype(np.uint8))
        output.paste(changed, box[:2], matte)
    return output
