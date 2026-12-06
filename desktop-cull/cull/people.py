"""People: faces grouped into people on this computer. Names and VIP marks never leave it.

SFace embeddings (cosine) are clustered greedily against running centroids, then clusters whose
centroids are close are merged when their photos and labelled identities are compatible.
Named and VIP groups stay tied to their previous cover face.
"""

from __future__ import annotations

from collections import Counter

import numpy as np

from cull.catalog import Catalog

SAME_PERSON = 0.42  # SFace cosine (classic engine; see cull/engines.py for the others)
MERGE = 0.55


def cluster(cat: Catalog) -> int:
    rows = cat.q("""SELECT id, photo_id, embedding, person_id, size, confidence FROM faces
                    WHERE embedding IS NOT NULL ORDER BY COALESCE(confidence, 1) * size DESC, id""")
    if not rows:
        return 0
    old_person = {r["id"]: r["person_id"] for r in rows}
    emb = np.stack([np.frombuffer(r["embedding"], np.float32) for r in rows])
    centroids: list[np.ndarray] = []
    members: list[list[int]] = []
    photos: list[set[int]] = []
    previous = {r["id"]: dict(r) for r in cat.q("SELECT * FROM people")}
    protected = {person["cover_face"]: person["id"] for person in previous.values()
                 if person["name"] or person["vip"]}
    identities: list[set[int]] = []
    threshold = max(cat.engine.same_person, 0.54)

    def join(group: int, added: list[int]) -> None:
        members[group].extend(added)
        photos[group].update(rows[i]["photo_id"] for i in added)
        identities[group].update(protected[rows[i]["id"]] for i in added if rows[i]["id"] in protected)
        vector = emb[members[group]].mean(axis=0)
        centroids[group] = vector / (np.linalg.norm(vector) + 1e-6)

    for i, vector in enumerate(emb):
        photo = rows[i]["photo_id"]
        identity = protected.get(rows[i]["id"])
        minimum = threshold + (0.06 if (rows[i]["size"] or 0) < 65 else 0)
        if centroids:
            scores = np.stack(centroids) @ vector
            for group, seen in enumerate(photos):
                if photo in seen or (identity is not None and identities[group] - {identity}):
                    scores[group] = -1
            best = int(scores.argmax())
            next_best = np.partition(scores, -2)[-2] if len(scores) >= 2 else -1
            if scores[best] >= minimum and scores[best] - next_best >= 0.035:
                join(best, [i])
                continue
        centroids.append(vector.copy())
        members.append([i])
        photos.append({photo})
        identities.append({identity} if identity is not None else set())

    # Try the strongest candidate pairs first. Recheck both similarity and photo
    # overlap after each merge because the surviving centroid may have changed.
    merge_threshold = max(cat.engine.merge_people, 0.64)
    centers = np.stack(centroids)
    block_size = 256
    pairs = []
    for start in range(0, len(centroids), block_size):
        scores = centers[start:start + block_size] @ centers.T
        left, right = np.nonzero(scores >= merge_threshold)
        pairs.extend((float(scores[i, j]), i + start, j) for i, j in zip(left, right) if i + start < j)
    for _, a, b in sorted(pairs, reverse=True):
        if members[a] and members[b] and photos[a].isdisjoint(photos[b]) and len(identities[a] | identities[b]) <= 1 and centroids[a] @ centroids[b] >= merge_threshold:
            join(a, members[b])
            members[b] = []
    with cat.lock, cat.db:
        cat.db.execute("BEGIN IMMEDIATE")
        cat.db.execute("UPDATE faces SET person_id=NULL")
        cat.db.execute("DELETE FROM people")
        used: set[int] = set()
        next_id = max(previous, default=0) + 1
        for group in sorted(members, key=len, reverse=True):
            if len(group) < 2:
                continue  # a single face is not a person worth listing
            face_ids = [rows[i]["id"] for i in group]
            votes = Counter(old_person[f] for f in face_ids if old_person[f] in previous and old_person[f] not in used)
            # When a mixed cluster splits, retain a manual label on the group
            # containing the original cover face, rather than on the biggest split.
            inherit = next((previous[pid] for pid in votes if previous[pid]["cover_face"] in face_ids), None)
            if inherit is None:
                inherit = next((previous[pid] for pid, _ in votes.most_common()
                                if not previous[pid]["name"] and not previous[pid]["vip"]), None)
            if inherit:
                used.add(inherit["id"])
            pid = inherit["id"] if inherit else next_id
            if not inherit:
                next_id += 1
            cover = face_ids[0]  # largest face (rows are ordered by size)
            cat.db.execute(
                "INSERT INTO people(id, name, vip, cover_face, size) VALUES(?,?,?,?,?)",
                (pid, inherit["name"] if inherit else None,
                 inherit["vip"] if inherit else 0, cover, len(face_ids)),
            )
            cat.db.executemany("UPDATE faces SET person_id=? WHERE id=?", [(pid, f) for f in face_ids])
    return int(cat.q("SELECT COUNT(*) AS n FROM people")[0]["n"])
