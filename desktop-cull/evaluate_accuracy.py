"""Evaluate a pre-scored event against independent photographer annotations.

Labels CSV columns: path, group, preferred, essential. Paths are event-relative.
Use one row for every evaluated frame, including those the app failed to score.
Groups come from the annotator, never from the app under evaluation.

Without a labels CSV the report compares the app with the photographer's own picks and rejects stored in
the catalog, and describes what Final Selection covers. It prints counts and rates only, never file names.
"""
import argparse
import csv
import json
import sqlite3
import tempfile
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path


QUALITY_FLAGS = ("blurred", "closed_eyes", "mid_speech", "overexposure", "underexposure", "no_subject", "framing")


def _rate(part, whole):
    return round(part / whole, 3) if whole else None


def self_metrics(predictions):
    """Compare the app with the photographer's stored decisions and describe Final Selection coverage.

    Each prediction needs: label (pick, reject or None), ai_label, flags, final_selected, album (added
    by the automatic picks), duplicate_of, burst, chapter, shot and people (person ids). Counts only.
    Use --blind-album for how well the automatic picks find your own picks.
    """
    rows = list(predictions.values())
    picks = [r for r in rows if r.get("label") == "pick"]
    rejects = [r for r in rows if r.get("label") == "reject"]
    suggested = [r for r in rows if r.get("ai_label") == "pick"]
    suggested_decided = [r for r in suggested if r.get("label") in ("pick", "reject")]
    decided = picks + rejects
    agree = sum(r.get("ai_label") == "pick" for r in picks)
    report = {
        "photos": len(rows), "your_picks": len(picks), "your_rejects": len(rejects),
        "ai_suggested": len(suggested),
        "ai_suggestion_precision": _rate(sum(r["label"] == "pick" for r in suggested_decided), len(suggested_decided)),
        "ai_suggestion_recall": _rate(agree, len(picks)),
        "rejects_ai_suggested": sum(r.get("ai_label") == "pick" for r in rejects),
        "decided_agreement": _rate(sum((r.get("ai_label") == "pick") == (r["label"] == "pick") for r in decided),
                                   len(decided)),
    }
    report["flags"] = {
        flag: {"all": sum(flag in r.get("flags", []) for r in rows),
               "among_your_picks": sum(flag in r.get("flags", []) for r in picks),
               "among_your_rejects": sum(flag in r.get("flags", []) for r in rejects)}
        for flag in QUALITY_FLAGS
    }
    album = [r for r in rows if r.get("final_selected")]
    appearances = Counter(person for r in rows for person in set(r.get("people", ())))
    recurring = {person for person, count in appearances.items() if count >= 3}
    report["final_selection"] = {
        "size": len(album),
        "added_automatically": sum(bool(r.get("album")) for r in album),
        "with_quality_flag": sum(any(f in QUALITY_FLAGS for f in r.get("flags", [])) for r in album),
        "duplicates_included": sum(r.get("duplicate_of") is not None for r in album),
        "chapters_covered": len({r.get("chapter") for r in album if r.get("chapter") is not None}),
        "chapters_total": len({r.get("chapter") for r in rows if r.get("chapter") is not None}),
        "recurring_people_covered": len(recurring & {p for r in album for p in r.get("people", ())}),
        "recurring_people_total": len(recurring),
        "shot_types": dict(sorted(Counter(r.get("shot") or "unknown" for r in album).items())),
    }
    kept_per_burst = Counter(r.get("burst") for r in picks if r.get("burst") is not None)
    report["bursts_where_you_kept_two_or_more"] = sum(n >= 2 for n in kept_per_burst.values())
    return report


