"""People: faces grouped into people on this computer. Names and VIP marks never leave it.

SFace embeddings (cosine) are clustered greedily against running centroids, then clusters whose
centroids are close are merged. Re-running keeps names and VIP marks: a new cluster inherits the
name of the old person most of its faces belonged to.
"""

from __future__ import annotations

from collections import Counter

import numpy as np

from cull.catalog import Catalog

SAME_PERSON = 0.42  # SFace cosine (classic engine; see cull/engines.py for the others)
MERGE = 0.55


def cluster(cat: Catalog) -> int:
    rows = cat.q("SELECT id, embedding, person_id FROM faces WHERE embedding IS NOT NULL ORDER BY size DESC")
    if not rows:
        return 0
    old_person = {r["id"]: r["person_id"] for r in rows}
    emb = np.stack([np.frombuffer(r["embedding"], np.float32) for r in rows])
    centroids: list[np.ndarray] = []
    members: list[list[int]] = []
    for i, e in enumerate(emb):
        if centroids:
            sims = np.stack(centroids) @ e
            j = int(sims.argmax())
            if sims[j] >= cat.engine.same_person:
                members[j].append(i)
                c = emb[members[j]].mean(axis=0)
                centroids[j] = c / (np.linalg.norm(c) + 1e-6)
                continue
        centroids.append(e.copy())
        members.append([i])
    # Merge clusters that ended up describing the same person.
    merged = True
    while merged and len(centroids) > 1:
        merged = False
        c = np.stack(centroids)
        sims = c @ c.T
        np.fill_diagonal(sims, -1)
        a, b = np.unravel_index(int(sims.argmax()), sims.shape)
        if sims[a, b] >= cat.engine.merge_people:
            members[a] += members[b]
            v = emb[members[a]].mean(axis=0)
            centroids[a] = v / (np.linalg.norm(v) + 1e-6)
            del centroids[b], members[b]
            merged = True
    previous = {r["id"]: dict(r) for r in cat.q("SELECT * FROM people")}
    with cat.lock:
        cat.db.execute("BEGIN")
        cat.db.execute("UPDATE faces SET person_id=NULL")
        cat.db.execute("DELETE FROM people")
        used: set[int] = set()
        for group in sorted(members, key=len, reverse=True):
            if len(group) < 2:
                continue  # a single face is not a person worth listing
            face_ids = [rows[i]["id"] for i in group]
            votes = Counter(old_person[f] for f in face_ids if old_person[f] in previous and old_person[f] not in used)
            inherit = previous[votes.most_common(1)[0][0]] if votes else None
            if inherit:
                used.add(inherit["id"])
            cover = face_ids[0]  # largest face (rows are ordered by size)
            pid = cat.db.execute(
                "INSERT INTO people(id, name, vip, cover_face, size) VALUES(?,?,?,?,?)",
                (inherit["id"] if inherit else None, inherit["name"] if inherit else None,
                 inherit["vip"] if inherit else 0, cover, len(face_ids)),
            ).lastrowid
            cat.db.executemany("UPDATE faces SET person_id=? WHERE id=?", [(pid, f) for f in face_ids])
        cat.db.execute("COMMIT")
    return int(cat.q("SELECT COUNT(*) AS n FROM people")[0]["n"])
