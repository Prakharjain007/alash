"""End-to-end engine tests on generated images (no real photos are used anywhere)."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageFilter

from cull import exporter, ingest, scoring, story, timeline
from cull.catalog import Catalog
from cull.pipeline import Progress, finish, run


def scene(seed: int, size=(1500, 1000)) -> Image.Image:
    """A textured synthetic scene: random shapes on a gradient, deterministic per seed."""
    rng = np.random.default_rng(seed)
    w, h = size
    y, x = np.mgrid[0:h, 0:w]
    base = np.stack([(x / w * 255 * rng.random()), (y / h * 255 * rng.random()), np.full((h, w), 128 * rng.random())], -1)
    img = base.astype(np.uint8)
    for _ in range(40):
        cx, cy, r = rng.integers(0, w), rng.integers(0, h), rng.integers(10, 120)
        color = rng.integers(0, 255, 3)
        mask = (x - cx) ** 2 + (y - cy) ** 2 < r * r
        img[mask] = color
    noise = rng.integers(0, 30, img.shape, dtype=np.uint8)
    return Image.fromarray(np.clip(img.astype(int) + noise - 15, 0, 255).astype(np.uint8))


def save(img: Image.Image, path: Path, when: datetime, model: str, serial: str) -> None:
    exif = Image.Exif()
    exif[272] = model
    sub = exif.get_ifd(0x8769)
    sub[36867] = when.strftime("%Y:%m:%d %H:%M:%S")
    sub[42033] = serial
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, quality=90, exif=exif)


@pytest.fixture()
def event(tmp_path: Path) -> Path:
    """Two cameras (B's clock 7 minutes slow), three scenes shot as bursts by both, one soft frame,
    one blown-out frame, and a chapter break after a long pause."""
    t0 = datetime(2026, 12, 5, 10, 0, 0)
    folder = tmp_path / "event"
    for s in range(3):
        base = scene(s)
        for k in range(3):
            frame = base.rotate(k * 0.3)
            when = t0 + timedelta(minutes=s * 5, seconds=k)
            if s == 1 and k == 1:
                frame = frame.filter(ImageFilter.GaussianBlur(6))  # the soft frame
            save(frame, folder / "A" / f"A{s}{k}.jpg", when, "Body A", "111")
            save(base.rotate(-k * 0.3), folder / "B" / f"B{s}{k}.jpg", when - timedelta(minutes=7), "Body B", "222")
    save(Image.new("RGB", (1500, 1000), (255, 255, 255)), folder / "A" / "blown.jpg",
         t0 + timedelta(minutes=20), "Body A", "111")
    later = scene(9)
    for k in range(2):
        save(later.rotate(k * 0.2), folder / "A" / f"late{k}.jpg", t0 + timedelta(hours=2, seconds=k), "Body A", "111")
    (folder / "A" / "broken.jpg").write_bytes(b"not a jpeg")
    return folder


def analysed(folder: Path) -> Catalog:
    cat = Catalog(folder)
    p = run(cat, Progress(), threading.Event(), "balanced")
    assert p.stage == "done", p.message
    return cat


def test_full_pass(event: Path) -> None:
    cat = analysed(event)
    photos = cat.q("SELECT * FROM photos")
    assert len(photos) == 22  # 18 burst frames + blown + 2 late + broken
    broken = [r for r in photos if r["rel"].endswith("broken.jpg")][0]
    assert broken["error"]
    # Camera B's clock is found to be about 7 minutes behind camera A.
    cams = {r["camera"]: r for r in cat.q("SELECT * FROM cameras")}
    b = cams["Body B#222"]
    assert b["source"] == "auto" and abs(b["offset"] - 420) <= 2
    # Each scene: one burst per camera, joined into one moment across cameras.
    rows = {Path(r["rel"]).name: r for r in photos if not r["error"]}
    assert rows["A00.jpg"]["burst"] == rows["A01.jpg"]["burst"] != rows["B00.jpg"]["burst"]
    assert rows["A00.jpg"]["moment"] == rows["B00.jpg"]["moment"]
    assert rows["A00.jpg"]["moment"] != rows["A10.jpg"]["moment"]
    # The soft frame is flagged and never the keeper; the blown frame is flagged.
    assert "blurred" in json.loads(rows["A11.jpg"]["buckets"]) and rows["A11.jpg"]["ai_label"] == "reject"
    assert "exposure" in json.loads(rows["blown.jpg"]["buckets"])
    # One keeper (or review) per burst.
    for burst in {r["burst"] for r in rows.values()}:
        labels = [r["ai_label"] for r in rows.values() if r["burst"] == burst]
        assert sum(1 for x in labels if x in ("pick", "review")) == 1
    # Two chapters (the long pause), cache files written, resumable (nothing left to analyse).
    assert len(cat.q("SELECT * FROM chapters")) == 2
    assert cat.cache_path(rows["A00.jpg"]["id"], "thumb").exists()
    p2 = run(cat, Progress(), threading.Event())
    assert p2.total == 0


def test_faces_drive_buckets_and_vip(event: Path) -> None:
    cat = analysed(event)
    ids = [r["id"] for r in cat.q("SELECT id FROM photos WHERE rel LIKE 'A/A0%' ORDER BY rel")]
    # Synthetic images have no faces: insert measured faces the way the analyser would.
    pid = cat.x("INSERT INTO people(name, vip, size) VALUES('Bride', 1, 3)")
    emb = np.ones(128, np.float32).tobytes()
    for n, photo in enumerate(ids):
        blink = 0.9 if n == 0 else 0.05
        cat.x("""INSERT INTO faces(photo_id, box, size, confidence, blink, speech, smile, gaze_away, sharpness,
                 embedding, person_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
              (photo, json.dumps([10, 10, 200, 200]), 200, 0.9, blink, 0.0, 0.6, 0.1, 500 + n, emb, pid))
    counts = scoring.score(cat, "balanced")
    first = cat.q("SELECT * FROM photos WHERE id=?", (ids[0],))[0]
    assert "closed_eyes" in json.loads(first["buckets"]) and "eyes closed" in first["reason"]
    assert first["ai_label"] == "reject"
    assert "VIP" in cat.q("SELECT reason FROM photos WHERE id=?", (ids[1],))[0]["reason"]
    assert counts.get("closed_eyes", 0) >= 1


def test_decisions_undo_export_and_highlights(event: Path, tmp_path: Path) -> None:
    cat = analysed(event)
    a00 = cat.q("SELECT id FROM photos WHERE rel='A/A00.jpg'")[0]["id"]
    cat.decide([a00], label="pick", rating=4, color="green")
    cat.decide([a00], label="reject")
    cat.undo()
    assert cat.q("SELECT label FROM photos WHERE id=?", (a00,))[0]["label"] == "pick"
    original = event / "A" / "A00.jpg"
    before_export = original.read_bytes()
    with pytest.raises(ValueError, match="outside the event"):
        exporter.export(cat, dest=event)
    assert original.read_bytes() == before_export and original.exists()
    result = exporter.export(cat, files="jpeg")
    assert result["photos"] >= 1 and not result["failed"]
    out = Path(result["folder"]) / "A" / "A00.jpg"
    assert out.read_bytes() == (event / "A" / "A00.jpg").read_bytes()
    side = out.with_suffix(".xmp").read_text(encoding="utf-8")
    assert 'xmp:Rating="4"' in side and 'xmp:Label="Green"' in side
    assert (Path(result["folder"]) / "cull-report.csv").exists()
    moved = exporter.undo_last_export(cat)
    assert moved >= 2 and not out.exists()
    story.chapters(cat)
    ids = story.highlights(cat, 4)
    assert 1 <= len(ids) <= 4
    moments = [cat.q("SELECT moment FROM photos WHERE id=?", (i,))[0]["moment"] for i in ids]
    assert len(moments) == len(set(moments))  # never two from the same moment
    times = timeline.corrected_times(cat)
    assert [times[i] for i in ids] == sorted(times[i] for i in ids)


def test_manual_anchor_and_profiles(event: Path) -> None:
    cat = analysed(event)
    a = cat.q("SELECT id FROM photos WHERE rel='A/A20.jpg'")[0]["id"]
    b = cat.q("SELECT id FROM photos WHERE rel='B/B20.jpg'")[0]["id"]
    offset = timeline.anchor(cat, a, b)
    assert abs(offset - 420) < 1
    assert cat.q("SELECT source FROM cameras WHERE camera='Body B#222'")[0]["source"] == "manual"
    finish(cat, Progress(), "conservative")
    finish(cat, Progress(), "aggressive")
    assert cat.get("profile") == "aggressive"


def test_ingest_verifies_and_resumes(tmp_path: Path) -> None:
    card = tmp_path / "card" / "DCIM"
    for i in range(3):
        save(scene(i, (300, 200)), card / f"IMG_{i}.jpg", datetime(2026, 1, 1), "C", "1")
    (card / "clip.mp4").write_bytes(b"\x00" * 1000)
    (card / "notes.txt").write_text("not a photo")
    before = {p: p.read_bytes() for p in card.rglob("*") if p.is_file()}
    rep = ingest.ingest(card.parent, tmp_path / "event", tmp_path / "backup", subfolder="Day 1")
    assert rep.copied == 4 and not rep.failed
    assert (tmp_path / "backup" / "Day 1" / "DCIM" / "IMG_0.jpg").read_bytes() == before[card / "IMG_0.jpg"]
    assert not (tmp_path / "event" / "Day 1" / "DCIM" / "notes.txt").exists()
    assert {p: p.read_bytes() for p in card.rglob("*") if p.is_file()} == before  # card untouched
    again = ingest.ingest(card.parent, tmp_path / "event", tmp_path / "backup", subfolder="Day 1")
    assert again.copied == 0 and again.skipped == 4
    (card / "IMG_0.jpg").write_bytes(b"different source")
    collision = ingest.ingest(card.parent, tmp_path / "event", tmp_path / "backup", subfolder="Day 1")
    assert collision.copied == 0 and collision.skipped == 3 and len(collision.failed) == 1
    assert (tmp_path / "event" / "Day 1" / "DCIM" / "IMG_0.jpg").read_bytes() == before[card / "IMG_0.jpg"]
    with pytest.raises(ValueError):
        ingest.ingest(card.parent, tmp_path / "event", subfolder="../escape")
    with pytest.raises(ValueError):
        ingest.ingest(card.parent, card.parent, subfolder="More")



def test_scene_labels_plumbing(event: Path, tmp_path: Path, monkeypatch) -> None:
    """A tiny stand-in ONNX model checks the chapter-naming path end to end (the real CLIP model
    is made by tools/export_scene_model.py and isn't bundled)."""
    import onnx
    from onnx import TensorProto, helper, numpy_helper

    from cull import scenes

    weights = numpy_helper.from_array(np.eye(3, 4, dtype=np.float32), "w")
    axes = numpy_helper.from_array(np.array([2, 3], dtype=np.int64), "axes")
    graph = helper.make_graph(
        [helper.make_node("ReduceMean", ["image", "axes"], ["pooled"], keepdims=0),
         helper.make_node("MatMul", ["pooled", "w"], ["embedding"])],
        "stub", [helper.make_tensor_value_info("image", TensorProto.FLOAT, ["n", 3, 224, 224])],
        [helper.make_tensor_value_info("embedding", TensorProto.FLOAT, ["n", 4])], [weights, axes])
    model_path = tmp_path / "scene.onnx"
    onnx.save(helper.make_model(graph, opset_imports=[helper.make_opsetid("", 18)]), model_path)
    labels = tmp_path / "labels.npz"
    np.savez(labels, names=np.array(["Haldi", "other", "Reception", "Mehendi"]),
             embeddings=np.eye(4, dtype=np.float32))
    monkeypatch.setattr(scenes, "VISUAL", model_path)
    monkeypatch.setattr(scenes, "LABELS", labels)
    cat = analysed(event)
    named = scenes.label_chapters(cat)
    chapters = {r["id"]: dict(r) for r in cat.q("SELECT * FROM chapters")}
    for cid, label in named.items():
        assert chapters[cid]["label"] == label and chapters[cid]["name"] == label
    # A chapter the photographer named keeps its name.
    first = min(chapters)
    cat.x("UPDATE chapters SET name='Our Haldi', user_named=1 WHERE id=?", (first,))
    scenes.label_chapters(cat)
    assert cat.q("SELECT name FROM chapters WHERE id=?", (first,))[0]["name"] == "Our Haldi"
