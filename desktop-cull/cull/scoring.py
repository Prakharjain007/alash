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
        """SELECT p.id, p.camera, p.features, p.burst, p.moment, p.label, p.rating, d.aesthetic, d.p_blurry, d.p_badexp
           FROM photos p LEFT JOIN deep d ON d.photo_id = p.id WHERE p.error IS NULL AND p.analysed > 0""")}
    models_only = cat.engine.name == "models"
    vip_people = {r["id"] for r in cat.q("SELECT id FROM people WHERE vip=1")}
    faces: dict[int, list] = defaultdict(list)
    for f in cat.q("SELECT photo_id, size, blink, speech, smile, gaze_away, sharpness, person_id FROM faces"):
        faces[f["photo_id"]].append(dict(f))
    by_cam: dict[str, list[int]] = defaultdict(list)
    for pid, p in photos.items():
        p["f"] = json.loads(p["features"])
        by_cam[p["camera"] or ""].append(pid)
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
        eyes = [(p, max((fc["sharpness"] or 0) for fc in faces[p])) for p in ids
                if any(fc["sharpness"] for fc in faces[p])]
        for (pid, _), rank in zip(eyes, _ranks([math.log1p(v) for _, v in eyes])):
            photos[pid]["eye_rank"] = rank
    vectors = {}
    for pid, p in photos.items():
        f = p["f"]
        fs = faces[pid]
        largest = max((fc["size"] for fc in fs), default=0)
        main = [fc for fc in fs if fc["size"] >= 0.5 * largest and fc["blink"] is not None]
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
            "blink": max((fc["blink"] for fc in main), default=0.0),
            "speech": max((fc["speech"] or 0 for fc in main), default=0.0),
            "smile": float(np.mean([fc["smile"] or 0 for fc in main])) if main else 0.0,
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
    TASTE_FILE.parent.mkdir(parents=True, exist_ok=True)
    TASTE_FILE.write_text(json.dumps({"samples": samples, "model": weights}))
    return {"samples": len(samples), "trained": weights is not None}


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
    flags: dict[int, list[str]] = {}
    reasons: dict[int, str] = {}
    for pid, p in photos.items():
        vec = p["vec"]
        f: list[str] = []
        if cat.engine.name == "models":
            soft = p["p_blurry"] is not None and p["p_blurry"] >= BLUR_PROB[profile_name]
        else:
            soft = vec["eye_sharp"] < prof.blur_rank if p.get("eye_rank") is not None else vec["sharp"] < prof.blur_rank
        if soft:
            f.append("blurred")
        if vec["blink"] >= prof.blink:
            f.append("closed_eyes")
        if vec["speech"] >= prof.speech:
            f.append("mid_speech")
        if vec["exposure"] >= 0.6:
            f.append("exposure")
        flags[pid] = f
        why = []
        if "blurred" in f:
            why.append("soft eyes" if p.get("eye_rank") is not None else "soft")
        if "closed_eyes" in f:
            why.append("eyes closed")
        if "mid_speech" in f:
            why.append("mid-speech")
        if "exposure" in f:
            why.append("exposure")
        if vec["vip"] > 0:
            why.append("VIP")
        reasons[pid] = ", ".join(why)
    bursts: dict[int, list[int]] = defaultdict(list)
    for pid, p in photos.items():
        bursts[p["burst"] or -pid].append(pid)
    out: dict[int, dict] = {}
    for ids in bursts.values():
        ranked = sorted(ids, key=lambda p: (len(flags[p]) > 0, -final[p]))
        keepers = ranked[: prof.keep_per_burst]
        for rank, pid in enumerate(ranked):
            buckets = list(flags[pid])
            if rank > 0 and len(ids) > 1 and pid not in keepers:
                buckets.append("duplicate")
            if pid in keepers:
                clean = not flags[pid]
                close = len(ranked) > 1 and abs(final[ranked[0]] - final[ranked[1]]) <= prof.review_margin
                if clean and not (close and rank == 0 and prof.keep_per_burst == 1):
                    ai = "pick"
                    buckets.append("ai_pick")
                else:
                    ai = "review"
                    buckets.append("needs_review")
            else:
                ai = "reject"
            out[pid] = {"score": final[pid], "ai_label": ai, "buckets": buckets, "reason": reasons[pid],
                        "burst": photos[pid]["burst"] or -pid, "rank": rank, "vec": photos[pid]["vec"]}
    return out


def score(cat: Catalog, profile_name: str = "balanced") -> dict[str, int]:
    results = compute(cat, profile_name)
    counts: dict[str, int] = defaultdict(int)
    for r in results.values():
        for b in r["buckets"]:
            counts[b] += 1
    cat.many("UPDATE photos SET score=?, ai_label=?, buckets=?, reason=? WHERE id=?",
             [(r["score"], r["ai_label"], json.dumps(r["buckets"]), r["reason"], pid) for pid, r in results.items()])
    cat.put("profile", profile_name)
    cat.put("taste_blend", _taste_scores({})[1])
    return dict(counts)
