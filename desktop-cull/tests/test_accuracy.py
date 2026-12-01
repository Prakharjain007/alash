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
