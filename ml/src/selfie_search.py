"""Real selfie search on one wedding folder with several models, side by side. Prints counts only.

  python selfie_search.py --photos "D:/training data/<wedding>" --selfie me.jpg --models ours,buffalo_l,antelopev2

For every model (same code paths as compare_models.py):
  1. upload: every photo in the folder -> detect all faces -> align -> faceprint (cached per model, so a second
     selfie on the same wedding takes seconds)
  2. this wedding's own thresholds from same-photo pairs (two faces in one photo are always different people),
     the same calibration the app uses: "Your photos" (sure) and "Maybe you"
  3. selfie -> largest face -> faceprint -> best match in every photo -> the two tiers
Output (for you to open; Claude never opens it): <out>/<model>/your_photos/ and maybe/ hold hard links to the
matched photos named <rank>_<score>_<name> (no extra disk space), plus results.csv. summary.md compares the
models: counts, overlap, thresholds, speed. Folder names never appear in the console (neutral id W01).
The faceprint caches (<out>/<model>/index.npz) are biometric data: delete the folder when you are done.
"""
from __future__ import annotations

import argparse
import csv, re
import json
import os
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_models import build, log  # noqa: E402
from facepipe.config import PipeConfig  # noqa: E402
from facepipe.event_index import calibrate, group_faces  # noqa: E402
from facepipe.faces import landmark_ok  # noqa: E402
from facetrain.detect import align, imread_any  # noqa: E402

ML = Path(__file__).resolve().parents[1]
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp"}
MODEL_KEYS = {"ours": "ours", "auraface": "auraface", "buffalo_l": "buffalo_l", "antelopev2": "antelopev2",
              "adaface": "adaface"}


def detect_align(img, det):
    rows = det(img)
    out = []
    for r in rows:
        if min(r[2], r[3]) < 16 or r[4] < 0 or not landmark_ok(r[4:14].reshape(5, 2), r[:4]):
            continue
        out.append((r[:4].copy(), float(r[14]), align(img, r[4:14].reshape(5, 2))))
    return out


