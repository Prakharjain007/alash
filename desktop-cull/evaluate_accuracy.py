"""Evaluate a pre-scored event against independent photographer annotations.

Labels CSV columns: path, group, preferred, essential. Paths are event-relative.
Use one row for every evaluated frame, including those the app failed to score.
Groups come from the annotator, never from the app under evaluation.
"""
import argparse
import csv
import json
import sqlite3
from collections import defaultdict
from pathlib import Path


def evaluate(labels, predictions):
    groups = defaultdict(list)
    for row in labels:
        groups[row["group"]].append(row)
    eligible = [rows for rows in groups.values() if any(row["preferred"] == "1" for row in rows)]
    correct = 0
    for rows in eligible:
        scored = [row for row in rows if predictions.get(row["path"], {}).get("score") is not None]
        if scored:
            highest = max(float(predictions[row["path"]]["score"]) for row in scored)
            winners = [row for row in scored if float(predictions[row["path"]]["score"]) == highest]
            correct += all(row["preferred"] == "1" for row in winners)
    essential = [row for row in labels if row["essential"] == "1"]
    kept = sum(predictions.get(row["path"], {}).get("ai_label") == "pick" for row in essential)
    detected = sum(predictions.get(row["path"], {}).get("score") is not None for row in labels)
    return {
        "scored": detected,
        "labelled": len(labels),
        "preferred_groups": len(eligible),
        "top_rank_correct_groups": correct,
        "essential": len(essential),
        "essential_auto_suggested": kept,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("event", type=Path)
    parser.add_argument("labels", type=Path)
    args = parser.parse_args()
    with args.labels.open(encoding="utf-8-sig", newline="") as file:
        labels = list(csv.DictReader(file))
    seen = set()
    for row in labels:
        if (not row.get("path") or not row.get("group") or row["path"] in seen
                or any(row.get(k) not in {"0", "1"} for k in ("preferred", "essential"))):
            parser.error("Use unique event-relative paths, nonempty groups and 0 or 1 labels.")
        seen.add(row["path"])
    if not seen:
        parser.error("At least one labelled frame is required.")
    db = args.event.resolve() / ".studioslate-cull" / "catalog.db"
    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as connection:
        predictions = {
            key: {"score": score, "ai_label": label}
            for key, score, label in connection.execute(
                "SELECT rel, score, ai_label FROM photos WHERE analysed > 0 AND error IS NULL"
            )
        }
    print(json.dumps(evaluate(labels, predictions), indent=2))


if __name__ == "__main__":
    main()
