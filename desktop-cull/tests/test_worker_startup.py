"""Worker start-up: MediaPipe loads after the worker is ready, and workers start during the scan."""

import threading

import pytest
from PIL import Image

from cull import analysis, pipeline
from cull.catalog import Catalog
from cull.media import discover


def test_worker_is_ready_before_the_landmarker_loads(monkeypatch):
    monkeypatch.setenv("CULL_ENGINE", "classic")
    monkeypatch.delenv("CULL_NO_LANDMARKS", raising=False)
    if not (analysis.MODELS / "face_landmarker.task").exists():
        pytest.skip("face landmarker model not installed")
    analysis.init_worker(warm=False)
    assert "yunet" in analysis._models
    assert "landmarker" not in analysis._models
    assert analysis.ensure_landmarker() is True
    first = analysis._models["landmarker"]
    assert analysis.ensure_landmarker() is True
    assert analysis._models["landmarker"] is first  # loaded once per worker


def test_landmarker_switched_off_never_loads(monkeypatch):
    monkeypatch.setenv("CULL_ENGINE", "classic")
    monkeypatch.setenv("CULL_NO_LANDMARKS", "1")
    analysis.init_worker()
    assert analysis.ensure_landmarker() is False
    assert "landmarker" not in analysis._models


def test_workers_start_during_the_scan_only_when_work_is_expected(tmp_path, monkeypatch):
    monkeypatch.setenv("CULL_ENGINE", "classic")
    monkeypatch.setenv("CULL_WORKERS", "1")
    Image.effect_noise((256, 192), 30).convert("RGB").save(tmp_path / "a.jpg")
    catalog = Catalog(tmp_path)
    version = analysis.VERSION
    assert pipeline._expects_work(catalog, version, False)  # a new event always has work
    catalog.sync_sources(discover(tmp_path))
    assert pipeline._expects_work(catalog, version, False)
    done = pipeline.run(catalog, pipeline.Progress(), threading.Event())
    assert done.stage == "done" and done.total == 1
    assert not pipeline._expects_work(catalog, version, False)  # reopening starts no workers
    pid = catalog.q("SELECT id FROM photos")[0]["id"]
    catalog.save_error(pid, "Drive unavailable", version)
    assert not pipeline._expects_work(catalog, version, False)
    assert pipeline._expects_work(catalog, version, True)
