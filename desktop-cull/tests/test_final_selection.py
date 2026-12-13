"""Final Selection API contracts using generated catalog entries."""

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from cull import final_selection, scoring, server
from cull.catalog import Catalog


def test_capped_final_selection_with_category_hide_and_export(tmp_path, monkeypatch):
    review = Catalog(tmp_path)
    monkeypatch.setattr(server, "state", server.State())
    server.state.cat = review
    client = TestClient(server.app)
    headers = {"X-Cull-Token": server.TOKEN}

    def get(path):
        response = client.get(path, headers=headers)
        assert response.status_code == 200, response.text
        return response.json()

    def post(path, payload):
        return client.post(path, json=payload, headers=headers)

    def entry(name, score, burst, buckets, *, analysed=5, error=None):
        (tmp_path / name).write_bytes(b"generated fixture")
        return review.x(
            """INSERT INTO photos(rel, score, burst, buckets, analysed, error, ai_label)
            VALUES(?, ?, ?, ?, ?, ?, 'pick')""", (name, score, burst, buckets, analysed, error)
        )

    ready = '["ai_pick","duplicate"]'
    high = entry("highest.jpg", 0.99, 1, ready)
    second = entry("second.jpg", 0.95, 1, ready)
    other = entry("other-burst.jpg", 0.65, 2, ready)
    pending = entry("pending.jpg", 0.99, 3, ready, analysed=0)
    broken = entry("broken.jpg", 0.99, 4, ready, error="unreadable")
    result = post("/api/final-selection", {"limit": 2, "populate": True})
    assert result.status_code == 200 and result.json()["final_count"] == 0
    initial_rows = {row["id"]: row for row in get("/api/photos?bucket=all")}
    assert initial_rows[pending]["analysed"] == 0 and initial_rows[pending]["score"] is None
    assert initial_rows[broken]["error"] == "unreadable"

    # Finish discovery where the real pipeline would set this, then fill the initial shortlist.
    review.x("UPDATE photos SET analysed=5, error='unreadable' WHERE id=?", (pending,))
    final_selection.populate(review)
    assert {row["id"] for row in get("/api/photos?bucket=final")} == {high, other}
    all_rows = get("/api/photos?bucket=all")
    assert {row["id"] for row in all_rows} == {high, second, other, pending, broken}
    assert next(row for row in all_rows if row["id"] == broken)["score"] is None

    denied = post(f"/api/final-selection/{second}", {"selected": True, "bucket": "duplicate"})
    assert denied.status_code == 409
    assert post("/api/decide", {"ids": [second], "label": "pick"}).status_code == 409
    assert post(f"/api/categories/{second}/hide", {"bucket": "all"}).status_code == 422
    assert {row["id"] for row in get("/api/photos?bucket=duplicate")} == {high, second, other}

    assert post(f"/api/final-selection/{high}", {"selected": False}).status_code == 200
    final_selection.populate(review)
    assert get("/api/summary")["final_count"] == 1
    promoted = post(f"/api/final-selection/{second}", {"selected": True, "bucket": "duplicate"})
    assert promoted.status_code == 200 and promoted.json()["final_count"] == 2
    assert promoted.json()["counts"]["duplicate"] == 2
    assert {row["id"] for row in get("/api/photos?bucket=duplicate")} == {high, other}
    assert get(f"/api/photo/{second}")["final_selected"] is True
    assert len(get("/api/photos?bucket=all")) == 5

    exported = post("/api/export", {"files": "jpeg", "use_ai": True})
    assert exported.status_code == 200 and exported.json()["photos"] == 2
    assert post("/api/undo", {}).json()["undone"] == "export"
    assert post("/api/undo", {}).json()["undone"] == "decide"
    assert get("/api/summary")["final_count"] == 1
    assert second in {row["id"] for row in get("/api/photos?bucket=duplicate")}

    # Two simultaneous confirmations cannot both consume the same slot.
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(lambda pid: post(f"/api/final-selection/{pid}", {"selected": True}).status_code,
                                 [high, second]))
    assert sorted(statuses) == [200, 409]
    assert get("/api/summary")["final_count"] == 2

    # Persisted choices and category hides survive reopening the same event.
    assert post(f"/api/categories/{other}/hide", {"bucket": "duplicate"}).status_code == 200
    server.state.cat = Catalog(tmp_path)
    assert get("/api/summary")["final_limit"] == 2
    assert len(get("/api/photos?bucket=all")) == 5
    assert other not in {row["id"] for row in get("/api/photos?bucket=duplicate")}


