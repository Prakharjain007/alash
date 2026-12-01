"""Chapters and the wedding story (highlights).

Chapters are cut where the shooting pauses (a gap of 25 minutes or more) and can be named by the
photographer; a name they give always wins over an automatic label. Highlights pick N photos across
chapters: strongest first (picks, stars, VIPs), never two from the same moment, and spread across
chapters in proportion to how much was shot there.
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from cull.catalog import Catalog
from cull.timeline import corrected_times

GAP = 25 * 60


def chapters(cat: Catalog) -> list[dict]:
    times = corrected_times(cat)
    if not times:
        return []
    old = [dict(r) for r in cat.q("SELECT * FROM chapters ORDER BY start")]
    ordered = sorted(times, key=times.get)  # type: ignore[arg-type]
    spans: list[list[int]] = [[ordered[0]]]
    for prev, pid in zip(ordered, ordered[1:]):
        if times[pid] - times[prev] >= GAP:
            spans.append([])
        spans[-1].append(pid)
    with cat.lock:
        cat.db.execute("BEGIN")
        cat.db.execute("DELETE FROM chapters")
        for n, span in enumerate(spans, 1):
            start, end = times[span[0]], times[span[-1]]
            # Keep a name the photographer gave to a chapter that overlaps this one.
            named = next((c for c in old if c["user_named"] and c["start"] <= end and c["end"] >= start), None)
            cid = cat.db.execute(
                "INSERT INTO chapters(name, start, end, label, user_named) VALUES(?,?,?,?,?)",
                (named["name"] if named else f"Part {n}", start, end, None, 1 if named else 0),
            ).lastrowid
            cat.db.executemany("UPDATE photos SET chapter=? WHERE id=?", [(cid, p) for p in span])
        cat.db.execute("COMMIT")
    return [dict(r) for r in cat.q("SELECT * FROM chapters ORDER BY start")]


def highlights(cat: Catalog, count: int) -> list[int]:
    """`count` photos in true time order, diverse, favouring picks, stars and VIPs."""
    times = corrected_times(cat)
    rows = [dict(r) for r in cat.q(
        """SELECT p.id, p.score, p.label, p.ai_label, p.rating, p.chapter, p.moment, p.descriptor,
           (SELECT COUNT(*) FROM faces f JOIN people pe ON pe.id = f.person_id
            WHERE f.photo_id = p.id AND pe.vip = 1) AS vips
           FROM photos p WHERE p.error IS NULL AND p.analysed > 0
           AND COALESCE(p.label, '') != 'reject' AND (p.label = 'pick' OR p.ai_label IN ('pick', 'review'))""")]
    if not rows:
        return []
    for r in rows:
        r["value"] = (r["score"] or 0) + (1.5 if r["label"] == "pick" else 0) + 0.4 * (r["rating"] or 0) + 0.8 * min(2, r["vips"])
        r["vec"] = np.frombuffer(r["descriptor"], np.float16).astype(np.float32)
    by_chapter: dict[int, list[dict]] = defaultdict(list)
    for r in rows:
        by_chapter[r["chapter"] or 0].append(r)
    total = len(rows)
    quota = {c: max(1, round(count * len(items) / total)) for c, items in by_chapter.items()}
    while sum(quota.values()) > count:  # trim the biggest chapters first
        biggest = max(quota, key=lambda c: (quota[c], len(by_chapter[c])))
        if quota[biggest] <= 1:
            break
        quota[biggest] -= 1
    chosen: list[dict] = []
    for c, items in by_chapter.items():
        picked: list[dict] = []
        used_moments: set[int] = set()
        candidates = sorted(items, key=lambda r: -r["value"])
        while len(picked) < quota[c] and candidates:
            best, best_gain = None, -1e9
            for r in candidates[:200]:
                if r["moment"] in used_moments:
                    continue
                similarity = max((float(r["vec"] @ s["vec"]) for s in picked), default=0.0)
                gain = r["value"] - 2.0 * max(0.0, similarity - 0.6)  # maximal marginal relevance
                if gain > best_gain:
                    best, best_gain = r, gain
            if best is None:
                break
            picked.append(best)
            used_moments.add(best["moment"])
            candidates.remove(best)
        chosen += picked
    chosen.sort(key=lambda r: times.get(r["id"], 0))
    return [r["id"] for r in chosen[:count]]
