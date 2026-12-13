"""Final Selection and per-tab visibility for the local catalog."""

from __future__ import annotations

import heapq
import json
import re
from collections import Counter, defaultdict
from pathlib import PurePosixPath
from sqlite3 import Row
from typing import TYPE_CHECKING

import numpy as np

from cull.quality import ActionChanges

if TYPE_CHECKING:
    from cull.catalog import Catalog

REVIEW_BUCKETS = frozenset({
    "ai_pick", "needs_review", "duplicate", "blurred", "closed_eyes", "mid_speech",
    "exposure", "overexposure", "underexposure", "my_pick", "my_reject", "undecided",
    "no_subject", "framing",
})
# Review flags that keep a photo out of the automatic Final Selection ("framing" only lowers its rank).
DEFECTS = ("blurred", "closed_eyes", "mid_speech", "exposure", "overexposure", "underexposure", "duplicate",
           "no_subject")
# Cull criteria the photographer can switch off per event (Analysis settings). Defaults: all on.
CRITERIA = {
    "framing": True,  # flag tilted horizons and faces cut by the frame edge
    "no_subject": True,  # flag blank and accidental frames
    "cover_people": True,  # automatic picks include every recurring person
    "shot_mix": True,  # automatic picks mix portraits, groups, candids, details and wide shots
}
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
    ("portraits", r"(?:couple |bridal |bride |groom |family )?(?:portraits?|potraits?|potrats?)"),
    ("stage", r"stage|reception"),
    ("ceremony", r"ceremony"),
)
FUNCTION_WEIGHT = {"jaimala": 0.85, "baraat": 0.75, "stage": 0.55, "portraits": 0.55}
ACTION_FUNCTIONS = frozenset({"jaimala", "baraat", "haldi", "lagun", "mandir", "mehendi", "pheras", "stage", "ceremony"})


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


