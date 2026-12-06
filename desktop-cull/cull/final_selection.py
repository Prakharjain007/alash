"""Final Selection and per-tab visibility for the local catalog."""

from __future__ import annotations

import re
from collections import defaultdict
from sqlite3 import Row
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from cull.catalog import Catalog

REVIEW_BUCKETS = frozenset({
    "ai_pick", "needs_review", "duplicate", "blurred", "closed_eyes", "mid_speech",
    "exposure", "overexposure", "underexposure", "my_pick", "my_reject", "undecided",
})
READY = "p.error IS NULL AND p.analysed > 0"
SELECTED = """(p.label = 'pick' OR (p.label IS NULL AND EXISTS (
    SELECT 1 FROM final_members m WHERE m.photo_id = p.id AND m.omitted = 0
)))"""
LIMIT_ERROR = "Final Selection is full. Remove a photo or raise the limit first."


FUNCTIONS = (
    ("jaimala", r"jai[ -]?mala|var[ -]?mala|garland exchange"),
    ("baraat", r"baraat|barat|baarat"),
    ("mehendi", r"me+h[ae]n?di|mehndi|henna"),
    ("haldi", r"haldi|turmeric"),
    ("mandir", r"mandir|temple"),
    ("lagun", r"a[ -]?lagun|lagun|lagan|sagai|tilak"),
    ("pheras", r"pheras?|saptapadi"),
    ("sangeet", r"sangeet"),
    ("portraits", r"(?:couple |bridal |bride |groom |family )?portraits?"),
    ("stage", r"stage|reception"),
    ("ceremony", r"ceremony"),
)
FUNCTION_WEIGHT = {"jaimala": 0.85, "baraat": 0.75, "stage": 0.55, "portraits": 0.55}


def wedding_function(text: str) -> str | None:
    text = text.replace("_", " ").lower()
    for name, pattern in FUNCTIONS:
        if re.search(r"\b(?:" + pattern + r")\b", text):
            return name
    return None


def wedding_functions(cat: Catalog, rows: list[dict]) -> dict[int, str | None]:
    chapters = {row["id"]: dict(row) for row in cat.q("SELECT id, name, label, user_named FROM chapters")}
    models = [None] * len(rows)
    if cat.engine.deep and any(row.get("scene") for row in rows):
        from cull.deep import scene_categories

        models = scene_categories([row.get("scene") for row in rows])
    categories = {}
    for row, model in zip(rows, models):
        chapter = chapters.get(row.get("chapter"), {})
        named = wedding_function(chapter.get("name") or "") if chapter.get("user_named") else None
        categories[row["id"]] = (named or wedding_function(row["rel"])
                                  or wedding_function(model or "")
                                  or wedding_function(chapter.get("label") or "")
                                  or wedding_function(chapter.get("name") or ""))
    return categories


def limit(cat: Catalog) -> int | None:
    return cat.get("final_limit")


def selected_rows(cat: Catalog) -> list[Row]:
    with cat.lock:
        return cat.q(f"SELECT p.* FROM photos p WHERE {READY} AND {SELECTED} ORDER BY captured, rel")


def ensure_capacity(cat: Catalog, changes: dict[int, tuple[str | None, int | None]]) -> None:
    """Check proposed user decisions inside the catalog's write transaction."""
    maximum = limit(cat)
    if maximum is None:
        return
    selected = {r["id"] for r in cat.q(f"SELECT p.id FROM photos p WHERE {SELECTED}")}
    for pid, (label, omitted) in changes.items():
        if label == "pick" or (label is None and omitted == 0):
            selected.add(pid)
        else:
            selected.discard(pid)
    if len(selected) > maximum:
        raise ValueError(LIMIT_ERROR)


