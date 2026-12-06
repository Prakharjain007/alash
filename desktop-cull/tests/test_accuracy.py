from cull.scoring import _ranks
from evaluate_accuracy import evaluate


def test_equal_measurements_get_equal_rank():
    assert _ranks([7]) == [0.5]
    assert _ranks([3, 1, 3, 4, 3]) == [0.5, 0.0, 0.5, 1.0, 0.5]


def test_evaluation_counts_missing_essential_files_and_ambiguous_ties():
    labels = [
        {"path": "a.jpg", "group": "1", "preferred": "1", "essential": "1"},
        {"path": "b.jpg", "group": "1", "preferred": "0", "essential": "0"},
        {"path": "c.jpg", "group": "2", "preferred": "1", "essential": "1"},
    ]
    predictions = {
        "a.jpg": {"score": 0.6, "ai_label": "pick"},
        "b.jpg": {"score": 0.6, "ai_label": "review"},
    }
    assert evaluate(labels, predictions) == {
        "scored": 2, "labelled": 3, "preferred_groups": 2, "top_rank_correct_groups": 0,
        "essential": 2, "essential_auto_suggested": 1,
    }


def test_extended_evaluation_distinguishes_matched_and_false_duplicate_pairs():
    labels = [
        {"path": name, "group": "scene", "duplicate_group": group, "preferred": "1", "essential": essential}
        for name, group, essential in [("a", "first", "1"), ("b", "first", "0"), ("c", "other", "0"), ("d", "other", "0")]
    ]
    predictions = {
        name: {"id": pid, "duplicate_of": ref, "score": 1 / pid, "ai_label": "review"}
        for name, pid, ref in [("a", 1, None), ("b", 2, 1), ("c", 3, 1)]
    }
    report = evaluate(labels, predictions)
    assert report["duplicate_pairs_detected"] == 1
    assert report["duplicate_false_pairs"] == 2
    assert report["duplicate_missed_pairs"] == 1
    assert report["essential_in_final_or_review"] == 1

def test_opt_in_learns_comparisons_without_turning_alternatives_into_rejects(tmp_path, monkeypatch):
    import numpy as np
    from cull import scoring
    from cull.catalog import Catalog

    review = Catalog(tmp_path)
    vectors = {i: np.zeros(len(scoring.FEATURES), dtype=np.float32) for i in range(1, 5)}
    vectors[1][0] = 1
    monkeypatch.setattr(scoring, "TASTE_FILE", tmp_path / "taste.json")
    monkeypatch.setattr(scoring, "_vectors", lambda _: ({i: {"label": None} for i in vectors}, vectors))
    for _ in range(12):
        review.record("decide", {"preferred": [1], "alternatives": [2, 3, 4]})
    result = scoring.learn(review)
    assert result["samples"] == 0 and result["pairwise_trained"]
    preferences = scoring._battle_preference(vectors)
    assert preferences[1] > preferences[2]


def test_scenarios_separate_missed_from_unscored_and_review_only():
    from evaluate_accuracy import scenario_metrics

    labels = [
        {"path": path, "group": path, "preferred": "1", "essential": "1", "scenario": scenario}
        for path, scenario in [("a", "baraat"), ("b", "baraat"), ("c", "baraat"),
                               ("d", "haldi"), ("e", "haldi")]
    ]
    predictions = {
        "a": {"score": 8, "ai_label": "review"},
        "b": {"score": 5, "ai_label": "reject", "final_selected": True},
        "c": {"score": 7, "ai_label": "pick"},
        "d": {"score": 3, "ai_label": "reject"},
    }
    result = scenario_metrics(labels, predictions)
    assert result["baraat"]["essential_disposition"] == {
        "selected": 1, "review_only": 1, "suggested_only": 1, "not_surfaced": 0, "unscored": 0,
    }
    assert result["baraat"]["preferred_group_in_final"] == 1
    assert result["baraat"]["preferred_group_ai_suggested"] == 1
    assert result["haldi"]["essential_disposition"]["not_surfaced"] == 1
    assert result["haldi"]["essential_disposition"]["unscored"] == 1
