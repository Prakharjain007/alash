"""Human-reviewed must-have shots and recovery candidates from the full catalog."""

import json
from pathlib import Path

from cull import exporter, final_selection, ingest

TEMPLATE = [
    ("Jaimala · lift", "jaimala"), ("Jaimala · placement", "jaimala"),
    ("Jaimala · family reactions", "jaimala"), ("Jaimala · alternate angle", "jaimala"),
    ("Bride and parents", "portraits"), ("Groom and parents", "portraits"),
    ("Couple portrait", "portraits"), ("Haldi", "haldi"), ("Mehendi", "mehendi"),
    ("Mandir", "mandir"), ("Lagun", "lagun"),
]


def review(cat, items, delivery):
    rows = [dict(row) for row in cat.q(
        """SELECT p.id, p.rel, p.raw_rel, p.chapter, p.error, p.label, p.burst, p.score, p.buckets, deep.scene
           FROM photos p LEFT JOIN deep ON deep.photo_id=p.id WHERE p.analysed>0""")]
    functions = final_selection.wedding_functions(cat, rows)
    ready = {row["id"]: row for row in rows if not row["error"]}
    final = {row["id"] for row in final_selection.selected_rows(cat)}
    people = {}
    for row in cat.q("SELECT photo_id, person_id FROM faces WHERE person_id IS NOT NULL"):
        people.setdefault(row["photo_id"], set()).add(row["person_id"])
    evidence = cat.get("shot_evidence", {})
    manifest = {item["id"]: item for item in cat.get("gallery_export", {}).get("manifest", [])}
    verified = cat.get("verified_original_copies", {})
    edits = exporter.photo_recipes(cat)
    output = []
    for item in items:
        confirmed = ready.get(evidence.get(item["id"]))
        candidates = []
        if confirmed is None or confirmed["id"] not in final:
            eligible = [row for row in ready.values() if
                        (not item["function"] or functions[row["id"]] == item["function"]) and
                        (not item["people"] or set(item["people"]) <= people.get(row["id"], set()))]
            moments = set()
            for row in sorted(eligible, key=lambda row: (row["id"] in final, -(row["score"] or 0), row["id"])):
                group = (("burst", row["burst"]) if row["burst"] else ("photo", row["id"]))
                if group in moments:
                    continue
                moments.add(group)
                flags = json.loads(row["buckets"] or "[]")
                reasons = []
                if item["function"]:
                    reasons.append(f"Matches the {item['function']} function")
                if item["people"]:
                    reasons.append("Contains every selected person")
                if row["label"] == "reject":
                    reasons.append("Manually rejected")
                elif row["id"] not in final:
                    reasons.append("Outside Final Selection")
                if flags:
                    reasons.append(", ".join(flag.replace("_", " ") for flag in flags))
                candidates.append({"id": row["id"], "file": row["rel"], "reasons": reasons,
                                   "selected": row["id"] in final})
                if len(candidates) == 3:
                    break
        proof = None
        if confirmed:
            pid, rel = confirmed["id"], confirmed["rel"]
            origin = cat.folder.resolve()
            original = (origin / rel).resolve()
            exported = manifest.get(pid)
            stale = bool(exported and exported.get("recipe_digest")
                         and exported["recipe_digest"] != exporter.recipe_digest(edits.get(pid)))
            proof = {"id": pid, "file": rel, "selected": pid in final,
                     "original_available": original.is_relative_to(origin) and original.is_file(),
                     "verified_backup": bool(verified.get(rel) and
                                             (not confirmed["raw_rel"] or verified.get(confirmed["raw_rel"]))),
                     "saved_edit": pid in edits,
                     "exported": bool(exported and Path(exported["path"]).is_file()),
                     "delivery": "New edits need export" if stale else delivery.get(str(pid), "unverified")}
        status = "Confirmed" if proof and proof["selected"] else "Needs review" if proof or candidates else "No matching frame found"
        output.append(item | {"status": status, "proof": proof, "candidates": candidates})
    return output


def remember_mirrors(cat, primary, backup):
    local = ingest.read_manifest(primary)
    other = ingest.read_manifest(backup)
    existing = cat.get("verified_original_copies", {})
    for name, record in local.items():
        if name in other and record == other[name]:
            relative = (primary / name).relative_to(cat.folder).as_posix()
            existing[relative] = record["blake2b"]
    cat.put("verified_original_copies", existing)
