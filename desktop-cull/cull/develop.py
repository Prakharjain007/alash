"""Local photo development and skin-masked retouching."""
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from cull.media import RAW
from cull.release_check import MODELS, SKIN_MODEL

MASK = MODELS / SKIN_MODEL


def load_original(path: Path) -> Image.Image:
    if path.suffix.lower() in RAW:
        import rawpy

        with rawpy.imread(str(path)) as raw:
            return Image.fromarray(raw.postprocess(use_camera_wb=True, no_auto_bright=True))
    with Image.open(path) as source:
        return ImageOps.exif_transpose(source).convert("RGB")


def suggest(image: Image.Image) -> tuple[float, int]:
    sample = np.asarray(ImageOps.contain(image, (256, 256)), dtype=np.float32)
    light = cv2.cvtColor(sample, cv2.COLOR_RGB2GRAY)
    mid, bright = np.percentile(light, [60, 98])
    exposure = min(np.log2(125 / max(mid, 1)), np.log2(245 / max(bright, 1)))
    # Adjust warmth only when enough near-neutral midtones support a cast estimate.
    neutral = sample[(light > 65) & (light < 210) & (np.ptp(sample, axis=2) < 25)]
    warmth = int(np.clip(-np.median(neutral[:, 0] - neutral[:, 2]), -12, 12)) if len(neutral) >= 100 else 0
    return round(float(np.clip(exposure, -0.45, 0.45)), 2), warmth


class SkinRetoucher(AbstractContextManager):
    """Keep one lazy segmentation engine for a sequence of renders on the same thread."""

    def __init__(self):
        self.engine = None

    def confidence(self, sample: np.ndarray, background=False) -> np.ndarray:
        import mediapipe as mp

        if self.engine is None:
            options = mp.tasks.vision.ImageSegmenterOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(MASK)),
                output_category_mask=False,
                output_confidence_masks=True,
            )
            self.engine = mp.tasks.vision.ImageSegmenter.create_from_options(options)
        result = self.engine.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=sample))
        if background:
            return result.confidence_masks[0].numpy_view().copy()
        return np.maximum(result.confidence_masks[2].numpy_view(), result.confidence_masks[3].numpy_view())

    def skin_confidence(self, sample: np.ndarray) -> np.ndarray:
        return self.confidence(sample)

    def __exit__(self, exc_type, exc_value, traceback):
        if self.engine is not None:
            engine, self.engine = self.engine, None
            engine.close()


def retouch(image: Image.Image, strength: int, *, retoucher: SkinRetoucher | None = None) -> Image.Image:
    if not strength:
        return image
    sample = ImageOps.contain(image, (768, 768)) if max(image.size) > 768 else image
    with (nullcontext(retoucher) if retoucher is not None else SkinRetoucher()) as session:
        skin = session.skin_confidence(np.asarray(sample))
    mask = np.clip((skin - 0.80) * 5, 0, 1)
    # Feather inwards to keep uncertain boundaries and non-skin detail untouched.
    feathered = cv2.GaussianBlur(cv2.erode(mask, np.ones((7, 7), np.uint8)), (7, 7), 0)
    alpha = Image.fromarray((np.minimum(mask, feathered) * (strength / 100) * 165).astype(np.uint8))
    if alpha.size != image.size:
        alpha = alpha.resize(image.size, Image.Resampling.BILINEAR)
    bounds = alpha.getbbox()
    if bounds is None:
        return image
    x0, y0, x1, y1 = bounds
    # Keep neighbouring samples for the bilateral filter at the edges of the crop.
    box = (max(0, x0 - 3), max(0, y0 - 3), min(image.width, x1 + 3), min(image.height, y1 + 3))
    original = image.crop(box)
    smooth = Image.fromarray(cv2.bilateralFilter(np.asarray(original), 7, 19, 12))
    output = image.copy()
    output.paste(Image.composite(smooth, original, alpha.crop(box)), box)
    return output


def develop(image: Image.Image, exposure: float, warmth: int, skin: int, *,
            retoucher: SkinRetoucher | None = None, contrast=0, highlights=0, shadows=0,
            saturation=0, crop="original", spots=(), background=0) -> Image.Image:
    if spots:
        image = image.copy()
        radius = max(2, round(min(image.size) * 0.012))
        for x, y in spots:
            cx, cy = round(x * (image.width - 1)), round(y * (image.height - 1))
            left, top = max(0, cx - 2 * radius), max(0, cy - 2 * radius)
            patch = np.asarray(image.crop((left, top, min(image.width, cx + 2 * radius + 1),
                                           min(image.height, cy + 2 * radius + 1))))
            mask = np.zeros(patch.shape[:2], dtype=np.uint8)
            cv2.circle(mask, (cx - left, cy - top), radius, 255, -1)
            image.paste(Image.fromarray(cv2.inpaint(patch, mask, 3, cv2.INPAINT_TELEA)), (left, top))
    if skin:
        image = retouch(image, skin, retoucher=retoucher)
    if background:
        sample = ImageOps.contain(image, (768, 768))
        with (nullcontext(retoucher) if retoucher is not None else SkinRetoucher()) as session:
            confidence = session.confidence(np.asarray(sample), background=True)
        if np.mean(confidence < 0.2) >= 0.005:
            mask = Image.fromarray((np.clip((confidence - 0.8) * 5, 0, 1) * 255).astype(np.uint8))
            mask = mask.resize(image.size, Image.Resampling.BILINEAR)
            blurred = image.filter(ImageFilter.GaussianBlur(max(1, min(image.size) * background / 4000)))
            image = Image.composite(blurred, image, mask)
    if exposure or warmth or contrast or highlights or shadows:
        gain = 2 ** exposure
        levels = np.arange(256) / 255
        curve = (levels - 0.5) * (1 + contrast / 100) + 0.5
        curve += (shadows * (1 - levels) ** 2 + highlights * levels ** 2) * levels * (1 - levels) / 60
        channels = [
            channel.point(np.clip(np.rint(curve * 255 * gain * balance), 0, 255).astype(int).tolist())
            for channel, balance in zip(image.split(), (1 + warmth / 100, 1, 1 - warmth / 100))
        ]
        image = Image.merge("RGB", channels)
    if saturation:
        image = ImageEnhance.Color(image).enhance(1 + saturation / 100)
    if crop != "original":
        a, b = map(int, crop.split(":"))
        width = min(image.width, max(1, round(image.height * a / b)))
        height = min(image.height, max(1, round(image.width * b / a)))
        left, top = (image.width - width) // 2, (image.height - height) // 2
        image = image.crop((left, top, left + width, top + height))
    return image
