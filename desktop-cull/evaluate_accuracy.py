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


def pair_metrics(expected, assignments):
    """Measure false merges and missed matches over the annotated items only."""
    def pairs(count):
        return count * (count - 1) // 2

    expected_sizes = defaultdict(int)
    groups = defaultdict(list)
    for item, label in expected.items():
        expected_sizes[label] += 1
        group = assignments.get(item)
        if group is not None:
            groups[group].append(label)
    matched = 0
    for group in groups.values():
        within = defaultdict(int)
        for label in group:
            within[label] += 1
        matched += sum(pairs(count) for count in within.values())
    predicted = sum(pairs(len(group)) for group in groups.values())
    truth = sum(pairs(count) for count in expected_sizes.values())
    return {
        "pairs": truth, "pairs_detected": matched, "false_pairs": predicted - matched,
        "missed_pairs": truth - matched, "precision": matched / predicted if predicted else None,
        "recall": matched / truth if truth else None,
    }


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
    report = {
        "scored": detected,
        "labelled": len(labels),
        "preferred_groups": len(eligible),
        "top_rank_correct_groups": correct,
        "essential": len(essential),
        "essential_auto_suggested": kept,
    }

    if any("duplicate_of" in row for row in predictions.values()):
        expected = {row["path"]: row.get("duplicate_group") or row["group"] for row in labels}
        stats = pair_metrics(expected, {path: row.get("duplicate_of") or row["id"]
                                        for path, row in predictions.items()})
        report.update({f"duplicate_{key}": value for key, value in stats.items()})
        report["essential_in_final_or_review"] = sum(
            bool(predictions.get(row["path"], {}).get("final_selected"))
            or predictions.get(row["path"], {}).get("ai_label") == "review" for row in essential
        )
    if labels and all("flags" in row for row in labels):
        expected_flags = {row["path"]: set(filter(None, (row["flags"] or "").split("|"))) for row in labels}
        quality = {"blurred", "closed_eyes", "mid_speech", "overexposure", "underexposure"}
        report["quality_flags"] = {}
        for flag in sorted(quality):
            expected = {path for path, flags in expected_flags.items() if flag in flags}
            predicted = {path for path in expected_flags if flag in predictions.get(path, {}).get("flags", [])}
            matches = len(expected & predicted)
            report["quality_flags"][flag] = {
                "labelled": len(expected), "flagged": len(predicted), "correct": matches,
                "precision": matches / len(predicted) if predicted else None,
                "recall": matches / len(expected) if expected else None,
            }
    return report



def workflow_metrics(labels, predictions):
    """Break down where must-keep frames go, independently of their raw score."""
    essential = [predictions.get(row["path"], {}) for row in labels if row["essential"] == "1"]
    counts = dict.fromkeys(("selected", "review_only", "suggested_only", "not_surfaced", "unscored"), 0)
    for row in essential:
        if row.get("final_selected"):
            counts["selected"] += 1
        elif row.get("ai_label") == "review":
            counts["review_only"] += 1
        elif row.get("ai_label") == "pick":
            counts["suggested_only"] += 1
        elif row.get("score") is None:
            counts["unscored"] += 1
        else:
            counts["not_surfaced"] += 1
    groups = defaultdict(list)
    for label in labels:
        groups[label["group"]].append(label)
    preferred_groups = [group for group in groups.values() if any(row["preferred"] == "1" for row in group)]
    return {
        "essential_disposition": counts,
        "preferred_groups": len(preferred_groups),
        "preferred_group_in_final": sum(
            any(row["preferred"] == "1" and predictions.get(row["path"], {}).get("final_selected")
                for row in group) for group in preferred_groups
        ),
        "preferred_group_ai_suggested": sum(
            any(row["preferred"] == "1" and predictions.get(row["path"], {}).get("ai_label") == "pick"
                for row in group) for group in preferred_groups
        ),
    }


def scenario_metrics(labels, predictions):
    scenarios = defaultdict(list)
    for row in labels:
        scenario = (row.get("scenario") or "").strip()
        if scenario:
            scenarios[scenario].append(row)
    return {
        name: evaluate(rows, predictions) | workflow_metrics(rows, predictions)
        for name, rows in sorted(scenarios.items())
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("event", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("--faces", type=Path, help="Optional CSV with face_id and person label columns")
    parser.add_argument("--engine", choices=("classic", "hybrid", "models"), default="classic")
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
    directory = ".studioslate-cull" if args.engine == "classic" else f".studioslate-cull-{args.engine}"
    db = args.event.resolve() / directory / "catalog.db"
    if not db.is_file():
        parser.error(f"No {args.engine} catalog at {db}")
    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(photos)")}
        duplicate = "duplicate_of" if "duplicate_of" in columns else "NULL"
        final = ("(p.label = 'pick' OR (p.label IS NULL AND EXISTS (SELECT 1 FROM final_members m "
                 "WHERE m.photo_id = p.id AND m.omitted = 0)))"
                 if connection.execute("SELECT 1 FROM sqlite_master WHERE name = 'final_members'").fetchone()
                 else "p.label = 'pick'")
        predictions = {
            key: {"id": pid, "score": score, "ai_label": label, "duplicate_of": reference,
                  "final_selected": selected, "flags": json.loads(flags or "[]")}
            for key, pid, score, label, reference, selected, flags in connection.execute(
                f"SELECT rel, id, score, ai_label, {duplicate}, {final}, buckets FROM photos p "
                "WHERE analysed > 0 AND error IS NULL"
            )
        }
        report = evaluate(labels, predictions) | workflow_metrics(labels, predictions)
        scenarios = scenario_metrics(labels, predictions)
        if scenarios:
            report["scenarios"] = scenarios
        if args.faces:
            with args.faces.open(encoding="utf-8-sig", newline="") as file:
                expected = {}
                for row in csv.DictReader(file):
                    face_id, label = row.get("face_id", ""), row.get("person", "")
                    if not face_id.isdecimal() or not label or int(face_id) in expected:
                        parser.error("Use distinct numeric face_id values and nonempty person labels.")
                    expected[int(face_id)] = label
            assigned = dict(connection.execute("SELECT id, person_id FROM faces"))
            report["people_groups"] = pair_metrics(expected, assigned)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
