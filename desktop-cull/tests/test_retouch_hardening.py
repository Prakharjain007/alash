import sys
from types import SimpleNamespace

import numpy as np
from PIL import Image

from cull import develop, portrait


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


def test_portrait_keeps_landmarks_and_unselected_faces_untouched():
    class FaceModel:
        def portrait_features(self, rgb):
            h, w = rgb.shape[:2]
            rect = lambda left, top, right, bottom: np.array(
                [(left * w, top * h), (right * w, top * h), (right * w, bottom * h), (left * w, bottom * h)], np.int32)
            return [rect(.1, .1, .9, .9), rect(.28, .34, .45, .45), rect(.52, .34, .7, .45),
                    rect(.4, .64, .6, .71)]

        def face_skin_confidence(self, rgb):
            return np.ones(rgb.shape[:2], np.float32)

    yy, xx = np.mgrid[:200, :460]
    tone = 115 + 3 * ((xx + yy) % 2) + 5 * np.sin(xx / 3)
    rgb = np.rint(np.stack((tone + 19, tone, tone - 14), axis=-1)).astype(np.uint8)
    # A strongly coloured forehead detail should survive the skin-only enhancement.
    rgb[57:63, 108:114] = (198, 26, 48)
    original = Image.fromarray(rgb)
    first, second = [.08, .15, .32, .72], [.60, .15, .32, .72]
    settings = {**portrait.PRESETS["Natural"], "face_box": first, "brightness": 55}
    output = np.asarray(develop.portrait_retouch(original, settings, [first, second], FaceModel()))

    np.testing.assert_array_equal(output[:, 245:], rgb[:, 245:])
    np.testing.assert_array_equal(output[83:90, 76:82], rgb[83:90, 76:82])
    np.testing.assert_array_equal(output[58:62, 109:113], rgb[58:62, 109:113])
    assert np.any(output[100:120, 82:95] > rgb[100:120, 82:95])
    mask = np.asarray(develop.portrait_retouch(original, settings, [first, second], FaceModel(), overlay=True))
    assert np.any(mask[100:120, 82:95, 1] > rgb[100:120, 82:95, 1])
    np.testing.assert_array_equal(mask[:, 245:], rgb[:, 245:])


def test_portrait_skips_unconfirmed_faces_and_zero_opacity():
    original = Image.new("RGB", (160, 160), (150, 118, 89))
    faces = [[.15, .15, .7, .7]]
    session = SimpleNamespace(portrait_features=lambda _: None)
    masked = develop.portrait_retouch(original, {"brightness": 100}, faces, session)
    assert masked.tobytes() == original.tobytes()
    assert develop.portrait_retouch(original, {"opacity": 0}, faces, None) is original