def test_upgrade_deduplicates_moments_and_nearby_sequences(tmp_path):
    import numpy as np

    review = Catalog(tmp_path)
    descriptor = np.array([1, 0], dtype=np.float16).tobytes()

    def add(name, burst, moment, taken, score, label=None):
        return review.x(
            """INSERT INTO photos(rel, burst, moment, captured, score, label, analysed, ai_label, dhash, descriptor)
            VALUES(?, ?, ?, ?, ?, ?, 5, 'pick', 'ff', ?)""",
            (name, burst, moment, taken, score, label, descriptor),
        )

    manual = add("manual.jpg", 1, 1, 100, .7, "pick")
    same_moment = add("same-moment.jpg", 2, 1, 101, .99)
    same_burst = add("same-burst.jpg", 1, None, 103, .98)
    split_sequence = add("split-sequence.jpg", 3, 2, 110, .96)
    different_time = add("different-time.jpg", 4, 3, 150, .94)
    omitted = add("omitted.jpg", 5, 4, 190, .92)
    review.put("final_limit", 6)
    review.db.executemany("INSERT INTO final_members VALUES(?, ?)", [
        (same_moment, 0), (same_burst, 0), (split_sequence, 0), (different_time, 0), (omitted, 1),
    ])

    final_selection.upgrade(review)
    final_selection.upgrade(review)

    assert [r["id"] for r in final_selection.selected_rows(review)] == [manual, different_time]
    assert review.q("SELECT omitted FROM final_members WHERE photo_id = ?", (omitted,))[0]["omitted"] == 1


def test_shortlist_reserves_room_for_each_chapter(tmp_path):
    review = Catalog(tmp_path)
    for name, chapter, score in [("top.jpg", 1, .99), ("second.jpg", 1, .98), ("chapter-two.jpg", 2, .92)]:
        review.x(
            "INSERT INTO photos(rel, chapter, score, analysed, ai_label) VALUES(?, ?, ?, 5, 'pick')",
            (name, chapter, score),
        )
    final_selection.configure(review, 2, True)
    assert {row["rel"] for row in final_selection.selected_rows(review)} == {"top.jpg", "chapter-two.jpg"}


def test_people_first_delays_shortlist_until_rebuild(tmp_path):
    review = Catalog(tmp_path)
    photo = review.x("INSERT INTO photos(rel, score, analysed, ai_label) VALUES('ready.jpg', 1, 5, 'pick')")
    final_selection.configure(review, 2, True, people_first=True)
    final_selection.populate(review)
    assert not final_selection.selected_rows(review)
    final_selection.configure(review, 2, True)
    assert [row["id"] for row in final_selection.selected_rows(review)] == [photo]
    review.undo()
    assert review.get("final_people_first") is True
    assert not final_selection.selected_rows(review)


def test_shortlist_keeps_group_and_important_person_coverage(tmp_path):
    review = Catalog(tmp_path)
    ids = {}
    for name, score in [("best.jpg", 1), ("other.jpg", .99), ("group.jpg", .9), ("vip.jpg", .85)]:
        ids[name] = review.x(
            "INSERT INTO photos(rel, chapter, score, analysed, ai_label) VALUES(?, 1, ?, 5, 'pick')",
            (name, score),
        )
    review.db.executemany("INSERT INTO faces(photo_id) VALUES(?)", [(ids["group.jpg"],)] * 3)
    person = review.x("INSERT INTO people(name, vip) VALUES('VIP', 1)")
    review.x("INSERT INTO faces(photo_id, person_id) VALUES(?, ?)", (ids["vip.jpg"], person))
    final_selection.configure(review, 3, True)
    assert {row["rel"] for row in final_selection.selected_rows(review)} == {"best.jpg", "group.jpg", "vip.jpg"}


def test_exposure_tabs_and_uncategorized_counts(tmp_path, monkeypatch):
    review = Catalog(tmp_path)
    monkeypatch.setattr(server, "state", server.State())
    server.state.cat = review
    client = TestClient(server.app, headers={"X-Cull-Token": server.TOKEN})
    for name, brightness, buckets in [
        ("bright.jpg", 220, '["exposure"]'), ("dark.jpg", 20, '["exposure"]'),
        ("empty.jpg", 118, "[]"), ("selected.jpg", 118, "[]"), ("review.jpg", 118, '["needs_review"]'),
    ]:
        review.x(
            "INSERT INTO photos(rel, analysed, features, buckets) VALUES(?, 5, json_object('brightness', ?), ?)",
            (name, brightness, buckets),
        )
    review.x("INSERT INTO final_members SELECT id, 0 FROM photos WHERE rel = 'selected.jpg'")
    scoring.upgrade_exposure_buckets(review)

    for bucket, name in [
        ("overexposure", "bright.jpg"), ("underexposure", "dark.jpg"), ("undecided", "empty.jpg"),
    ]:
        assert [row["rel"] for row in client.get("/api/photos", params={"bucket": bucket}).json()] == [name]
        assert client.get("/api/summary").json()["counts"][bucket] == 1
    assert len(client.get("/api/photos", params={"bucket": "exposure"}).json()) == 2

