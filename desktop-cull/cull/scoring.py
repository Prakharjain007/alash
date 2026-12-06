"""Scores, review buckets and the suggested keeper of every burst.

Every measurement is turned into a rank within its own camera (a phone, a 24-70 and a high-ISO
body never share a scale), then combined with face signals: closed eyes, mid-speech, sharp eyes,
smiles and VIPs. The photographer's own picks and rejects train a small local model ("taste") that
is blended in once there are enough of them; it learns from numbers only, never from images.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from cull.catalog import Catalog
from cull.final_selection import wedding_functions
from cull.timeline import corrected_times

from cull.engines import current as _engine

_SUFFIX = "" if _engine().name == "classic" else f"-{_engine().name}"
TASTE_FILE = Path.home() / ".studioslate-cull" / f"taste{_SUFFIX}.json"
HEAD_FILE = Path.home() / ".studioslate-cull" / f"taste_head{_SUFFIX}.json"  # from tools/train_taste.py


@dataclass(frozen=True)
class Profile:
    name: str
    burst_window: float  # seconds between frames of one burst
    burst_hash: int  # max difference-hash distance to the burst's first frame
    burst_cosine: float
    blur_rank: float  # below this sharpness rank (within camera) a frame counts as soft
    blink: float  # blendshape score for closed eyes
    speech: float
    keep_per_burst: int
    review_margin: float  # top two within this score margin -> needs review


PROFILES = {
    "conservative": Profile("conservative", 2.0, 6, 0.95, 0.06, 0.65, 0.55, 2, 0.08),
    "balanced": Profile("balanced", 3.0, 9, 0.92, 0.12, 0.55, 0.45, 1, 0.05),
    "aggressive": Profile("aggressive", 5.0, 12, 0.88, 0.2, 0.45, 0.35, 1, 0.03),
}

FEATURES = ["sharp", "eye_sharp", "exposure", "noise", "motion", "blink", "speech", "smile", "gaze", "faces",
            "vip", "face_size", "aesthetic", "ai_sharp"]
BLUR_PROB = {"conservative": 0.75, "balanced": 0.6, "aggressive": 0.5}  # models engine: SigLIP "blurry" share


def _ranks(values: list[float]) -> list[float]:
    if len(values) == 1:
        return [0.5]
    ordered = sorted(enumerate(values), key=lambda pair: pair[1])
    ranks = [0.0] * len(values)
    start = 0
    while start < len(ordered):
        end = start + 1
        while end < len(ordered) and ordered[end][1] == ordered[start][1]:
            end += 1
        rank = (start + end - 1) / (2 * (len(values) - 1))
        for original, _ in ordered[start:end]:
            ranks[original] = rank
        start = end
    return ranks


def _vectors(cat: Catalog) -> tuple[dict[int, dict], dict[int, np.ndarray]]:
    photos = {r["id"]: dict(r) for r in cat.q(
        """SELECT p.id, p.rel, p.chapter, d.scene, p.camera, p.features, p.dhash, p.descriptor, p.burst, p.moment, p.label, p.rating, d.aesthetic, d.p_blurry, d.p_badexp
           FROM photos p LEFT JOIN deep d ON d.photo_id = p.id WHERE p.error IS NULL AND p.analysed > 0""")}
    models_only = cat.engine.name == "models"
    vip_people = {r["id"] for r in cat.q("SELECT id FROM people WHERE vip=1")}
    faces: dict[int, list] = defaultdict(list)
    for f in cat.q("SELECT photo_id, size, confidence, blink, speech, smile, gaze_away, sharpness, person_id, ai_closed, ai_talking FROM faces"):
        faces[f["photo_id"]].append(dict(f))
    by_cam: dict[str, list[int]] = defaultdict(list)
    for pid, p in photos.items():
        p["f"] = json.loads(p["features"])
        by_cam[p["camera"] or ""].append(pid)
        reliable = [face for face in faces[pid]
                    if face["confidence"] is None or face["confidence"] >= 0.73]
        largest = max((face["size"] for face in reliable), default=0)
        p["faces"] = [face for face in reliable if face["size"] >= max(64, 0.7 * largest)]
    # Within-camera ranks for sharpness, eye sharpness and noise.
    for ids in by_cam.values():
        for key, getter in (
            ("sharp_rank", (lambda p: 1 - (photos[p]["p_blurry"] if photos[p]["p_blurry"] is not None else 0.5))
             if models_only else (lambda p: math.log1p(photos[p]["f"]["sharpness"]))),
            ("noise_rank", lambda p: photos[p]["f"]["noise"]),
            ("aesthetic_rank", lambda p: photos[p]["aesthetic"] if photos[p]["aesthetic"] is not None else 0.0),
            ("ai_sharp_rank", lambda p: 1 - (photos[p]["p_blurry"] if photos[p]["p_blurry"] is not None else 0.5)),
        ):
            for pid, rank in zip(ids, _ranks([getter(p) for p in ids])):
                photos[pid][key] = rank
        eyes = [(pid, max(values)) for pid in ids
                if (values := [face["sharpness"] for face in photos[pid]["faces"] if face["sharpness"] is not None])]
        for (pid, _), rank in zip(eyes, _ranks([math.log1p(v) for _, v in eyes])):
            photos[pid]["eye_rank"] = rank
    vectors = {}
    for pid, p in photos.items():
        f = p["f"]
        fs = faces[pid]
        largest = max((fc["size"] for fc in fs), default=0)
        main = p["faces"]
        smiles = [face["smile"] for face in main if face["smile"] is not None]
        exposure_bad = min(1.0, f["highlights"] * 6 + max(0.0, f["shadows"] - 0.1) * 3
                           + abs(f["brightness"] - 118) / 255)
        if models_only and p["p_badexp"] is not None:
            exposure_bad = p["p_badexp"]
        vec = {
            "sharp": p.get("sharp_rank", 0.5),
            "eye_sharp": p.get("eye_rank", p.get("sharp_rank", 0.5)),
            "exposure": exposure_bad,
            "noise": p.get("noise_rank", 0.5),
            "motion": max(0.0, f["motion"] - 0.45) * (1 - p.get("sharp_rank", 0.5)),
            "blink": max((fc["blink"] or 0.0 for fc in main), default=0.0),
            "speech": max((fc["speech"] or 0 for fc in main), default=0.0),
            "smile": float(np.mean(smiles)) if smiles else 0.0,
            "gaze": max((fc["gaze_away"] or 0 for fc in main), default=0.0),
            "faces": min(1.0, len(fs) / 4),
            "vip": min(1.0, sum(1 for fc in fs if fc["person_id"] in vip_people) / 2),
            "face_size": min(1.0, largest / 400),
            "aesthetic": p.get("aesthetic_rank", 0.5),
            "ai_sharp": p.get("ai_sharp_rank", 0.5),
        }
        if models_only:
            vec["noise"], vec["motion"], vec["gaze"] = 0.5, 0.0, 0.0
        p["vec"] = vec
        vectors[pid] = np.array([vec[k] for k in FEATURES], np.float32)
    return photos, vectors


BASE_WEIGHTS = np.array(_engine().weights, np.float32)


# --- taste: a tiny logistic model trained on this photographer's picks and rejects ---------------


def _load_taste() -> dict:
    try:
        return json.loads(TASTE_FILE.read_text())
    except (OSError, ValueError):
        return {"samples": []}


def learn(cat: Catalog) -> dict:
    """Adds this event's decisions to the photographer's taste and refits. Returns a summary."""
    photos, vectors = _vectors(cat)
    taste = _load_taste()
    event = str(cat.folder)
    samples = [s for s in taste.get("samples", []) if s["event"] != event and len(s["x"]) == len(FEATURES)]
    for pid, p in photos.items():
        if p["label"] in ("pick", "reject"):
            samples.append({"event": event, "x": vectors[pid].tolist(), "y": 1 if p["label"] == "pick" else 0})
    samples = samples[-5000:]
    weights = None
    if len({s["y"] for s in samples}) == 2 and len(samples) >= 30:
        x = np.array([s["x"] for s in samples], np.float32)
        y = np.array([s["y"] for s in samples], np.float32)
        mu, sd = x.mean(0), x.std(0) + 1e-3
        z = (x - mu) / sd
        w = np.zeros(z.shape[1], np.float32)
        b = 0.0
        for _ in range(400):  # plain gradient descent with L2; tiny data, converges fast
            p = 1 / (1 + np.exp(-(z @ w + b)))
            w -= 0.1 * (z.T @ (p - y) / len(y) + 0.01 * w)
            b -= 0.1 * float((p - y).mean())
        weights = {"w": w.tolist(), "b": b, "mu": mu.tolist(), "sd": sd.tolist()}
    comparisons = [record for record in taste.get("comparisons", []) if record["event"] != event]
    for entry in cat.q("SELECT payload FROM (SELECT id, payload FROM history WHERE action = 'decide' ORDER BY id DESC LIMIT 2000) ORDER BY id"):
        battle = json.loads(entry["payload"])
        winners = [pid for pid in battle.get("preferred", []) if pid in vectors]
        alternatives = [pid for pid in battle.get("alternatives", []) if pid in vectors]
        if winners and alternatives:
            comparisons.append({"event": event, "differences": [
                (vectors[winner] - vectors[other]).tolist()
                for winner in winners for other in alternatives
            ]})
    comparisons = comparisons[-1200:]
    differences = [x for record in comparisons for x in record["differences"] if len(x) == len(FEATURES)]
    pair_weights = None
    if len(comparisons) >= 12 and len(differences) >= 30:
        x = np.asarray(differences, np.float32)
        scale = np.maximum(np.std(x, axis=0), .1)
        x = x / scale
        pair_weights = np.zeros(x.shape[1], np.float32)
        for _ in range(220):
            probability = 1 / (1 + np.exp(np.clip(x @ pair_weights, -25, 25)))
            pair_weights += .08 * (x.T @ probability / len(x) - .045 * pair_weights)
        pair_weights = (pair_weights / scale).tolist()

    TASTE_FILE.parent.mkdir(parents=True, exist_ok=True)
    TASTE_FILE.write_text(json.dumps({"samples": samples, "model": weights, "comparisons": comparisons,
                                     "pair_weights": pair_weights}))
    return {"samples": len(samples), "trained": weights is not None, "battles": len(comparisons),
            "pairwise_trained": pair_weights is not None}


def _battle_preference(vectors: dict[int, np.ndarray]) -> dict[int, float]:
    coefficients = _load_taste().get("pair_weights")
    if coefficients is None or len(coefficients) != len(FEATURES):
        return {}
    weights = np.array(coefficients, np.float32)
    return {pid: float(.18 * np.tanh(vector @ weights)) for pid, vector in vectors.items()}


def _taste_scores(vectors: dict[int, np.ndarray]) -> tuple[dict[int, float], float]:
    taste = _load_taste()
    model = taste.get("model")
    if not model:
        return {}, 0.0
    w, mu, sd = (np.array(model[k], np.float32) for k in ("w", "mu", "sd"))
    if len(w) != len(FEATURES):  # trained before the feature list grew: ignore until relearned
        return {}, 0.0
    blend = min(0.6, len(taste.get("samples", [])) / 500)  # trust grows with the number of decisions
    return {pid: float((((v - mu) / sd) @ w + model["b"]) * 0.25) for pid, v in vectors.items()}, blend


# --- the trained head: learned offline from past events (what was delivered vs. not) -------------


def head_inputs(photos: dict[int, dict], vectors: dict[int, np.ndarray]) -> dict[int, np.ndarray]:
    """Each photo's measurements plus how it compares with the rest of its burst (zeros if alone)."""
    groups: dict[int, list[int]] = defaultdict(list)
    for pid, p in photos.items():
        groups[p["burst"] or -pid].append(pid)
    out = {}
    for ids in groups.values():
        mean = np.mean([vectors[i] for i in ids], axis=0)
        for pid in ids:
            rel = vectors[pid] - mean if len(ids) > 1 else np.zeros_like(mean)
            out[pid] = np.concatenate([vectors[pid], rel]).astype(np.float32)
    return out