def criteria(cat: Catalog) -> dict[str, bool]:
    saved = cat.get("criteria") or {}
    return {key: bool(saved.get(key, default)) for key, default in CRITERIA.items()}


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
    fields = "p.id, p.rel, p.burst, p.moment, p.captured, p.camera, p.dhash, p.descriptor, p.chapter, p.shot, p.buckets"
    manual = [dict(row) for row in cat.q(f"""
        SELECT {fields}, d.scene FROM photos p LEFT JOIN deep d ON d.photo_id = p.id
        WHERE {READY} AND p.label = 'pick'
    """)]
    remaining = maximum - len(manual)
    cat.x("DELETE FROM final_members WHERE omitted = 0")
    cat.x("UPDATE photos SET pick_tags = NULL WHERE pick_tags IS NOT NULL")
    if remaining <= 0:
        return
    defects = ", ".join(f"'{flag}'" for flag in DEFECTS)
    eligible = [dict(row) for row in cat.q(f"""SELECT {fields}, d.scene, p.score, p.ai_label,
        (SELECT COUNT(*) FROM faces f WHERE f.photo_id = p.id) AS faces
        FROM photos p LEFT JOIN deep d ON d.photo_id = p.id WHERE {READY} AND p.label IS NULL
        AND (p.ai_label = 'pick' OR (p.ai_label = 'review' AND NOT EXISTS (
            SELECT 1 FROM json_each(p.buckets) WHERE value IN ({defects})
        ))) AND NOT EXISTS (
            SELECT 1 FROM final_members m WHERE m.photo_id = p.id AND m.omitted = 1
        ) ORDER BY p.rel, p.id""")]
    functions = wedding_functions(cat, manual + eligible)
    vips: dict[int, set[int]] = defaultdict(set)
    for face in cat.q("""SELECT DISTINCT f.photo_id, f.person_id FROM faces f
                         JOIN people pe ON pe.id = f.person_id WHERE pe.vip = 1"""):
        vips[face["photo_id"]].add(face["person_id"])
    for row in eligible:
        row["value"] = ((row["score"] or 0) + (0.3 if row["ai_label"] == "pick" else 0)
                        + FUNCTION_WEIGHT.get(functions[row["id"]], 0)
                        + 0.45 * min(2, len(vips[row["id"]])))
    eligible.sort(key=lambda row: -row["value"])
    actions = ActionChanges(cat)
    bursts: dict[tuple, list[int]] = defaultdict(list)
    moments: dict[tuple, list[int]] = defaultdict(list)
    offsets = {row["camera"]: row["offset"] or 0 for row in cat.q("SELECT camera, offset FROM cameras")}
    window = 45
    nearby: dict[tuple, list[tuple[int, float, int, np.ndarray]]] = defaultdict(list)

    def remember(row: dict, signature: tuple[float, int, np.ndarray] | None) -> None:
        function = functions[row["id"]]
        if row["burst"] is not None:
            bursts[function, row["burst"]].append(row["id"])
        if row["moment"] is not None:
            moments[function, row["moment"]].append(row["id"])
        if signature is not None:
            nearby[function, int(signature[0] // window)].append((row["id"], *signature))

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
        grouped = set(bursts.get((function, row["burst"]), ())) | set(moments.get((function, row["moment"]), ()))
        if any(function not in ACTION_FUNCTIONS or not actions.changed(row["id"], other) for other in grouped):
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
                   and (function not in ACTION_FUNCTIONS or not actions.changed(row["id"], other_id))
                   for bucket in range(slot - 1, slot + 2)
                   for other_id, time, other_hash, other in nearby.get((function, bucket), ())):
                continue
        remember(row, signature)
        picks.append(row)
    chosen = album(cat, picks, manual, remaining, functions)
    cat.db.executemany("INSERT INTO final_members(photo_id, omitted) VALUES(?, 0)",
                       [(row["id"],) for row, _ in chosen])
    cat.db.executemany("UPDATE photos SET pick_tags = ? WHERE id = ?",
                       [(json.dumps(tags), row["id"]) for row, tags in chosen])


# Album coverage. Gains are added to a photo's quality value the first time it covers something;
# the greedy pick takes the best quality-plus-coverage photo, minus its similarity to photos already
# chosen in the same chapter (maximal marginal relevance). Function and chapter gains are large so
# every function and chapter is represented before the strongest chapters get a second photo.
COVER = {"function": 3.0, "chapter": 2.5, "vip": 2.0, "key_person": 1.2, "person": 0.5, "group": 1.0,
         "shot": 0.35, "segment": 0.3}
SEGMENT = 10 * 60  # seconds: each 10-minute stretch of a chapter is worth one photo
REPEAT = 4.0  # penalty per unit of descriptor similarity above 0.6 to a photo already in the chapter
KEY_PEOPLE = 2  # without VIP marks, the two most photographed people are taken to be the couple
RECURRING = 3  # a face cluster in at least this many photos is someone the album should show
SHOT_TEXT = {"portrait": "a portrait", "group": "a group shot", "candid": "a candid",
             "detail": "a detail shot", "wide": "a wide shot"}
PROTECTED_SHOTS = {
    "low_key_portrait": ("low-key portrait", 2.5),
    "ritual_detail": ("ritual detail", 2.5),
    "ritual_action": ("distinct ritual action", 1.4),
}


def album(cat: Catalog, ranked: list[dict], manual: list[dict], remaining: int,
          functions: dict[int, str | None]) -> list[tuple[dict, list[str]]]:
    """Choose up to `remaining` photos that cover the event: every function, chapter and part of the
    day, every recurring person (the couple most), a mix of shot types, and no near-repeats.

    Returns (row, reason tags) in the order chosen. `ranked` rows carry `value` (quality)."""
    if remaining <= 0 or not ranked:
        return []
    rules = criteria(cat)
    source_sizes = Counter(PurePosixPath(row["rel"]).parent for row in cat.q(f"SELECT rel FROM photos p WHERE {READY}"))
    source_total = sum(source_sizes.values())
    folder_targets = {name: (remaining + len(manual)) * count / source_total
                      for name, count in source_sizes.items() if count >= 5}
    source_picks: Counter = Counter()
    protected_picks: Counter = Counter()
    row_folders = {row["id"]: PurePosixPath(row["rel"]).parent for row in ranked + manual}
    protected_of = {row["id"]: tuple(flag for flag in json.loads(row.get("buckets") or "[]")
                                    if flag in PROTECTED_SHOTS) for row in ranked + manual}
    offsets = {row["camera"]: row["offset"] or 0 for row in cat.q("SELECT camera, offset FROM cameras")}
    chapters = {row["id"]: dict(row) for row in cat.q("SELECT id, name, start FROM chapters")}
    people_of: dict[int, set[int]] = defaultdict(set)
    for face in cat.q("SELECT DISTINCT photo_id, person_id FROM faces WHERE person_id IS NOT NULL"):
        people_of[face["photo_id"]].add(face["person_id"])
    people = {row["id"]: dict(row) for row in cat.q("""
        SELECT pe.id, pe.name, pe.vip, COUNT(DISTINCT f.photo_id) AS photos
        FROM people pe JOIN faces f ON f.person_id = pe.id GROUP BY pe.id""")}
    weight: dict[int, tuple[float, str]] = {}
    vips = [pid for pid, person in people.items() if person["vip"]]
    for pid in vips:
        weight[pid] = (COVER["vip"], "VIP")
    if rules["cover_people"]:
        if not vips:
            for pid in sorted(people, key=lambda pid: -people[pid]["photos"])[:KEY_PEOPLE]:
                if people[pid]["photos"] >= RECURRING:
                    weight[pid] = (COVER["key_person"], "main person")
        for pid, person in people.items():
            if pid not in weight and person["photos"] >= RECURRING:
                weight[pid] = (COVER["person"], "person")

    def shot(row: dict) -> str | None:
        return row.get("shot") or ("group" if (row.get("faces") or 0) >= 3 else None)

    def segment(row: dict) -> tuple | None:
        if not row.get("captured") or row.get("chapter") not in chapters:
            return None
        start = chapters[row["chapter"]]["start"] or 0
        return row["chapter"], int(max(0.0, row["captured"] + offsets.get(row["camera"], 0) - start) // SEGMENT)

    def vector(row: dict) -> np.ndarray | None:
        return np.frombuffer(row["descriptor"], np.float16).astype(np.float32) if row.get("descriptor") else None

    covered_functions: set = set()
    covered_chapters: set = set()
    group_chapters: set = set()
    segments: set = set()
    shots: Counter = Counter()
    seen_people: Counter = Counter()
    chosen_vectors: dict[object, list[np.ndarray]] = defaultdict(list)

    def take(row: dict) -> None:
        source_picks[row_folders[row["id"]]] += 1
        protected_picks.update(protected_of[row["id"]])
        covered_functions.add(functions.get(row["id"]))
        covered_chapters.add(row.get("chapter"))
        if shot(row) == "group":
            group_chapters.add(row.get("chapter"))
        if (where := segment(row)) is not None:
            segments.add(where)
        shots[row.get("chapter"), shot(row)] += 1
        seen_people.update(people_of.get(row["id"], ()))
        if (vec := vector(row)) is not None:
            chosen_vectors[row.get("chapter")].append(vec)

    for row in manual:
        take(row)

    def gain(row: dict) -> tuple[float, list[str]]:
        value, tags = row["value"], []
        source = row_folders[row["id"]]
        if target := folder_targets.get(source):
            # A diminishing bonus keeps smaller folders represented without enforcing quotas.
            value += 2.0 * max(0, 1 - source_picks[source] / target)
        for flag in protected_of[row["id"]]:
            label, bonus = PROTECTED_SHOTS[flag]
            value += bonus / (1 + protected_picks[flag])
            tags.append(label)
        function = functions.get(row["id"])
        chapter = row.get("chapter")
        if function and function not in covered_functions:
            value += COVER["function"]
            tags.append(f"covers {function.title()}")
        if chapter is not None and chapter not in covered_chapters:
            value += COVER["chapter"]
            tags.append(f"first from {chapters.get(chapter, {}).get('name') or 'its chapter'}")
        kind = shot(row)
        if kind == "group" and chapter not in group_chapters:
            value += COVER["group"]
            tags.append("group shot")
        if rules["shot_mix"] and kind and kind != "group":
            count = shots[chapter, kind]
            value += COVER["shot"] / (1 + 2 * count)
            if not count:
                tags.append(f"adds {SHOT_TEXT[kind]}")
        if (where := segment(row)) is not None and where not in segments:
            value += COVER["segment"]
            tags.append("covers a new part of the day")
        for person in people_of.get(row["id"], ()):
            if person not in weight:
                continue
            amount, role = weight[person]
            name = people[person]["name"]
            if not seen_people[person]:
                value += amount
                tags.append(f"first photo of {name}" if name else
                            "first photo of a VIP" if role == "VIP" else
                            "first photo of a main person" if role == "main person" else
                            "first photo of a recurring face")
            elif role != "person":
                value += 0.1 * amount  # the couple and VIPs belong in many photos, with less each time
        if (vec := vector(row)) is not None and chosen_vectors.get(chapter):
            similarity = float(np.max(np.stack(chosen_vectors[chapter]) @ vec))
            value -= REPEAT * max(0.0, similarity - 0.6)
        if not tags:
            tags.append("best of its burst" if row.get("ai_label") == "pick" else "strong frame")
        return value, tags

    heap = [(-gain(row)[0], index, 0) for index, row in enumerate(ranked)]
    heapq.heapify(heap)
    chosen: list[tuple[dict, list[str]]] = []
    while heap and len(chosen) < remaining:
        _, index, stamp = heapq.heappop(heap)
        row = ranked[index]
        if stamp != len(chosen):  # lazy greedy: gains only shrink, so refresh and retry
            heapq.heappush(heap, (-gain(row)[0], index, len(chosen)))
            continue
        chosen.append((row, gain(row)[1]))
        take(row)
    return chosen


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