def test_battle_swaps_automatic_pick_in_one_undo(tmp_path, monkeypatch):
    review = Catalog(tmp_path)
    monkeypatch.setattr(server, "state", server.State())
    server.state.cat = review
    client = TestClient(server.app, headers={"X-Cull-Token": server.TOKEN})
    photo_ids = [review.x(
        "INSERT INTO photos(rel, score, analysed, ai_label, burst) VALUES(?, ?, 5, 'pick', ?)",
        (f"{i}.jpg", score, group),
    ) for i, (score, group) in enumerate([(0.99, 1), (0.95, 1), (0.75, 2)])]
    old, winner, outside = photo_ids
    final_selection.configure(review, 1, True)

    assert client.post(f"/api/battle/{old}", json={"ids": [outside]}).status_code == 422
    assert client.post(f"/api/battle/{old}", json={"ids": [old, winner]}).status_code == 409
    result = client.post(f"/api/battle/{old}", json={"ids": [winner]})
    assert result.status_code == 200
    assert [row["id"] for row in final_selection.selected_rows(review)] == [winner]
    review.undo()
    assert [row["id"] for row in final_selection.selected_rows(review)] == [old]


def test_wedding_function_coverage_before_weighted_fill(tmp_path, monkeypatch):
    review = Catalog(tmp_path)
    monkeypatch.setattr(server, "state", server.State())
    server.state.cat = review
    paths = {
        "Other/high-score.jpg": 1.0,
        "Baarat/entry.jpg": .80,
        "Baarat/dancing.jpg": .79,
        "Jai Mala/garlands.jpg": .78,
        "Stage/couple.jpg": .77,
        "Mehndi/hands.jpg": .45,
        "Haldi/turmeric.jpg": .43,
        "Mandir/temple.jpg": .42,
        "Alagun/ritual.jpg": .41,
    }
    for name, score in paths.items():
        review.x(
            "INSERT INTO photos(rel, chapter, score, analysed, ai_label) VALUES(?, 1, ?, 5, 'pick')",
            (name, score),
        )
    final_selection.configure(review, 8, True)
    assert {row["rel"] for row in final_selection.selected_rows(review)} == set(paths) - {"Other/high-score.jpg"}
    client = TestClient(server.app, headers={"X-Cull-Token": server.TOKEN})
    counts = {row["name"]: row["selected"] for row in client.get("/api/function-coverage").json()}
    assert counts["baraat"] == 2
    assert all(counts[name] == 1 for name in ("jaimala", "stage", "mehendi", "haldi", "mandir", "lagun"))


def test_ritual_gesture_can_share_a_burst_but_a_repeat_cannot(tmp_path):
    import numpy as np
    from PIL import Image, ImageDraw

    catalog = Catalog(tmp_path)
    frames = []
    for index, rank in enumerate((3, 2, 1)):
        frames.append(catalog.x(
            "INSERT INTO photos(rel, score, analysed, ai_label, burst, moment) VALUES (?, ?, 5, 'pick', 1, 1)",
            (f"Jaimala/{index}.jpg", rank),
        ))
    neutral = np.random.default_rng(1).integers(72, 135, (96, 128), dtype=np.uint8)
    lowered = Image.fromarray(neutral)
    raised = lowered.copy()
    ImageDraw.Draw(lowered).rectangle((34, 52, 87, 73), fill=235)
    ImageDraw.Draw(raised).rectangle((34, 22, 87, 43), fill=235)
    previously_seen = Image.fromarray(np.asarray(lowered) - 12)
    for photo, frame in zip(frames, (lowered, raised, previously_seen)):
        frame.save(catalog.cache_path(photo, "preview"))
    final_selection.configure(catalog, 3, True)
    assert {row["id"] for row in final_selection.selected_rows(catalog)} == set(frames[:2])


def test_wedding_subject_exceptions_still_require_visible_detail():
    assert not scoring._low_key_subject({"luminance_median": 4, "edge_density": 0})
    assert scoring._low_key_subject({
        "luminance_median": 4, "saliency_concentration": .7, "salient_area": .04,
        "salient_sharpness": 2000, "salient_blur": .28, "edge_density": .007,
    })
    assert not scoring._ritual_detail({"salient_sharpness": 3000, "salient_area": .12, "salient_blur": .68})
    assert scoring._ritual_detail({
        "salient_sharpness": 1800, "background_sharpness": 230,
        "salient_area": .13, "salient_blur": .51, "edge_density": .07,
    })