def load_head(path: Path = HEAD_FILE) -> dict | None:
    try:
        head = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return head if head.get("features") == FEATURES and head.get("blend", 0) > 0 else None


def head_logits(head: dict, inputs: dict[int, np.ndarray]) -> dict[int, float]:
    w, mu, sd = (np.array(head[k], np.float32) for k in ("w", "mu", "sd"))
    return {pid: float(((x - mu) / sd) @ w + head["b"]) for pid, x in inputs.items()}


# --- scoring and buckets ---------------------------------------------------------------------------


def compute(cat: Catalog, profile_name: str = "balanced", *, head: dict | None | str = "installed",
            use_taste: bool = True) -> dict[int, dict]:
    """Scores and labels every photo without saving. `head`: "installed", a head dict, or None."""
    prof = PROFILES[profile_name]
    photos, vectors = _vectors(cat)
    if not photos:
        return {}
    weights = np.array(cat.engine.weights, np.float32)
    final = {pid: float(v @ weights) for pid, v in vectors.items()}
    head = load_head() if head == "installed" else head
    if head:
        logits = head_logits(head, head_inputs(photos, vectors))
        base_v, head_v = np.array(list(final.values())), np.array([logits[p] for p in final])
        scale = (base_v.std() + 1e-6) / (head_v.std() + 1e-6)  # bring the head onto the base score's scale
        hb = float(head["blend"])
        final = {pid: (1 - hb) * b + hb * (base_v.mean() + (logits[pid] - head_v.mean()) * scale)
                 for pid, b in final.items()}
    learned, blend = _taste_scores(vectors) if use_taste else ({}, 0.0)
    if blend:
        final = {pid: (1 - blend) * b + blend * learned.get(pid, b) for pid, b in final.items()}
    if use_taste:
        preferences = _battle_preference(vectors)
        if preferences:
            final = {pid: score + preferences[pid] for pid, score in final.items()}
    flags: dict[int, list[str]] = {}
    reasons: dict[int, str] = {}
    for pid, p in photos.items():
        vec = p["vec"]
        f: list[str] = []
        measurements = p["f"]
        blur_reason = _blur_reason(p, prof, cat.engine.name)
        if blur_reason:
            f.append("blurred")
        for bucket, cue, model in (("closed_eyes", "blink", "ai_closed"), ("mid_speech", "speech", "ai_talking")):
            cutoff = max(0.68, getattr(prof, cue))
            if any(_clear_face_signal(face[cue], face[model], cutoff) for face in p["faces"]):
                f.append(bucket)
        exposure = _exposure_flag(measurements)
        if exposure:
            f.append(exposure)
        flags[pid] = f
        why = []
        if "blurred" in f:
            why.append(blur_reason)
        if "closed_eyes" in f:
            why.append("eyes closed")
        if "mid_speech" in f:
            why.append("possible mid-speech")
        why.extend(flag for flag in f if flag in ("overexposure", "underexposure"))
        if vec["vip"] > 0:
            why.append("VIP")
        reasons[pid] = ", ".join(why)
    functions = wedding_functions(cat, [dict(row, id=pid) for pid, row in photos.items() if "rel" in row])
    bursts: dict[tuple, list[int]] = defaultdict(list)
    for pid, p in photos.items():
        bursts[p["burst"] or -pid, functions.get(pid)].append(pid)
    out: dict[int, dict] = {}
    for ids in bursts.values():
        ranked = sorted(ids, key=lambda p: (len(flags[p]) > 0, -final[p]))
        eligible = [pid for pid in ranked if photos[pid]["label"] != "reject"]
        keepers = eligible[: prof.keep_per_burst]
        for rank, pid in enumerate(ranked):
            buckets = list(flags[pid])
            duplicate_of = next((keeper for keeper in keepers if pid not in keepers and photos[pid]["label"] != "pick" and
                                 _close_match(photos[pid], photos[keeper], prof)), None)
            if duplicate_of is not None:
                buckets.append("duplicate")
                reasons[pid] = ", ".join(filter(None, (reasons[pid], "near-identical to a preferred frame")))
            if pid in keepers:
                clean = not flags[pid]
                close = (len(eligible) > 1 and not flags[eligible[1]]
                         and abs(final[eligible[0]] - final[eligible[1]]) <= prof.review_margin)
                if clean and not (close and pid == keepers[0] and prof.keep_per_burst == 1):
                    ai = "pick"
                    buckets.append("ai_pick")
                else:
                    ai = "review"
                    buckets.append("needs_review")
            elif duplicate_of is None and not flags[pid] and photos[pid]["label"] != "reject":
                ai = "review"
                buckets.append("needs_review")
                reasons[pid] = ", ".join(filter(None, (reasons[pid], "different frame in burst")))
            else:
                ai = "reject"
            out[pid] = {"score": final[pid], "ai_label": ai, "buckets": buckets, "reason": reasons[pid],
                        "burst": photos[pid]["burst"] or -pid, "rank": rank, "vec": photos[pid]["vec"],
                        "duplicate_of": duplicate_of}
    _deduplicate_sequences(cat, photos, out, functions)
    return out


