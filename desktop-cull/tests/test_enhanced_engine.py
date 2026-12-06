import json
from pathlib import Path

import numpy as np

from cull import deep, pipeline
from cull.catalog import Catalog
from cull.engines import ENGINES


def test_enhanced_engine_requires_only_public_model_assets(tmp_path, monkeypatch):
    monkeypatch.setattr(deep, "MODELS", tmp_path)
    monkeypatch.setattr(deep, "CONFIG", tmp_path / "deep_models.json")
    monkeypatch.setattr(deep, "TEXT", tmp_path / "siglip2_text.npz")
    deep.CONFIG.write_text(json.dumps({
        "dinov2": {"file": "dino.onnx"},
        "siglip2": {"file": "sig.onnx"},
    }))
    np.savez(deep.TEXT, logit_scale=1)
    for name in ("dino.onnx", "sig.onnx"):
        (tmp_path / name).touch()
    assert deep.available()
    assert ENGINES["hybrid"].sface and ENGINES["models"].sface
    deep.CONFIG.write_text("invalid manifest")
    assert not deep.available()


def test_failed_batch_is_retriable(tmp_path, monkeypatch):
    import threading

    monkeypatch.setenv("CULL_ENGINE", "hybrid")
    cat = Catalog(Path(tmp_path))
    cat.x("INSERT INTO photos(rel, analysed) VALUES(?, ?)", ("test.jpg", 5))
    monkeypatch.setattr(deep, "available", lambda **_: True)
    monkeypatch.setattr(deep, "_load", lambda **_: {})
    monkeypatch.setattr(pipeline, "discover", lambda _folder: [])

    def fail(_cat, _ids):
        raise RuntimeError("Inference failed")

    monkeypatch.setattr(deep, "_photo_batch", fail)
    result = pipeline.run(cat, pipeline.Progress(), threading.Event())
    assert result.stage == "error"
    assert result.done == 0
    assert not cat.q("SELECT photo_id FROM deep")



def test_auraface_uses_a_separate_catalog(tmp_path, monkeypatch):
    monkeypatch.setenv("CULL_ENGINE", "hybrid")
    monkeypatch.setenv("CULL_FACE_MODEL", "sface")
    standard = Catalog(tmp_path)
    monkeypatch.setenv("CULL_FACE_MODEL", "auraface")
    tuned = Catalog(tmp_path)
    assert standard.dir != tuned.dir
    assert tuned.engine.auraface and not tuned.engine.sface
