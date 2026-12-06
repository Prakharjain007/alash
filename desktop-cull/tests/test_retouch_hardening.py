import sys
from types import SimpleNamespace

import numpy as np
from PIL import Image

from cull import develop


def test_retouch_reuses_engine_and_keeps_pixels_outside_mask(monkeypatch):
    calls = []
    confidence = np.zeros((80, 100), dtype=np.float32)
    confidence[15:65, 20:80] = 1
    masks = [SimpleNamespace(numpy_view=lambda: confidence)] * 4
    engine = SimpleNamespace(
        segment=lambda _: SimpleNamespace(confidence_masks=masks),
        close=lambda: calls.append("closed"),
    )

    def create(_):
        calls.append("created")
        return engine

    vision = SimpleNamespace(
        ImageSegmenterOptions=lambda **kwargs: kwargs,
        ImageSegmenter=SimpleNamespace(create_from_options=create),
    )
    module = SimpleNamespace(
        tasks=SimpleNamespace(vision=vision, BaseOptions=lambda **kwargs: kwargs),
        Image=lambda **kwargs: kwargs,
        ImageFormat=SimpleNamespace(SRGB="RGB"),
    )
    monkeypatch.setitem(sys.modules, "mediapipe", module)
    pixels = np.repeat(np.tile([108, 114] * 50, (80, 1))[:, :, None], 3, axis=2).astype(np.uint8)
    original = Image.fromarray(pixels)
    with develop.SkinRetoucher() as retoucher:
        assert develop.develop(original, 0, 0, 0, retoucher=retoucher) is original
        assert not calls
        first = develop.develop(original, 0, 0, 100, retoucher=retoucher)
        second = develop.develop(original, 0, 0, 100, retoucher=retoucher)
        assert calls == ["created"]
    assert calls == ["created", "closed"]
    result = np.asarray(first)
    np.testing.assert_array_equal(result, np.asarray(second))
    np.testing.assert_array_equal(result[confidence == 0], pixels[confidence == 0])
    np.testing.assert_array_equal(np.asarray(original), pixels)
    assert np.any(result[30:50, 40:60] != pixels[30:50, 40:60])


def test_retouch_with_no_confident_skin_leaves_original(monkeypatch):
    original = Image.new("RGB", (40, 60), (128, 110, 100))
    with develop.SkinRetoucher() as retoucher:
        monkeypatch.setattr(retoucher, "skin_confidence", lambda _: np.full((60, 40), 0.79))
        assert develop.retouch(original, 100, retoucher=retoucher) is original