def index_folder(photos, det, rec, cache: Path, threads: int):
    if cache.exists():
        z = np.load(cache)
        if int(z["n_photos"]) == len(photos):
            log(f"  using cached faceprints ({len(z['face_photo'])} faces)")
            return z["face_photo"], z["boxes"], z["emb"], float(z["seconds"])
    # resumable: progress is saved every 100 photos to <cache>.partial.npz, so a closed window or a restart
    # continues where it stopped instead of starting over
    part = cache.with_suffix(".partial.npz")
    face_photo, boxes, embs, start, spent = [], [], [], 0, 0.0
    if part.exists():
        z = np.load(part)
        if int(z["n_photos"]) == len(photos):
            face_photo, boxes = z["face_photo"].tolist(), list(z["boxes"])
            embs = [z["emb"]] if len(z["emb"]) else []
            start, spent = int(z["done"]), float(z["seconds"])
            log(f"  resuming at photo {start}/{len(photos)} ({len(face_photo)} faces so far)")
    t0 = time.monotonic()

    def snapshot(done, final=False):
        fp_ = np.array(face_photo, np.int64)
        B_ = np.array(boxes, np.float32).reshape(-1, 4)
        E_ = np.concatenate(embs).astype(np.float32) if embs else np.zeros((0, 512), np.float32)
        secs_ = spent + time.monotonic() - t0
        np.savez_compressed(cache if final else part, face_photo=fp_, boxes=B_, emb=E_, n_photos=len(photos),
                            seconds=secs_, done=done)
        return fp_, B_, E_, secs_

    def work(i):
        img = imread_any(photos[i])
        return i, (detect_align(img, det) if img is not None else [])

    with ThreadPoolExecutor(threads) as pool:
        for done, (i, faces) in enumerate(pool.map(work, range(start, len(photos))), start + 1):
            if faces:
                embs.append(rec([c for _, _, c in faces]))
                boxes += [b for b, _, _ in faces]
                face_photo += [i] * len(faces)
            if done % 50 == 0 or done == len(photos):
                el = time.monotonic() - t0
                rate = el / (done - start)
                log(f"  upload: {done}/{len(photos)} photos, {len(face_photo)} faces, {rate:.2f} s/photo, "
                    f"~{rate * (len(photos) - done) / 60:.0f} min left")
            if done % 100 == 0 and done < len(photos):
                snapshot(done)
    out = snapshot(len(photos), final=True)
    part.unlink(missing_ok=True)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--photos", required=True, help="wedding folder (sub-folders included)")
    p.add_argument("--selfie", action="append", default=[], help="selfie image (repeat for 2-3 selfies)")
    p.add_argument("--index-only", action="store_true", help="upload step only: find and store the faces, no selfie")
    p.add_argument("--models", default="ours,buffalo_l,antelopev2")
    p.add_argument("--detector", choices=["own", "facefinder", "scrfd"], default="own")
    p.add_argument("--scrfd-mirror", action="store_true")
    p.add_argument("--insightface-dir", default=str(ML / "models" / "insightface"))
    p.add_argument("--adaface-repo", default=str(ML / "third_party" / "AdaFace"))
    p.add_argument("--adaface-ckpt", default=None)
    p.add_argument("--threads", type=int, default=3)
    p.add_argument("--event-id", default="W01", help="neutral name used in logs and the output folder")
    p.add_argument("--out", default=None)
    p.add_argument("--no-links", action="store_true", help="only write results.csv, no photo links")
    p.add_argument("--no-groups", action="store_true", help="skip the person-group discovery tier")
    p.add_argument("--group-min", type=int, default=10, help="faces a group needs to count as evidence")
    p.add_argument("--group-frac", type=float, default=0.5, help="group median must reach this x the maybe level")
    p.add_argument("--group-link", type=float, default=0.9, help="faces are grouped at this x the maybe level")
    a = p.parse_args()
    if not a.selfie and not a.index_only:
        p.error("give --selfie (or --index-only to only process the upload)")
    out = Path(a.out) if a.out else ML / "runs" / f"selfie-{a.event_id}"
    out.mkdir(parents=True, exist_ok=True)
    photos = sorted(str(q) for q in Path(a.photos).rglob("*") if q.suffix.lower() in IMG_EXT and q.is_file())
    log(f"{a.event_id}: {len(photos)} photos; {len(a.selfie)} selfie(s); models: {a.models}")
    cfg = PipeConfig()
    summary, sure_sets, per_model, keys = {}, {}, {}, {}
    for key in [m.strip() for m in a.models.split(",") if m.strip()]:
        label, det, rec = build(key, a)
        keys[label] = key
        mdir = out / key.replace(":", "_").replace("\\", "_").replace("/", "_")
        mdir.mkdir(parents=True, exist_ok=True)
        log(f"=== {label}")
        fp, B, E, secs = index_folder(photos, det, rec, mdir / "index.npz", a.threads)
        size = np.minimum(B[:, 2], B[:, 3]) if len(B) else np.zeros(0)
        ok = size >= cfg.match_px
        th = calibrate(E, fp, ok, cfg, boxes=B)
        if a.index_only:
            log(f"  upload done: {len(E)} faces ({int(ok.sum())} large enough to match) in {len(set(fp.tolist()))} photos, "
                f"{secs / max(len(photos), 1):.2f} s/photo; thresholds sure {th['sure']:.3f}, maybe {th['maybe']:.3f}")
            continue
        # selfie(s): the largest face in each
        Q = []
        for s in a.selfie:
            img = imread_any(s)
            faces = detect_align(img, det) if img is not None else []
            if not faces:
                log("  selfie: no face found by this model's detector")
                continue
            b, sc, crop = max(faces, key=lambda f: f[0][2] * f[0][3])
            log(f"  selfie: face {min(b[2], b[3]):.0f} px, detector confidence {sc:.2f}")
            Q.append(rec([crop])[0])
        if not Q or not len(E):
            summary[label] = {"error": "no selfie face" if not Q else "no faces in photos"}
            continue
        Q = np.stack(Q)
        s = (E @ Q.T).max(1)
        if len(Q) > 1:
            m = Q.mean(0); s = np.maximum(s, E @ (m / np.linalg.norm(m)))
        best = np.full(len(photos), -1.0); np.maximum.at(best, fp, s)
        best_ok = np.full(len(photos), -1.0); np.maximum.at(best_ok, fp[ok], s[ok])
        sure = np.flatnonzero(best_ok >= th["sure"])
        maybe = np.setdiff1d(np.flatnonzero(best >= th["maybe"]), sure)
        # person-level discovery: one face of the bride in a veil or in profile scores low, but a whole group of
        # her faces scores low *consistently*, which strangers never do. The wedding's faces are grouped into
        # people; a group of >= group_min faces whose median score reaches group_frac x the "maybe" level adds all
        # of its photos to "Maybe you (same person group)". On W01 every group of 20+ faces either cleared 0.32 or
        # stayed under 0.15, so the line sits in a wide gap.
        group = np.flatnonzero(np.zeros(len(photos), bool))
        n_groups, group_of = 0, {}
        if not a.no_groups and len(E) > 10:
            g = group_faces(E, fp, ok, th["p999"] * a.group_link)
            floor = th["p999"] * a.group_frac
            hit = np.zeros(len(photos), bool)
            for c in np.unique(g[g >= 0]):
                m = np.flatnonzero(g == c)
                med = float(np.median(s[m]))
                if len(m) >= a.group_min and med >= floor:
                    n_groups += 1
                    hit[fp[m]] = True
                    for i in fp[m].tolist():   # folder per group, so one look at it tells you if it is you
                        group_of.setdefault(i, f"group{n_groups:02d}_{len(m)}faces_median{med:.3f}")
            group = np.setdiff1d(np.flatnonzero(hit), np.union1d(sure, maybe))
        sure_sets[label] = set(np.concatenate([sure, maybe, group]).tolist())   # found in any tier
        per_model[label] = {"best": best, "sure": set(sure.tolist()), "maybe": set(maybe.tolist()),
                            "group": set(group.tolist())}
        order = np.argsort(-best)
        # results for the user
        with open(mdir / "results.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["rank", "tier", "score", "photo"])
            ms, gs = set(maybe.tolist()), set(group.tolist())
            listed = list(order[: len(sure) + len(maybe) + 50]) + [i for i in order if i in gs and i not in
                                                                  set(order[: len(sure) + len(maybe) + 50].tolist())]
            for r, i in enumerate(listed, 1):
                tier = ("your_photos" if i in per_model[label]["sure"] else "maybe" if i in ms
                        else "maybe_group" if i in gs else "below")
                w.writerow([r, tier, f"{best[i]:.4f}", photos[i]])
        if not a.no_links:
            for tier, idx in (("your_photos", sure), ("maybe", maybe), ("maybe_group", group)):
                d = mdir / tier
                shutil.rmtree(d, ignore_errors=True); d.mkdir()
                for r, i in enumerate(sorted(idx, key=lambda k: -best[k]), 1):
                    sub = d / group_of[i] if tier == "maybe_group" else d
                    sub.mkdir(exist_ok=True)
                    dst = sub / f"{r:04d}_{best[i]:.3f}_{Path(photos[i]).name}"
                    try:
                        os.link(photos[i], dst)
                    except OSError:
                        shutil.copy2(photos[i], dst)
        top = np.sort(best)[::-1]
        summary[label] = {"faces": int(len(E)), "matchable_faces": int(ok.sum()), "seconds_per_photo": secs / max(len(photos), 1),
                          "thresholds": {"sure": round(th["sure"], 4), "maybe": round(th["maybe"], 4), "pairs": th["pairs"],
                                         "source": th["source"]},
                          "your_photos": int(len(sure)), "maybe": int(len(maybe)), "maybe_group": int(len(group)),
                          "groups_matched": n_groups,
                          "top_scores": [round(float(x), 3) for x in top[:5]],
                          "score_at_rank_50": round(float(top[49]), 3) if len(top) >= 50 else None}
        v = summary[label]
        log(f"  thresholds: sure {th['sure']:.3f}, maybe {th['maybe']:.3f} ({th['source']})")
        log(f"  RESULT: Your photos {v['your_photos']}, Maybe you {v['maybe']}, Maybe (same person group) "
            f"{v['maybe_group']} from {n_groups} groups; top scores {v['top_scores']}")
        del det, rec
        import gc, torch
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    if a.index_only:
        log("Upload step done for every model. Run again with --selfie to search.")
        return
    labels = list(sure_sets)
    overlap = {f"{x} & {y}": len(sure_sets[x] & sure_sets[y]) for i, x in enumerate(labels) for y in labels[i + 1:]}
    # ---- agreement between models: which photos each found in "Your photos"
    short = {l: keys[l] for l in labels}
    union = sorted(set().union(*sure_sets.values())) if sure_sets else []
    combos = {}
    for i in union:
        who = tuple(l for l in labels if i in sure_sets[l])
        combos.setdefault(who, []).append(i)
    agreement = {(" + ".join(short[l] for l in who) if len(who) < len(labels) else "all models"): len(v)
                 for who, v in sorted(combos.items(), key=lambda kv: (-len(kv[0]), kv[0]))}
    diff_dir = out / "differences"
    shutil.rmtree(diff_dir, ignore_errors=True)
    with open(out / "differences.csv", "w", newline="", encoding="utf-8") as fh,             open(out / "review.csv", "w", newline="", encoding="utf-8") as rv:
        w = csv.writer(fh); r = csv.writer(rv)
        w.writerow(["found_in_your_photos_by"] + [f"{short[l]} tier" for l in labels] + [f"{short[l]} score" for l in labels] + ["photo"])
        r.writerow(["photo", "is_this_the_selfie_person (y/n)"] + [f"{short[l]}" for l in labels])
        for who, idx in combos.items():
            name = "all models" if len(who) == len(labels) else "only " + " + ".join(short[l] for l in who)
            for i in sorted(idx, key=lambda k: -max(per_model[l]["best"][k] for l in labels)):
                tiers = ["your_photos" if i in per_model[l]["sure"] else "maybe" if i in per_model[l]["maybe"]
                         else "maybe_group" if i in per_model[l]["group"] else "-" for l in labels]
                w.writerow([name] + tiers + [f"{per_model[l]['best'][i]:.3f}" for l in labels] + [photos[i]])
                r.writerow([photos[i], ""] + ["found" if i in sure_sets[l] else "-" for l in labels])
                if len(who) < len(labels) and not a.no_links:
                    d = diff_dir / re.sub(r"[^\w+.-]+", "_", name.replace(" + ", "+"))
                    d.mkdir(parents=True, exist_ok=True)
                    dst = d / Path(photos[i]).name
                    if not dst.exists():
                        try:
                            os.link(photos[i], dst)
                        except OSError:
                            shutil.copy2(photos[i], dst)
    L = [f"# Selfie search, {a.event_id} ({len(photos)} photos)", "",
         "| Model | Your photos | Maybe you | Maybe (group) | Total found | Sure / maybe threshold | Top score | Faces found | s/photo |",
         "|---|---|---|---|---|---|---|---|---|"]
    for k, v in summary.items():
        if "error" in v:
            L.append(f"| {k} | {v['error']} | | | | | | | |")
            continue
        L.append(f"| {k} | {v['your_photos']} | {v['maybe']} | {v['maybe_group']} | "
                 f"{v['your_photos'] + v['maybe'] + v['maybe_group']} | "
                 f"{v['thresholds']['sure']:.3f} / {v['thresholds']['maybe']:.3f} | "
                 f"{v['top_scores'][0]:.3f} | {v['faces']} | {v['seconds_per_photo']:.2f} |")
    L += ["", "## Agreement (photos found in any tier)", "", "| Found by | Photos |", "|---|---|"]
    L += [f"| {k} | {n} |" for k, n in agreement.items()]
    L += ["", f"Photos found by every model: {agreement.get('all models', 0)}; found by only some: "
          f"{sum(n for k, n in agreement.items() if k != 'all models')} (listed in differences.csv, linked in differences/). "
          "Mark review.csv (y/n) and the script can turn it into precision and recall per model.", "",
          "Scores are not comparable between models (each has its own scale); the tiers use each model's own "
          "thresholds measured on this wedding. Open the your_photos / maybe folders to see which model is right."]
    (out / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (out / "summary.json").write_text(json.dumps({"models": summary, "overlap": overlap, "agreement": agreement},
                                                 indent=1), encoding="utf-8")
    for line in L[2:]:
        print(line)
    log(f"Done. Summary: {out / 'summary.md'}")


if __name__ == "__main__":
    main()