def _deduplicate_sequences(cat: Catalog, photos: dict, results: dict, functions: dict | None = None) -> None:
    """Retain a preferred frame across burst boundaries when the images are closely related."""
    times = corrected_times(cat)
    functions = functions or {}
    window = 45
    neighbors: dict[int, list[tuple[int, float, int, np.ndarray]]] = defaultdict(list)
    ordered = sorted(results, key=lambda pid: (
        photos[pid]["label"] != "pick", results[pid]["ai_label"] != "pick", -results[pid]["score"], pid,
    ))
    for pid in ordered:
        row, result = photos[pid], results[pid]
        if row["label"] == "reject" or (result["ai_label"] == "reject" and row["label"] != "pick"):
            continue
        captured = times.get(pid, 0)
        if not captured or not row["dhash"] or not row["descriptor"]:
            continue
        descriptor = np.frombuffer(row["descriptor"], np.float16).astype(np.float32)
        fingerprint = int(row["dhash"], 16)
        bucket = int(captured // window)
        best, best_similarity = None, 0.0
        if row["label"] != "pick":
            for slot in range(bucket - 1, bucket + 2):
                for other, time, other_hash, other_vector in neighbors[slot]:
                    seconds = abs(captured - time)
                    gap = (fingerprint ^ other_hash).bit_count()
                    if (seconds > window or gap > 14 or descriptor.shape != other_vector.shape
                            or functions.get(pid) != functions.get(other)):
                        continue
                    burst = row.get("burst")
                    if burst is not None and burst == photos[other].get("burst"):
                        continue
                    similarity = float(descriptor @ other_vector)
                    same_camera = bool(row.get("camera")) and row["camera"] == photos[other].get("camera")
                    if same_camera:
                        close = (
                            (cat.engine.deep and seconds <= 7 and gap <= 11 and similarity >= .93)
                            or (seconds <= 25 and gap <= 8 and similarity >= .96)
                            or (seconds <= 20 and gap <= 14 and similarity >= .97)
                            or (gap <= 6 and similarity >= .985)
                        )
                    else:
                        close = seconds <= 7 and gap <= 4 and similarity >= .985
                    if close and similarity > best_similarity:
                        best, best_similarity = other, similarity
        if best is None:
            neighbors[bucket].append((pid, captured, fingerprint, descriptor))
            continue
        result["duplicate_of"] = best
        result["ai_label"] = "reject"
        result["buckets"] = [flag for flag in result["buckets"] if flag not in ("ai_pick", "needs_review")]
        result["buckets"].append("duplicate")
        result["reason"] = ", ".join(filter(None, (result["reason"], "similar to a preferred frame nearby")))

def _blur_reason(photo: dict, profile: Profile, engine: str) -> str | None:
    f = photo["f"]
    model = photo["p_blurry"]
    if engine == "models":
        return "model detected blur" if model is not None and model >= BLUR_PROB[profile.name] else None

    # Eye and frame Laplacians use different kernels. Compare each only to its own scale.
    eye = max((face["sharpness"] for face in photo["faces"] if face["sharpness"] is not None), default=None)
    if eye is not None and eye >= 120 and photo.get("eye_rank", 0) >= 0.35:
        return None
    peak = f["sharpness"]
    global_sharpness = f.get("sharpness_global", peak)
    luminance = f.get("luminance_median", f["brightness"])
    # shortcut: fixed seed thresholds for 1024 px previews; tune on labelled event/camera slices.
    if 30 <= luminance <= 225 and 1 <= peak < 180 and global_sharpness < 100:
        return "very low detail across frame"
    if eye is not None and eye < 65 and (photo.get("eye_rank", 1) < profile.blur_rank or model is not None and model >= .58):
        return "soft eyes"
    if 30 <= luminance <= 225 and 1 <= peak < 1800 and photo["vec"]["sharp"] < profile.blur_rank:
        return "low sharpness for this camera"
    if model is not None and model >= .82 and (eye is not None and eye < 120 or 1 <= peak < 1800):
        return "model and measured softness"
    return None


def _clear_face_signal(value: float | None, model: float | None, cutoff: float) -> bool:
    if value is None or value < cutoff:
        return False
    if model is None:
        return True
    # Equal scores generally mean the model supplied the fallback measurement.
    return value >= 0.85 if value == model else model >= 0.58


def _close_match(photo: dict, keeper: dict, profile: Profile) -> bool:
    if not all(row["dhash"] and row["descriptor"] for row in (photo, keeper)):
        return False
    hamming = (int(photo["dhash"], 16) ^ int(keeper["dhash"], 16)).bit_count()
    if hamming > profile.burst_hash:
        return False
    first, second = (np.frombuffer(row["descriptor"], np.float16).astype(np.float32) for row in (photo, keeper))
    return first.shape == second.shape and float(first @ second) >= 0.93


def _exposure_flag(features: dict) -> str | None:
    subject = "subject_median" in features
    median = features.get("subject_median", features.get("luminance_median", features["brightness"]))
    shadows = features.get("subject_shadows" if subject else "shadows", 0)
    highlights = features.get("subject_highlights" if subject else "highlights", 0)
    bias = features.get("exposure_bias") or 0
    if highlights >= (0.18 if bias >= 0.7 else 0.10) and median >= (160 if subject else 145):
        return "overexposure"
    if shadows >= (0.30 if bias <= -0.7 else 0.20) and median <= (47 if subject else 64):
        return "underexposure"
    return None


def refresh_review_categories(cat: Catalog) -> None:
    """Update saved categories using existing previews, without rerunning the AI models."""
    with cat.lock:
        if cat.get("review_rules_v2", False):
            return
        rows = cat.q("""SELECT id, rel, raw_rel, features FROM photos
                        WHERE analysed > 0 AND error IS NULL AND score IS NOT NULL AND features IS NOT NULL""")
        if not rows:
            return
        import cv2
        from PIL import Image
        from cull.analysis import exposure_histogram
        from cull.media import exposure_bias

        faces: dict[int, list] = defaultdict(list)
        for face in cat.q("SELECT photo_id, box FROM faces WHERE box IS NOT NULL"):
            faces[face["photo_id"]].append(json.loads(face["box"]))
        updates = []
        for row in rows:
            measurements = json.loads(row["features"])
            if "luminance_median" not in measurements:
                try:
                    with Image.open(cat.cache_path(row["id"], "preview")) as preview:
                        frame_size = preview.size
                        preview.thumbnail((1024, 1024))
                        gray = cv2.cvtColor(np.asarray(preview.convert("RGB")), cv2.COLOR_RGB2GRAY)
                        measurements.update(exposure_histogram(gray, faces[row["id"]], frame_size))
                except OSError:
                    pass
                measurements["exposure_bias"] = exposure_bias(cat.folder / row["rel"])
                if measurements["exposure_bias"] is None and row["raw_rel"]:
                    measurements["exposure_bias"] = exposure_bias(cat.folder / row["raw_rel"])
                updates.append((json.dumps(measurements), row["id"]))
        if updates:
            cat.many("UPDATE photos SET features=? WHERE id=?", updates)
        score(cat, cat.get("profile", "balanced"))
        cat.put("review_rules_v2", True)


def exposure_bucket(features: dict) -> str:
    """Choose the dominant direction using clipped pixels and overall brightness."""
    light = features.get("brightness", 118)
    bright = features.get("highlights", 0) * 6 + max(0, light - 118) / 255
    dark = max(0, features.get("shadows", 0) - 0.1) * 3 + max(0, 118 - light) / 255
    return "underexposure" if dark > bright else "overexposure"


def upgrade_exposure_buckets(cat: Catalog) -> None:
    """Split legacy exposure flags using the catalog's existing measurements."""
    with cat.lock:
        rows = cat.q("""SELECT id, features, buckets, reason FROM photos
                        WHERE EXISTS (SELECT 1 FROM json_each(buckets) WHERE value = 'exposure')""")
        updates = []
        for row in rows:
            direction = exposure_bucket(json.loads(row["features"] or "{}"))
            flags = [direction if flag == "exposure" else flag for flag in json.loads(row["buckets"])]
            reason = ", ".join(direction if item == "exposure" else item
                               for item in (row["reason"] or "").split(", "))
            updates.append((json.dumps(flags), reason, row["id"]))
        if updates:
            cat.many("UPDATE photos SET buckets=?, reason=? WHERE id=?", updates)


def score(cat: Catalog, profile_name: str = "balanced") -> dict[str, int]:
    results = compute(cat, profile_name)
    counts: dict[str, int] = defaultdict(int)
    for r in results.values():
        for b in r["buckets"]:
            counts[b] += 1
    cat.many("UPDATE photos SET score=?, ai_label=?, buckets=?, reason=?, duplicate_of=? WHERE id=?",
             [(r["score"], r["ai_label"], json.dumps(r["buckets"]), r["reason"], r["duplicate_of"], pid)
              for pid, r in results.items()])
    cat.put("blur_duplicate_rules_v3", True)
    cat.put("profile", profile_name)
    cat.put("taste_blend", _taste_scores({})[1])
    return dict(counts)