def blind_album(event: Path, db: Path, size: int) -> set[str]:
    """Build Final Selection on a temporary copy of the catalog with every pick and reject cleared and no
    learned taste, so the photographer's own decisions cannot leak into it. The event folder is untouched."""
    from cull import final_selection, scoring
    from cull.catalog import Catalog

    with tempfile.TemporaryDirectory() as store:
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as source, \
                closing(sqlite3.connect(Path(store) / "catalog.db")) as copy:
            source.backup(copy)
        cat = Catalog(event, store=Path(store))
        try:
            cat.x("UPDATE photos SET label = NULL")
            cat.x("DELETE FROM final_members")
            results = scoring.compute(cat, cat.get("profile") or "balanced", use_taste=False)
            cat.many("UPDATE photos SET score=?, ai_label=?, buckets=?, duplicate_of=?, shot=? WHERE id=?",
                     [(r["score"], r["ai_label"], json.dumps(r["buckets"]), r["duplicate_of"], r["shot"], pid)
                      for pid, r in results.items()])
            final_selection._populate(cat, size)
            return {row["rel"] for row in cat.q("SELECT rel FROM photos WHERE pick_tags IS NOT NULL")}
        finally:
            cat.db.close()


def blind_metrics(predictions, chosen: set[str]):
    picks = {path for path, row in predictions.items() if row.get("label") == "pick"}
    rejects = {path for path, row in predictions.items() if row.get("label") == "reject"}
    return {"size": len(chosen), "your_picks": len(picks), "your_picks_included": len(chosen & picks),
            "recall_of_your_picks": _rate(len(chosen & picks), len(picks)),
            "your_rejects_included": len(chosen & rejects)}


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
        quality = set(QUALITY_FLAGS)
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
    parser.add_argument("labels", type=Path, nargs="?",
                        help="Optional annotation CSV. Without it, compare with your own picks and rejects")
    parser.add_argument("--faces", type=Path, help="Optional CSV with face_id and person label columns")
    parser.add_argument("--engine", choices=("classic", "hybrid", "models"), default="classic")
    parser.add_argument("--blind-album", type=int, nargs="?", const=0, metavar="N",
                        help="Also build an automatic selection of N photos (default: as many as your picks) "
                             "without your decisions or taste, on a temporary copy, and count how many of "
                             "your picks it finds")
    args = parser.parse_args()
    labels = []
    if args.labels:
        with args.labels.open(encoding="utf-8-sig", newline="") as file:
            labels = list(csv.DictReader(file))
    seen = set()
    for row in labels:
        if (not row.get("path") or not row.get("group") or row["path"] in seen
                or any(row.get(k) not in {"0", "1"} for k in ("preferred", "essential"))):
            parser.error("Use unique event-relative paths, nonempty groups and 0 or 1 labels.")
        seen.add(row["path"])
    if args.labels and not seen:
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
        shot = "p.shot" if "shot" in columns else "NULL"
        album = "p.pick_tags IS NOT NULL" if "pick_tags" in columns else "0"
        people = defaultdict(set)
        for pid, person in connection.execute("SELECT photo_id, person_id FROM faces WHERE person_id IS NOT NULL"):
            people[pid].add(person)
        predictions = {
            key: {"id": pid, "score": score, "ai_label": label, "duplicate_of": reference,
                  "final_selected": selected, "flags": json.loads(flags or "[]"), "label": user,
                  "burst": burst, "chapter": chapter, "shot": kind, "album": bool(in_album),
                  "people": people.get(pid, set())}
            for key, pid, score, label, reference, selected, flags, user, burst, chapter, kind, in_album
            in connection.execute(
                f"SELECT rel, id, score, ai_label, {duplicate}, {final}, buckets, label, burst, chapter, "
                f"{shot}, {album} FROM photos p WHERE analysed > 0 AND error IS NULL"
            )
        }
        report = {}
        if labels:
            report = evaluate(labels, predictions) | workflow_metrics(labels, predictions)
            scenarios = scenario_metrics(labels, predictions)
            if scenarios:
                report["scenarios"] = scenarios
        report["own_decisions"] = self_metrics(predictions)
    if args.blind_album is not None:
        size = args.blind_album or report["own_decisions"]["your_picks"]
        if size <= 0:
            parser.error("--blind-album needs a size or some picks in the catalog.")
        report["blind_album"] = blind_metrics(predictions, blind_album(args.event.resolve(), db, size))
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