def _populate(cat: Catalog, maximum: int) -> None:
    fields = "p.id, p.rel, p.burst, p.moment, p.captured, p.camera, p.dhash, p.descriptor, p.chapter"
    manual = [dict(row) for row in cat.q(f"""
        SELECT {fields}, d.scene FROM photos p LEFT JOIN deep d ON d.photo_id = p.id
        WHERE {READY} AND p.label = 'pick'
    """)]
    remaining = maximum - len(manual)
    cat.x("DELETE FROM final_members WHERE omitted = 0")
    if remaining <= 0:
        return
    eligible = [dict(row) for row in cat.q(f"""SELECT {fields}, d.scene, p.score, p.ai_label,
        (SELECT COUNT(*) FROM faces f WHERE f.photo_id = p.id) AS faces
        FROM photos p LEFT JOIN deep d ON d.photo_id = p.id WHERE {READY} AND p.label IS NULL
        AND (p.ai_label = 'pick' OR (p.ai_label = 'review' AND NOT EXISTS (
            SELECT 1 FROM json_each(p.buckets) WHERE value IN
                ('blurred', 'closed_eyes', 'mid_speech', 'exposure', 'overexposure', 'underexposure', 'duplicate')
        ))) AND NOT EXISTS (
            SELECT 1 FROM final_members m WHERE m.photo_id = p.id AND m.omitted = 1
        ) ORDER BY p.rel, p.id""")]
    functions = wedding_functions(cat, manual + eligible)
    vips: dict[int, set[int]] = defaultdict(set)
    for face in cat.q("""SELECT DISTINCT f.photo_id, f.person_id FROM faces f
                         JOIN people pe ON pe.id = f.person_id WHERE pe.vip = 1"""):
        vips[face["photo_id"]].add(face["person_id"])
    eligible.sort(key=lambda row: -(
        (row["score"] or 0) + (0.3 if row["ai_label"] == "pick" else 0)
        + FUNCTION_WEIGHT.get(functions[row["id"]], 0)
        + 0.45 * min(2, len(vips[row["id"]]))
    ))
    bursts: set[tuple] = set()
    moments: set[tuple] = set()
    offsets = {row["camera"]: row["offset"] or 0 for row in cat.q("SELECT camera, offset FROM cameras")}
    window = 45
    nearby: dict[tuple, list[tuple[float, int, np.ndarray]]] = defaultdict(list)

    def remember(row: dict, signature: tuple[float, int, np.ndarray] | None) -> None:
        function = functions[row["id"]]
        if row["burst"] is not None:
            bursts.add((function, row["burst"]))
        if row["moment"] is not None:
            moments.add((function, row["moment"]))
        if signature is not None:
            nearby[function, int(signature[0] // window)].append(signature)

    def signature_for(row: dict) -> tuple[float, int, np.ndarray] | None:
        if not row["captured"] or not row["dhash"] or not row["descriptor"]:
            return None
        taken = row["captured"] + offsets.get(row["camera"], 0)
        pixels = int(row["dhash"], 16)
        descriptor = np.frombuffer(row["descriptor"], np.float16).astype(np.float32)
        return taken, pixels, descriptor

    for row in manual:
        remember(row, signature_for(row))
    picks = []
    for row in eligible:
        function = functions[row["id"]]
        if (function, row["burst"]) in bursts or (function, row["moment"]) in moments:
            continue
        signature = signature_for(row)
        # Portrait sequences can span multiple timeline groups. Match only nearby frames
        # with both a similar perceptual hash and a highly similar visual descriptor.
        if signature is not None:
            taken, pixels, descriptor = signature
            slot = int(taken // window)
            if any(abs(taken - time) <= window and descriptor.shape == other.shape
                   and ((abs(taken - time) <= 20 and (pixels ^ other_hash).bit_count() <= 14
                         and float(descriptor @ other) >= 0.94)
                        or ((pixels ^ other_hash).bit_count() <= 18 and float(descriptor @ other) >= 0.97))
                   for bucket in range(slot - 1, slot + 2)
                   for time, other_hash, other in nearby.get((function, bucket), ())):
                continue
        remember(row, signature)
        picks.append(row)
    if len(picks) > remaining:
        picks = _cover_event(cat, picks, manual, remaining, functions, vips)
    cat.db.executemany("INSERT INTO final_members(photo_id, omitted) VALUES(?, 0)",
                       [(row["id"],) for row in picks])


def _cover_event(cat: Catalog, ranked: list[dict], manual: list[dict], remaining: int,
                 functions: dict[int, str | None], vip_by_photo: dict[int, set[int]]) -> list[dict]:
    """Reserve representatives for chapters and identifiable scenes, then fill by quality."""
    coverage: dict[int, dict] = {}
    covered_functions = {functions[row["id"]] for row in manual}
    for row in ranked:
        function = functions[row["id"]]
        if function and function not in covered_functions:
            coverage[row["id"]] = row
            covered_functions.add(function)
    covered_chapters = {row["chapter"] for row in manual + list(coverage.values())}
    for row in ranked:
        chapter = row["chapter"]
        if chapter is not None and chapter not in covered_chapters:
            coverage[row["id"]] = row
            covered_chapters.add(chapter)
    group_chapters = {row["chapter"] for row in cat.q("""
        SELECT DISTINCT p.chapter FROM photos p JOIN faces f ON f.photo_id = p.id
        WHERE p.label = 'pick' AND p.error IS NULL AND p.analysed > 0
        GROUP BY p.id HAVING COUNT(*) >= 3
    """)}
    for row in ranked:
        if row["faces"] >= 3 and row["chapter"] not in group_chapters:
            coverage[row["id"]] = row
            group_chapters.add(row["chapter"])

    covered_people: set[int] = set()
    for row in manual + list(coverage.values()):
        covered_people.update(vip_by_photo.get(row["id"], ()))
    for row in ranked:
        important = vip_by_photo.get(row["id"], set())
        if important - covered_people:
            coverage[row["id"]] = row
            covered_people.update(important)

    return (list(coverage.values()) + [row for row in ranked if row["id"] not in coverage])[:remaining]


def upgrade(cat: Catalog) -> None:
    """Apply duplicate filtering once to previously populated selections."""
    with cat.lock, cat.db:
        cat.db.execute("BEGIN IMMEDIATE")
        maximum = limit(cat)
        if maximum is None or cat.get("final_dedup_v1", False):
            return
        if not cat.get("final_pending", False):
            _populate(cat, maximum)
        cat.put("final_dedup_v1", True)


def configure(cat: Catalog, maximum: int, regenerate: bool, *, people_first: bool = False) -> None:
    with cat.lock, cat.db:
        cat.db.execute("BEGIN IMMEDIATE")
        old = limit(cat)
        count = cat.q("SELECT COUNT(*) AS n FROM photos WHERE label = 'pick'")[0]["n"]
        if count > maximum:
            raise ValueError(f"Keep the limit at {count} or higher, or remove some manually selected photos.")
        snapshot = [tuple(row) for row in cat.q("SELECT photo_id, omitted FROM final_members")]
        pending = bool(cat.get("final_pending", False))
        deferred = bool(cat.get("final_people_first", False))
        cat.put("final_limit", maximum)
        if regenerate or old is None:
            cat.put("final_dedup_v1", True)
            outstanding = cat.q(
                "SELECT 1 FROM photos WHERE error IS NULL AND (analysed = 0 OR score IS NULL) LIMIT 1"
            )
            scored = not outstanding and bool(cat.q(f"SELECT 1 FROM photos p WHERE {READY} LIMIT 1"))
            cat.put("final_people_first", people_first)
            cat.put("final_pending", not scored or people_first)
            if scored and not people_first:
                _populate(cat, maximum)
        elif old != maximum:
            if len(cat.q(f"SELECT p.id FROM photos p WHERE {SELECTED}")) > maximum:
                _populate(cat, maximum)
        cat.record("final_configure", {"limit": old, "pending": pending, "people_first": deferred, "members": snapshot})


def populate(cat: Catalog) -> None:
    """Fill an initial selection after scoring, without changing a selection on a later rescan."""
    with cat.lock, cat.db:
        cat.db.execute("BEGIN IMMEDIATE")
        maximum = limit(cat)
        if (maximum is not None and cat.get("final_pending", False) and not cat.get("final_people_first", False)
                and cat.q(f"SELECT 1 FROM photos p WHERE {READY} LIMIT 1")):
            _populate(cat, maximum)
            cat.put("final_pending", False)


def hide(cat: Catalog, pid: int, bucket: str) -> None:
    with cat.lock, cat.db:
        cat.db.execute("BEGIN IMMEDIATE")
        if not cat.q("SELECT id FROM photos WHERE id = ?", (pid,)):
            raise LookupError("Photo not found.")
        if cat.q("SELECT 1 FROM photo_category_hides WHERE photo_id = ? AND bucket = ?", (pid, bucket)):
            return
        cat.x("INSERT INTO photo_category_hides(photo_id, bucket) VALUES(?, ?)", (pid, bucket))
        cat.record("category_hide", {"photo_id": pid, "bucket": bucket})
