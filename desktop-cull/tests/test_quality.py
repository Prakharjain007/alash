"""Subject-aware blur, empty frames, framing and album coverage, on generated images only."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import ImageFilter

from cull import final_selection, quality, scoring
from cull.catalog import Catalog
from cull.pipeline import Progress, finish, run
from tests import fixtures_quality as fq
from tests.test_engine import save, scene


def gray(image):
    copy = image.copy()
    copy.thumbnail((1024, 1024))
    return cv2.cvtColor(np.asarray(copy.convert("RGB")), cv2.COLOR_RGB2GRAY)


def measured(image, boxes=()):
    return quality.measure(gray(image), [list(box) for box in boxes], image.size)


# --- measurements -------------------------------------------------------------------------------------


def test_tilt_is_found_only_for_a_correctable_lean():
    level, leaning, dutch = (measured(fq.horizon(angle)) for angle in (0, 5, 20))
    assert quality.tilt_problem(level) is None
    assert 4 <= abs(quality.tilt_problem(leaning)) <= 6
    assert quality.tilt_problem(dutch) is None  # a deliberate Dutch angle is left alone
    texture = np.random.default_rng(1).integers(0, 255, (341, 512), np.uint8)
    assert quality.horizon_tilt(texture) == (0.0, 0.0)  # pure texture has no horizon (and stays fast)


def test_blank_frames_have_no_subject_but_scenes_and_details_do():
    assert quality.emptiness_problem(measured(fq.blank(40)), faces=0) == "blank frame"
    assert quality.emptiness_problem(measured(fq.blank(250)), faces=0) == "blank frame"
    assert quality.emptiness_problem(measured(fq.blank(40)), faces=1) is None  # a face is a subject
    assert quality.emptiness_problem(measured(scene(5)), faces=0) is None
    assert quality.emptiness_problem(measured(fq.horizon(0)), faces=0) is None
    detail = measured(fq.shallow_depth(7))
    assert quality.emptiness_problem(detail, faces=0) is None
    assert quality.shot_type(detail, 0) == "detail"


def test_shallow_depth_of_field_keeps_a_crisp_subject():
    detail = measured(fq.shallow_depth(7))
    assert detail["frame_blur"] > 0.6  # most of the frame is soft background
    assert detail["salient_blur"] < 0.4  # but the subject itself is crisp
    soft = measured(scene(7).filter(ImageFilter.GaussianBlur(5)))
    assert soft["salient_blur"] > 0.6


def test_motion_blur_reads_as_directional():
    blocks = np.kron(np.random.default_rng(3).integers(40, 220, (25, 38)), np.ones((40, 40))).astype(np.uint8)
    from PIL import Image

    still = Image.fromarray(blocks).convert("RGB")
    moving = measured(fq.motion_blur(still, 41))
    assert moving["blur_direction"] >= scoring.DIRECTIONAL > measured(still)["blur_direction"]


def test_faces_cut_by_the_edge_and_shot_types():
    size = (1500, 1000)
    assert quality.face_edge_cut([[600, 300, 200, 240]], size) == 0
    assert quality.face_edge_cut([[-80, 300, 200, 240]], size) == pytest.approx(0.4)
    assert quality.face_edge_cut([[600, -30, 200, 240]], size) == 0  # a little forehead crop is a style
    assert quality.face_edge_cut([[600, 900, 200, 240]], size) > 0.5
    assert quality.face_edge_cut([[1450, 0, 100, 100], [600, 300, 400, 400]], size) == 0  # a small face behind
    features = {"quality_v": 1, "face_height": 0.3}
    assert quality.shot_type(features, 1) == "portrait"
    assert quality.shot_type(features | {"face_height": 0.06}, 2) == "candid"
    assert quality.shot_type(features, 4) == "group"
    assert quality.shot_type({}, 0) is None


# --- the whole pass -----------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def shoot(tmp_path_factory) -> Catalog:
    """One camera, every frame its own moment: sharp scenes, a detail with a soft background, a soft
    frame, a moving frame, a blank frame, a level and a tilted horizon."""
    folder = tmp_path_factory.mktemp("shoot")
    frames = {f"sharp{i}": scene(200 + i) for i in range(8)}
    frames |= {
        "detail": fq.shallow_depth(300),
        "soft": scene(301).filter(ImageFilter.GaussianBlur(5)),
        "moving": fq.motion_blur(scene(302)),
        "blank": fq.blank(40),
        "level": fq.horizon(0),
        "tilted": fq.horizon(5),
    }
    t0 = datetime(2026, 12, 5, 10)
    for n, (name, image) in enumerate(frames.items()):
        save(image, folder / f"{name}.jpg", t0 + timedelta(minutes=2 * n), "Body A", "1")
    cat = Catalog(folder)
    assert run(cat, Progress(), threading.Event(), "balanced").stage == "done"
    return cat


def rows(cat: Catalog) -> dict[str, dict]:
    return {Path(r["rel"]).stem: dict(r) | {"buckets": json.loads(r["buckets"])}
            for r in cat.q("SELECT * FROM photos")}


def test_pass_flags_subject_and_framing(shoot: Catalog):
    photos = rows(shoot)
    assert photos["blank"]["buckets"][0] == "no_subject" and "blank frame" in photos["blank"]["reason"]
    assert "blurred" not in photos["blank"]["buckets"]
    assert "blurred" in photos["soft"]["buckets"] and "(out of focus)" in photos["soft"]["reason"]
    assert "blurred" in photos["moving"]["buckets"] and "(motion blur)" in photos["moving"]["reason"]
    # Shallow depth of field and a plain sky are not soft photos.
    for name in ("detail", "level"):
        assert photos[name]["ai_label"] == "pick" and photos[name]["buckets"] == ["ai_pick"], name
    assert photos["detail"]["shot"] == "detail"
    assert photos["tilted"]["buckets"] == ["framing", "needs_review"] and "horizon tilted 5" in photos["tilted"]["reason"]
    assert all(photos[f"sharp{i}"]["ai_label"] == "pick" for i in range(8))


def test_criteria_switch_off_framing_and_empty_frames(shoot: Catalog):
    shoot.put("criteria", {"framing": False, "no_subject": False})
    try:
        scoring.score(shoot, "balanced")
        photos = rows(shoot)
        assert "framing" not in photos["tilted"]["buckets"] and photos["tilted"]["ai_label"] == "pick"
        assert "no_subject" not in photos["blank"]["buckets"]
    finally:
        shoot.put("criteria", {})
        scoring.score(shoot, "balanced")
    assert "framing" in rows(shoot)["tilted"]["buckets"]


def test_review_app_lists_new_categories_and_switches_criteria(shoot: Catalog, monkeypatch):
    from fastapi.testclient import TestClient

    from cull import server

    monkeypatch.setattr(server, "state", server.State())
    server.state.cat = shoot
    client = TestClient(server.app, headers={"X-Cull-Token": server.TOKEN})
    summary = client.get("/api/summary").json()
    assert summary["criteria"] == final_selection.CRITERIA
    assert summary["counts"]["no_subject"] >= 1 and summary["counts"]["framing"] == 1
    assert [Path(r["rel"]).stem for r in client.get("/api/photos", params={"bucket": "framing"}).json()] == ["tilted"]
    detail_id = rows(shoot)["detail"]["id"]
    assert client.get(f"/api/photo/{detail_id}").json()["shot"] == "detail"
    try:
        changed = client.put("/api/criteria", json={"framing": False}).json()
        assert changed["criteria"]["framing"] is False and changed["counts"].get("framing", 0) == 0
    finally:
        client.put("/api/criteria", json={"framing": True})
    assert client.get("/api/summary").json()["counts"]["framing"] == 1


def test_older_catalogs_are_measured_from_previews(shoot: Catalog):
    blank = rows(shoot)["blank"]
    features = json.loads(blank["features"])
    old = {key: value for key, value in features.items() if key in ("sharpness", "sharpness_global", "brightness",
                                                                     "motion", "contrast", "noise", "highlights",
                                                                     "shadows", "luminance_median")}
    shoot.x("UPDATE photos SET features=? WHERE id=?", (json.dumps(old), blank["id"]))
    faces_before = shoot.q("SELECT COUNT(*) AS n FROM faces")[0]["n"]
    finish(shoot, Progress(), "balanced")
    restored = json.loads(rows(shoot)["blank"]["features"])
    assert restored["quality_v"] == quality.QUALITY_VERSION and "no_subject" in rows(shoot)["blank"]["buckets"]
    assert shoot.q("SELECT COUNT(*) AS n FROM faces")[0]["n"] == faces_before


def test_final_selection_leaves_out_empty_frames(shoot: Catalog):
    final_selection.configure(shoot, 50, True)
    chosen = {Path(row["rel"]).stem for row in final_selection.selected_rows(shoot)}
    assert "blank" not in chosen and "soft" not in chosen and "detail" in chosen and "tilted" in chosen


def test_accuracy_report_without_labels_uses_own_decisions(shoot: Catalog, monkeypatch, capsys):
    import evaluate_accuracy

    ids = {stem: row["id"] for stem, row in rows(shoot).items()}
    shoot.x("UPDATE photos SET label='pick' WHERE id IN (?, ?)", (ids["sharp0"], ids["detail"]))
    shoot.x("UPDATE photos SET label='reject' WHERE id = ?", (ids["blank"],))
    final_selection.configure(shoot, 50, True)
    try:
        monkeypatch.setattr("sys.argv", ["evaluate_accuracy.py", str(shoot.folder), "--engine", shoot.engine.name,
                                         "--blind-album", "6"])
        evaluate_accuracy.main()
    finally:
        shoot.x("UPDATE photos SET label=NULL")
    output = json.loads(capsys.readouterr().out)
    report = output["own_decisions"]
    assert report["your_picks"] == 2 and report["your_rejects"] == 1
    assert report["flags"]["no_subject"]["among_your_rejects"] == 1
    assert report["final_selection"]["shot_types"].get("detail", 0) >= 1
    assert output["blind_album"]["size"] == 6 and output["blind_album"]["your_rejects_included"] == 0
    assert output["blind_album"]["your_picks_included"] >= 1
    assert "sharp0" not in json.dumps(output)
    assert shoot.q("SELECT COUNT(*) AS n FROM photos WHERE label = 'pick'")[0]["n"] == 0  # untouched by the copy


# --- album coverage -----------------------------------------------------------------------------------


def album_catalog(tmp_path: Path) -> tuple[Catalog, dict[str, int]]:
    """Two chapters. Chapter 1 has many strong near-identical portraits of the couple; the guests,
    a group, a detail and a later moment score lower."""
    cat = Catalog(tmp_path)
    cat.x("INSERT INTO chapters(id, name, start, end) VALUES(1, 'Haldi', 0, 4000), (2, 'Sangeet', 9000, 12000)")
    couple = [cat.x("INSERT INTO people(name, vip) VALUES(NULL, 0)") for _ in range(2)]
    aunt = cat.x("INSERT INTO people(name, vip) VALUES('Aunt', 0)")
    once = cat.x("INSERT INTO people(name, vip) VALUES(NULL, 0)")
    same = np.array([1, 0, 0, 0], np.float16).tobytes()
    ids = {}

    def add(name, chapter, captured, score, shot, people=(), descriptor=same):
        pid = cat.x("""INSERT INTO photos(rel, chapter, captured, score, analysed, ai_label, shot, descriptor, camera)
                       VALUES(?, ?, ?, ?, 5, 'pick', ?, ?, 'A')""",
                    (f"{name}.jpg", chapter, captured, score, shot, descriptor))
        for person in people:
            cat.x("INSERT INTO faces(photo_id, person_id, size) VALUES(?, ?, 200)", (pid, person))
        ids[name] = pid

    for n in range(8):  # the couple, a strong run of nearly the same portrait
        add(f"couple{n}", 1, 100 + n * 30, 2.0 - n * 0.01, "portrait", couple)
    for n in range(3):
        add(f"aunt{n}", 1, 400 + n * 40, 1.0 - n * 0.01, "candid", [aunt], np.array([0, 1, 0, 0], np.float16).tobytes())
    add("group", 1, 1500, 0.8, "group", [aunt, *couple], np.array([0, 0, 1, 0], np.float16).tobytes())
    add("rings", 1, 1600, 0.7, "detail", (), np.array([0, 0, 0, 1], np.float16).tobytes())
    add("late", 1, 3500, 0.75, "portrait", couple, np.array([.7, .7, 0, 0], np.float16).tobytes())
    add("stranger", 1, 3600, 0.1, "candid", [once], np.array([0, .7, .7, 0], np.float16).tobytes())
    add("sangeet", 2, 9500, 0.3, "wide", ())
    return cat, ids


def test_album_covers_chapters_people_shot_types_and_time(tmp_path: Path):
    cat, ids = album_catalog(tmp_path)
    final_selection.configure(cat, 6, True)
    chosen = {Path(row["rel"]).stem: json.loads(row["pick_tags"]) for row in final_selection.selected_rows(cat)}
    assert len(chosen) == 6
    assert "sangeet" in chosen and "first from Sangeet" in chosen["sangeet"]  # every chapter
    assert "group" in chosen and "group shot" in chosen["group"]
    assert any(name.startswith("aunt") for name in chosen) or "group" in chosen  # every recurring person
    assert "rings" in chosen and "adds a detail shot" in chosen["rings"]  # shot mix
    assert "late" in chosen and "covers a new part of the day" in chosen["late"]  # time segments
    assert sum(name.startswith("couple") for name in chosen) == 1  # no run of near-repeats
    assert "stranger" not in chosen  # a one-off face is not a coverage goal
    assert all(tags for tags in chosen.values())


def test_album_without_people_and_shot_mix_follows_quality(tmp_path: Path):
    cat, ids = album_catalog(tmp_path)
    cat.put("criteria", {"cover_people": False, "shot_mix": False})
    final_selection.configure(cat, 3, True)
    chosen = {Path(row["rel"]).stem for row in final_selection.selected_rows(cat)}
    assert "sangeet" in chosen  # chapters are always covered
    assert "rings" not in chosen


def test_album_people_coverage_names_the_couple(tmp_path: Path):
    cat, ids = album_catalog(tmp_path)
    final_selection.configure(cat, 3, True)
    tags = [tag for row in final_selection.selected_rows(cat) for tag in json.loads(row["pick_tags"])]
    assert "first photo of a main person" in tags
