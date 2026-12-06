"""One timeline for every camera, then bursts and "same moment" groups.

Second shooters' camera clocks are rarely set together. For each camera the offset to the main
camera is estimated by finding shots that look alike (layout+colour descriptor) and taking the most
common time difference between them; a clear peak with enough agreeing pairs is trusted, otherwise
the photographer pins it by choosing one photo of the same moment from each camera.
"""

from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np

from cull.catalog import Catalog

MATCH_COSINE = 0.92  # descriptor similarity for "probably the same scene"
OFFSET_BIN = 2.0  # seconds
MIN_AGREEING = 4


def _descriptors(rows) -> np.ndarray:
    return np.stack([np.frombuffer(r["descriptor"], np.float16).astype(np.float32) for r in rows])


def estimate_offsets(cat: Catalog) -> dict[str, dict]:
    """Updates `cameras` with an automatic offset for every camera without a manual one."""
    rows = cat.q("SELECT id, camera, captured, descriptor FROM photos WHERE descriptor IS NOT NULL AND error IS NULL")
    by_cam: dict[str, list] = defaultdict(list)
    for r in rows:
        by_cam[r["camera"] or "Unknown camera"].append(r)
    if not by_cam:
        return {}
    manual = {r["camera"]: r for r in cat.q("SELECT * FROM cameras WHERE source='manual'")}
    main = max(by_cam, key=lambda c: len(by_cam[c]))
    out = {main: {"offset": 0.0, "source": "main", "confidence": 1.0, "photos": len(by_cam[main])}}
    ref = by_cam[main]
    ref_desc = _descriptors(ref)
    ref_t = np.array([r["captured"] for r in ref], np.float64)
    for cam, items in by_cam.items():
        if cam == main:
            continue
        if cam in manual:
            out[cam] = {"offset": manual[cam]["offset"], "source": "manual", "confidence": 1.0, "photos": len(items)}
            continue
        desc = _descriptors(items)
        # Sample to keep this quick on big events (similarity is n x m).
        step = max(1, len(items) // 600)
        sims = desc[::step] @ ref_desc.T
        diffs = []
        for i, row in enumerate(sims):
            j = int(row.argmax())
            if row[j] >= cat.engine.match_cosine:
                diffs.append(ref_t[j] - items[i * step]["captured"])
        offset, confidence = 0.0, 0.0
        if diffs:
            bins = Counter(round(d / OFFSET_BIN) for d in diffs)
            (best, count), = bins.most_common(1)
            near = [d for d in diffs if abs(d / OFFSET_BIN - best) <= 1]
            if count >= MIN_AGREEING:
                offset = float(np.median(near))
                confidence = min(1.0, count / max(6, len(diffs) * 0.5))
        out[cam] = {"offset": offset, "source": "auto" if confidence else "none", "confidence": confidence,
                    "photos": len(items)}
    cat.many(
        """INSERT INTO cameras(camera, offset, source, confidence) VALUES(?,?,?,?)
           ON CONFLICT(camera) DO UPDATE SET offset=excluded.offset, source=excluded.source,
           confidence=excluded.confidence WHERE cameras.source != 'manual'""",
        [(c, v["offset"], v["source"], v["confidence"]) for c, v in out.items()],
    )
    return out


def anchor(cat: Catalog, main_photo: int, other_photo: int) -> float:
    """The photographer's pin: these two photos (two cameras) show the same moment."""
    a, b = (cat.q("SELECT camera, captured FROM photos WHERE id=?", (pid,))[0] for pid in (main_photo, other_photo))
    offsets = {r["camera"]: r["offset"] for r in cat.q("SELECT camera, offset FROM cameras")}
    offset = (a["captured"] + offsets.get(a["camera"], 0.0)) - b["captured"]
    cat.x("""INSERT INTO cameras(camera, offset, source, confidence) VALUES(?,?, 'manual', 1)
             ON CONFLICT(camera) DO UPDATE SET offset=excluded.offset, source='manual', confidence=1""",
          (b["camera"], offset))
    return offset


def corrected_times(cat: Catalog) -> dict[int, float]:
    offsets = {r["camera"]: r["offset"] for r in cat.q("SELECT camera, offset FROM cameras")}
    return {
        r["id"]: (r["captured"] or 0.0) + offsets.get(r["camera"], 0.0)
        for r in cat.q("SELECT id, camera, captured FROM photos WHERE error IS NULL AND analysed > 0")
    }


def _hamming(a: str, b: str) -> int:
    return (int(a, 16) ^ int(b, 16)).bit_count()


def group(cat: Catalog, window: float, max_hash: int, min_cosine: float) -> None:
    """Bursts (one camera, close in time, look alike) and moments (bursts from any camera that
    overlap in corrected time and look alike: the same moment from two angles)."""
    times = corrected_times(cat)
    rows = {r["id"]: r for r in cat.q(
        "SELECT id, camera, dhash, descriptor FROM photos WHERE error IS NULL AND analysed > 0")}
    if not rows:
        return
    desc = {pid: np.frombuffer(r["descriptor"], np.float16).astype(np.float32) for pid, r in rows.items()}
    burst_of: dict[int, int] = {}
    bursts: list[list[int]] = []
    per_cam: dict[str, list[int]] = defaultdict(list)
    for pid, r in rows.items():
        per_cam[r["camera"] or ""].append(pid)
    for ids in per_cam.values():
        ids.sort(key=lambda p: times[p])
        current: list[int] = []
        for pid in ids:
            if current:
                head, prev = current[0], current[-1]
                same = (
                    times[pid] - times[prev] <= window
                    and times[pid] - times[head] <= window * 6
                    and _hamming(rows[pid]["dhash"], rows[head]["dhash"]) <= max_hash
                    and float(desc[pid] @ desc[head]) >= min_cosine
                )
                if not same:
                    bursts.append(current)
                    current = []
            current.append(pid)
        if current:
            bursts.append(current)
    bursts.sort(key=lambda b: times[b[0]])
    for n, burst in enumerate(bursts, 1):
        for pid in burst:
            burst_of[pid] = n
    # Moments: merge bursts across cameras when their spans overlap (+-3 s) and they look alike.
    spans = [(min(times[p] for p in b), max(times[p] for p in b), b) for b in bursts]
    moment_of: dict[int, int] = {}
    moment = 0
    open_moments: list[tuple[float, list[int], np.ndarray]] = []
    for start, end, b in spans:
        centre = np.mean([desc[p] for p in b], axis=0)
        joined = None
        for idx, (m_end, members, m_centre) in enumerate(open_moments):
            if start - m_end <= 3 and float(centre @ m_centre) / (
                    np.linalg.norm(centre) * np.linalg.norm(m_centre) + 1e-6) >= cat.engine.match_cosine:
                joined = idx
                break
        if joined is None:
            moment += 1
            open_moments.append((end, [moment], centre))
            for p in b:
                moment_of[p] = moment
        else:
            m_end, members, m_centre = open_moments[joined]
            open_moments[joined] = (max(m_end, end), members, (m_centre + centre) / 2)
            for p in b:
                moment_of[p] = members[0]
        open_moments = [m for m in open_moments if start - m[0] <= 10]
    cat.many("UPDATE photos SET burst=?, moment=? WHERE id=?",
             [(burst_of[p], moment_of[p], p) for p in rows])
