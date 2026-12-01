"""Measure culling accuracy on past events and train the studio's taste head.

Two modes. Both print numbers only: events are shown as E1, E2... and no file names or images are
ever printed or copied. Catalogs and caches go to a work folder (default
~/.studioslate-cull/training), so the event folders are never written to.

  keepers  Folders that hold only photos the studio kept (no rejects). Measures how often the AI
           would wrongly flag or reject a photo the photographer chose, and suggests safer
           closed-eyes and mid-speech thresholds. It can't train taste: that needs the rejects too.

           python tools/train_taste.py keepers "D:/training data"

  paired   Full shoots plus what was delivered from each. Measures keeper recall and precision,
           wrongly rejected keepers, and best-frame-of-burst agreement, then trains the taste head
           (cross-checked event by event) and installs it only if it beats the built-in scoring.

           python tools/train_taste.py paired --event "D:/W01/all" "D:/W01/delivered" --event ...
           python tools/train_taste.py paired --pairs pairs.csv      (columns: originals,delivered)

Delivered photos are matched to originals by file name, then by capture time and camera, then by
a picture fingerprint (for renamed or edited exports).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import threading
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cull import scoring  # noqa: E402
from cull.catalog import Catalog  # noqa: E402
from cull.media import RASTER, Source, discover, load  # noqa: E402
from cull.pipeline import Progress, run  # noqa: E402

WORK = Path.home() / ".studioslate-cull" / "training"
ENGINE = __import__("cull.engines", fromlist=["current"]).current().name  # set CULL_ENGINE to choose
FLAGS = ["blurred", "closed_eyes", "mid_speech", "exposure"]
LAMBDAS = [0.003, 0.03, 0.3]
BLENDS = [0.25, 0.5, 0.75, 1.0]
MIN_DELIVERED = 30


# --- shared ------------------------------------------------------------------------------------


def codes(work: Path, folders: list[Path]) -> dict[Path, str]:
    """Neutral event codes, kept stable across runs (the map stays in the work folder)."""
    path = work / "events.json"
    known = json.loads(path.read_text()) if path.exists() else {}
    for f in folders:
        known.setdefault(str(f.resolve()), f"E{len(known) + 1}")
    work.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(known, indent=1))
    return {f: known[str(f.resolve())] for f in folders}


def analyse(folder: Path, code: str, work: Path, profile: str = "balanced") -> Catalog:
    cat = Catalog(folder, store=work / ENGINE / code)
    t0 = time.time()
    p = run(cat, Progress(), threading.Event(), profile)
    if p.stage != "done":
        raise SystemExit(f"{code}: analysis stopped ({p.message})")
    if p.total:
        print(f"  {code}: analysed {p.total} photos in {time.time() - t0:.0f} s "
              f"({p.per_second:.1f}/s, {p.workers} workers, {p.errors} unreadable)", flush=True)
    return cat


def pct(a: float, b: float) -> float | None:
    return round(100 * a / b, 1) if b else None


# --- matching delivered photos to originals ----------------------------------------------------


def _fingerprint(path: Path) -> tuple[str | None, float | None, str]:
    from cull.analysis import dhash

    import cv2

    image, meta = load(Source(path), 256)
    gray = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2GRAY)
    return dhash(gray), meta.captured if meta.extra.get("time_source") != "file" else None, meta.camera_model


def _hamming(a: str, b: str) -> int:
    return int(np.unpackbits(np.frombuffer(bytes.fromhex(a), np.uint8) ^ np.frombuffer(bytes.fromhex(b), np.uint8)).sum())


def match_delivered(cat: Catalog, delivered: Path) -> tuple[set[int], dict[str, int]]:
    rows = [dict(r) for r in cat.q("SELECT id, rel, raw_rel, captured, camera_model, dhash FROM photos "
                                   "WHERE error IS NULL AND analysed > 0")]
    by_stem: dict[str, list[int]] = defaultdict(list)
    for r in rows:
        for rel in (r["rel"], r["raw_rel"]):
            if rel:
                by_stem[Path(rel).stem.casefold()].append(r["id"])
    by_time: dict[tuple[int, str], list[int]] = defaultdict(list)
    for r in rows:
        if r["captured"]:
            by_time[(round(r["captured"]), r["camera_model"] or "")].append(r["id"])
    found: set[int] = set()
    stats = {"delivered_files": 0, "by_name": 0, "by_time": 0, "by_picture": 0, "unmatched": 0}
    files = [p for p in delivered.rglob("*") if p.is_file() and p.suffix.lower() in RASTER]
    for path in files:
        stats["delivered_files"] += 1
        ids = by_stem.get(path.stem.casefold(), [])
        if len(ids) == 1:
            found.add(ids[0])
            stats["by_name"] += 1
            continue
        try:
            fp, captured, model = _fingerprint(path)
        except Exception:
            stats["unmatched"] += 1
            continue
        pool = ids or rows and [r["id"] for r in rows]
        same_time = by_time.get((round(captured), model), []) if captured else []
        if len(same_time) == 1:
            found.add(same_time[0])
            stats["by_time"] += 1
            continue
        candidates = [r for r in rows if r["id"] in set(same_time or pool) and r["dhash"]]
        best = min(candidates, key=lambda r: _hamming(fp, r["dhash"]), default=None) if fp else None
        if best is not None and _hamming(fp, best["dhash"]) <= 10:
            found.add(best["id"])
            stats["by_picture"] += 1
        else:
            stats["unmatched"] += 1
    return found, stats


# --- metrics -------------------------------------------------------------------------------------


def evaluate(results: dict[int, dict], delivered: set[int], only: set[int] | None = None) -> dict:
    ids = [p for p in results if only is None or p in only]
    good = [p for p in ids if p in delivered]
    kept = [p for p in ids if results[p]["ai_label"] in ("pick", "review")]
    bursts: dict[int, list[int]] = defaultdict(list)
    for p in ids:
        bursts[results[p]["burst"]].append(p)
    top1 = top2 = contested = pairs = ordered = 0
    for members in bursts.values():
        yes = [p for p in members if p in delivered]
        no = [p for p in members if p not in delivered]
        if not yes or not no:
            continue
        contested += 1
        ranked = sorted(members, key=lambda p: results[p]["rank"])
        top1 += ranked[0] in delivered
        top2 += any(p in delivered for p in ranked[:2])
        for a in yes:
            for b in no:
                pairs += 1
                ordered += results[a]["score"] > results[b]["score"]
    return {
        "photos": len(ids), "delivered": len(good), "ai_kept": len(kept),
        "keeper_recall_pct": pct(sum(p in delivered for p in kept), len(good)),
        "keeper_precision_pct": pct(sum(p in delivered for p in kept), len(kept)),
        "wrongly_rejected_pct": pct(sum(results[p]["ai_label"] == "reject" for p in good), len(good)),
        "contested_bursts": contested,
        "best_frame_top1_pct": pct(top1, contested), "best_frame_top2_pct": pct(top2, contested),
        "pair_order_pct": pct(ordered, pairs),
        "flagged_delivered_pct": {f: pct(sum(f in results[p]["buckets"] for p in good), len(good)) for f in FLAGS},
        "flagged_not_delivered_pct": {f: pct(sum(f in results[p]["buckets"] for p in ids if p not in delivered),
                                             len(ids) - len(good)) for f in FLAGS},
    }


# --- training ------------------------------------------------------------------------------------


def fit(x: np.ndarray, y: np.ndarray, lam: float) -> dict:
    """Class-balanced logistic regression with L2, plain gradient descent (small data, numpy only)."""
    mu, sd = x.mean(0), x.std(0) + 1e-3
    z = (x - mu) / sd
    weight = np.where(y == 1, 0.5 / max(y.mean(), 1e-6), 0.5 / max(1 - y.mean(), 1e-6))
    w, b = np.zeros(z.shape[1]), 0.0
    for _ in range(800):
        p = 1 / (1 + np.exp(-np.clip(z @ w + b, -30, 30)))
        g = weight * (p - y)
        w -= 0.2 * (z.T @ g / len(y) + lam * w)
        b -= 0.2 * float(g.mean())
    return {"features": scoring.FEATURES, "w": w.tolist(), "b": b, "mu": mu.tolist(), "sd": sd.tolist()}


def dataset(cat: Catalog, delivered: set[int]) -> tuple[dict[int, np.ndarray], dict[int, int]]:
    photos, vectors = scoring._vectors(cat)
    inputs = scoring.head_inputs(photos, vectors)
    return inputs, {p: int(p in delivered) for p in inputs}


def folds(events: list[dict]) -> list[tuple[list[tuple[int, int]], dict[int, set[int]]]]:
    """Leave one event out; with a single event, four folds of whole bursts."""
    if len(events) > 1:
        return [([(i, p) for i, e in enumerate(events) if i != k for p in e["inputs"]],
                 {k: set(events[k]["inputs"])}) for k in range(len(events))]
    e = events[0]
    burst = {p: r["burst"] for p, r in e["base"].items()}
    out = []
    for k in range(4):
        test = {p for p in e["inputs"] if hash(burst.get(p, p)) % 4 == k}
        out.append(([(0, p) for p in e["inputs"] if p not in test], {0: test}))
    return out


def summarise(rows: list[dict]) -> dict:
    keys = ["keeper_recall_pct", "keeper_precision_pct", "wrongly_rejected_pct", "best_frame_top1_pct",
            "best_frame_top2_pct", "pair_order_pct"]
    return {k: round(float(np.mean([r[k] for r in rows if r[k] is not None])), 1)
            if any(r[k] is not None for r in rows) else None for k in keys}


def cmd_paired(pairs: list[tuple[Path, Path]], work: Path, install: bool) -> dict:
    for orig, done in pairs:
        if done.resolve().is_relative_to(orig.resolve()):
            raise SystemExit("Keep each delivered folder outside its originals folder, or it is analysed as originals.")
    names = codes(work, [o for o, _ in pairs])
    events = []
    print("Analysing events (resumes where it stopped)...", flush=True)
    for orig, done in pairs:
        code = names[orig]
        cat = analyse(orig, code, work)
        delivered, stats = match_delivered(cat, done)
        print(f"  {code}: {stats['delivered_files']} delivered, matched {len(delivered)} "
              f"(name {stats['by_name']}, time {stats['by_time']}, picture {stats['by_picture']}, "
              f"unmatched {stats['unmatched']})", flush=True)
        inputs, labels = dataset(cat, delivered)
        base = scoring.compute(cat, "balanced", head=None, use_taste=False)
        events.append({"code": code, "cat": cat, "delivered": delivered, "inputs": inputs, "labels": labels,
                       "base": base, "match": stats})
    report: dict = {"mode": "paired", "events": {}, "baseline": {}, "profiles": {}}
    for e in events:
        report["events"][e["code"]] = {"match": e["match"], "baseline": evaluate(e["base"], e["delivered"])}
    for prof in scoring.PROFILES:
        report["profiles"][prof] = summarise([evaluate(scoring.compute(e["cat"], prof, head=None, use_taste=False),
                                                       e["delivered"]) for e in events])
    report["baseline"] = report["profiles"]["balanced"]
    positives = sum(sum(e["labels"].values()) for e in events)
    if positives < MIN_DELIVERED or positives == sum(len(e["labels"]) for e in events):
        report["head"] = {"installed": False, "why": f"need at least {MIN_DELIVERED} delivered and some not-delivered photos"}
        return report
    print("Cross-checking the taste head...", flush=True)
    trials = {}
    splits = folds(events)
    for lam in LAMBDAS:
        heads = []
        for train, _ in splits:
            x = np.stack([events[i]["inputs"][p] for i, p in train])
            y = np.array([events[i]["labels"][p] for i, p in train], float)
            heads.append(fit(x, y, lam))
        for blend in BLENDS:
            rows = []
            for head, (_, test) in zip(heads, splits):
                for i, only in test.items():
                    res = scoring.compute(events[i]["cat"], "balanced", head={**head, "blend": blend}, use_taste=False)
                    rows.append(evaluate(res, events[i]["delivered"], only))
            trials[(lam, blend)] = summarise(rows)
    base_rows = [evaluate(events[i]["base"], events[i]["delivered"], only) for _, t in splits for i, only in t.items()]
    base = summarise(base_rows)

    def key(s: dict) -> tuple:
        return (s["best_frame_top1_pct"] or 0, s["pair_order_pct"] or 0, -(s["wrongly_rejected_pct"] or 0))

    (lam, blend), best = max(trials.items(), key=lambda kv: key(kv[1]))
    better = key(best) > key(base) and (best["wrongly_rejected_pct"] or 0) <= (base["wrongly_rejected_pct"] or 0) + 1
    report["head"] = {"cross_checked_baseline": base, "cross_checked_with_head": best, "lambda": lam, "blend": blend,
                      "beats_baseline": better, "installed": False}
    if better and install:
        x = np.stack([e["inputs"][p] for e in events for p in e["inputs"]])
        y = np.array([e["labels"][p] for e in events for p in e["inputs"]], float)
        head = {**fit(x, y, lam), "blend": blend, "version": 1, "trained": time.strftime("%Y-%m-%d"),
                "events": len(events), "photos": int(len(y)), "delivered": int(y.sum())}
        if scoring.HEAD_FILE.exists():
            scoring.HEAD_FILE.replace(scoring.HEAD_FILE.with_suffix(".bak.json"))
        scoring.HEAD_FILE.parent.mkdir(parents=True, exist_ok=True)
        scoring.HEAD_FILE.write_text(json.dumps(head))
        report["head"]["installed"] = True
        report["head"]["file"] = str(scoring.HEAD_FILE)
    return report


# --- keepers only --------------------------------------------------------------------------------


def cmd_keepers(root: Path, work: Path) -> dict:
    folders = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
    names = codes(work, folders)
    report: dict = {"mode": "keepers", "events": {}, "note": (
        "Every photo here was kept by the photographer, so any flag is probably a false alarm. "
        "'blurred' is a within-camera rank and always flags the softest share, so it isn't meaningful on "
        "keepers-only folders. Duplicates are frames of one burst that the photographer kept several of.")}
    blink, speech = [], []
    totals: dict[str, float] = defaultdict(float)
    print("Analysing events (resumes where it stopped)...", flush=True)
    for folder in folders:
        code = names[folder]
        cat = analyse(folder, code, work)
        res = scoring.compute(cat, "balanced", head=None, use_taste=False)
        n = len(res)
        errors = cat.q("SELECT COUNT(*) c FROM photos WHERE error IS NOT NULL")[0]["c"]
        faces = cat.q("SELECT COUNT(DISTINCT photo_id) c FROM faces")[0]["c"]
        expr = cat.q("SELECT COUNT(DISTINCT photo_id) c FROM faces WHERE blink IS NOT NULL")[0]["c"]
        bursts: dict[int, int] = defaultdict(int)
        for r in res.values():
            bursts[r["burst"]] += 1
        flagged_reject = sum(r["ai_label"] == "reject" and any(f in r["buckets"] for f in FLAGS[1:]) for r in res.values())
        dup_reject = sum(r["ai_label"] == "reject" and "duplicate" in r["buckets"] for r in res.values())
        ev = {
            "photos": n, "unreadable": errors, "with_faces_pct": pct(faces, n), "expressions_measured_pct": pct(expr, n),
            "multi_frame_bursts": sum(1 for c in bursts.values() if c > 1),
            "photos_in_multi_frame_bursts_pct": pct(sum(c for c in bursts.values() if c > 1), n),
            "flagged_pct": {f: pct(sum(f in r["buckets"] for r in res.values()), n) for f in FLAGS[1:]},
            "rejected_for_a_flaw_pct": pct(flagged_reject, n), "rejected_as_duplicate_pct": pct(dup_reject, n),
            "ai_pick_or_review_pct": pct(sum(r["ai_label"] != "reject" for r in res.values()), n),
        }
        report["events"][code] = ev
        for k in ("photos", "unreadable"):
            totals[k] += ev[k]
        totals["flaw"] += flagged_reject
        totals["dup"] += dup_reject
        for f in FLAGS[1:]:
            totals[f] += sum(f in r["buckets"] for r in res.values())
        for r in res.values():
            if r["vec"]["faces"] > 0 and r["vec"]["blink"] > 0:
                blink.append(r["vec"]["blink"])
                speech.append(r["vec"]["speech"])
    n = totals["photos"]
    report["total"] = {"photos": int(n), "unreadable": int(totals["unreadable"]),
                       "flagged_pct": {f: pct(totals[f], n) for f in FLAGS[1:]},
                       "rejected_for_a_flaw_pct": pct(totals["flaw"], n),
                       "rejected_as_duplicate_pct": pct(totals["dup"], n)}
    if len(blink) >= 50:
        report["suggested_thresholds"] = {
            "why": "values that would flag at most 2% / 5% of the photographer's kept photos with faces",
            "closed_eyes_2pct": round(float(np.quantile(blink, 0.98)), 3),
            "closed_eyes_5pct": round(float(np.quantile(blink, 0.95)), 3),
            "mid_speech_2pct": round(float(np.quantile(speech, 0.98)), 3),
            "mid_speech_5pct": round(float(np.quantile(speech, 0.95)), 3),
            "current_balanced": {"closed_eyes": scoring.PROFILES["balanced"].blink,
                                 "mid_speech": scoring.PROFILES["balanced"].speech},
        }
    return report


def compare(work: Path) -> None:
    """Prints the key numbers of every engine's latest reports next to each other."""
    rows = {
        "keepers": [("photos", lambda r: r["total"]["photos"]),
                    ("closed eyes flagged %", lambda r: r["total"]["flagged_pct"]["closed_eyes"]),
                    ("mid-speech flagged %", lambda r: r["total"]["flagged_pct"]["mid_speech"]),
                    ("exposure flagged %", lambda r: r["total"]["flagged_pct"]["exposure"]),
                    ("rejected for a flaw %", lambda r: r["total"]["rejected_for_a_flaw_pct"]),
                    ("rejected as duplicate %", lambda r: r["total"]["rejected_as_duplicate_pct"]),
                    ("seconds per photo", lambda r: r.get("seconds_per_photo"))],
        "paired": [(k.replace("_pct", " %").replace("_", " "), (lambda k: lambda r: r["baseline"][k])(k))
                   for k in ("keeper_recall_pct", "keeper_precision_pct", "wrongly_rejected_pct",
                             "best_frame_top1_pct", "best_frame_top2_pct", "pair_order_pct")]
                  + [("seconds per photo", lambda r: r.get("seconds_per_photo"))],
    }
    for mode, metrics in rows.items():
        reports = {e: json.loads((work / f"report-{mode}-{e}.json").read_text())
                   for e in ("classic", "models", "hybrid") if (work / f"report-{mode}-{e}.json").exists()}
        if not reports:
            continue
        print()
        print(f"{mode}: " + " | ".join(reports))
        print(f"{'':28}" + "".join(f"{e:>12}" for e in reports))
        for label, get in metrics:
            vals = []
            for r in reports.values():
                try:
                    v = get(r)
                except (KeyError, TypeError):
                    v = None
                vals.append("-" if v is None else f"{v:>.2f}" if isinstance(v, float) else str(v))
            print(f"{label:28}" + "".join(f"{v:>12}" for v in vals))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", type=Path, default=WORK, help="where catalogs and caches go")
    sub = ap.add_subparsers(dest="mode", required=True)
    sub.add_parser("compare", help="side-by-side table of the reports from each engine")
    k = sub.add_parser("keepers")
    k.add_argument("root", type=Path, help="folder with one sub-folder per event")
    p = sub.add_parser("paired")
    p.add_argument("--event", nargs=2, action="append", type=Path, metavar=("ORIGINALS", "DELIVERED"), default=[])
    p.add_argument("--pairs", type=Path, help="CSV with columns originals,delivered")
    p.add_argument("--no-install", action="store_true", help="measure only; don't install the head")
    args = ap.parse_args(argv)
    if args.mode == "compare":
        compare(args.work)
        return
    if args.mode == "keepers":
        t0 = time.time()
        report = cmd_keepers(args.root, args.work)
        report["seconds_per_photo"] = round((time.time() - t0) / max(1, report["total"]["photos"]), 3)
    else:
        pairs = [(Path(a), Path(b)) for a, b in args.event]
        if args.pairs:
            with args.pairs.open(encoding="utf-8-sig", newline="") as f:
                pairs += [(Path(r["originals"]), Path(r["delivered"])) for r in csv.DictReader(f)]
        if not pairs:
            ap.error("give --event ORIGINALS DELIVERED (repeat per event) or --pairs CSV")
        t0 = time.time()
        report = cmd_paired(pairs, args.work, not args.no_install)
        n = sum(e["baseline"]["photos"] for e in report["events"].values())
        report["seconds_per_photo"] = round((time.time() - t0) / max(1, n), 3)
    report["engine"] = ENGINE
    out = args.work / f"report-{args.mode}-{ENGINE}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))
    print(f"\nReport saved to {out}")


if __name__ == "__main__":
    main()
