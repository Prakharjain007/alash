"""Training data: selectable nested folders -> aligned face crops -> identity-aware splits.

Folder layout (any depth below the identity folder is fine):

    <root>/<person_A>/img1.jpg
    <root>/<person_A>/haldi/img2.jpg      <- nested folders are scanned too
    <root>/<person_B>/...

`identity_depth` = how many folder levels under the root name the person
(default 1 = first sub-folder). Several roots can be given; the same person
name in different roots is kept separate unless merge_names=True.

Preparation finds the "actual" face in each photo:
  - one face  -> use it
  - many faces (group photos) -> pick the face most similar to that person's
    centroid (built from their single-face photos); if no centroid exists,
    pick the largest frontal face
  - quality gates: minimum face size, blur, detector score
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import torch
from torch.utils.data import Dataset

from .augment import augment
from .detect import FaceDetector, align, blur_score, frontal_score, imread_any

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


# --------------------------------------------------------------------------- folder selection
def pick_folders_dialog() -> list[str]:
    """Simple Windows folder picker: choose folders one at a time, Cancel to finish."""
    import tkinter as tk
    from tkinter import filedialog, messagebox
    root = tk.Tk()
    root.withdraw()
    chosen = []
    while True:
        d = filedialog.askdirectory(title=f"Select a training folder ({len(chosen)} chosen) - Cancel when done")
        if not d:
            break
        chosen.append(d)
        if not messagebox.askyesno("Add more?", f"Added:\n{d}\n\nAdd another folder?"):
            break
    root.destroy()
    return chosen


def scan_folders(roots: list[str], identity_depth: int = 1, merge_names: bool = False) -> dict[str, list[str]]:
    """Return {identity: [image paths]} from nested folders."""
    ids: dict[str, list[str]] = defaultdict(list)
    for r in roots:
        root = Path(r)
        for p in root.rglob("*"):
            if p.suffix.lower() not in IMG_EXT or not p.is_file():
                continue
            parts = p.relative_to(root).parts
            if len(parts) <= identity_depth:   # image sits above identity level -> no label
                continue
            name = "/".join(parts[:identity_depth])
            key = name if merge_names else f"{root.name}::{name}"
            ids[key].append(str(p))
    return dict(ids)


# --------------------------------------------------------------------------- preparation
def _cache_name(path: str) -> str:
    st = Path(path).stat()
    return hashlib.sha1(f"{path}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:20]


def prepare(
    identities: dict[str, list[str]],
    cache_dir: str,
    detector_path: str,
    embedder=None,              # callable(list[crops]) -> np.ndarray normalised, used for group photos
    already_aligned: bool = False,
    min_face: int = 32,
    min_blur: float = 15.0,
    min_score: float = 0.7,
    centroid_thr: float = 0.35,
    log=print,
) -> list[dict]:
    """Detect + align every image; returns manifest rows {crop, identity, source, ...}."""
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    det = None if already_aligned else FaceDetector(detector_path, min_face=min_face)
    rows, pending_multi = [], []
    stats = defaultdict(int)

    def save(crop, ident, src, face=None, extra=""):
        sub = cache / hashlib.sha1(ident.encode()).hexdigest()[:12]
        sub.mkdir(exist_ok=True)
        out = sub / f"{_cache_name(src)}{extra}.jpg"
        if not out.exists():
            cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tofile(str(out))
        rows.append({"crop": str(out), "identity": ident, "source": src,
                     "face_size": face.size if face else 112, "blur": blur_score(crop),
                     "score": face.score if face else 1.0})

    total = sum(len(v) for v in identities.values())
    done = 0
    for ident, paths in identities.items():
        for src in paths:
            done += 1
            if done % 200 == 0:
                log(f"  prepared {done}/{total} images")
            img = imread_any(src)
            if img is None:
                stats["unreadable"] += 1
                continue
            if already_aligned:
                crop = cv2.resize(img, (112, 112)) if img.shape[:2] != (112, 112) else img
                save(crop, ident, src)
                continue
            faces = [f for f in det.detect(img) if f.score >= min_score]
            if not faces:
                stats["no_face"] += 1
                continue
            crops = [(f, align(img, f.landmarks)) for f in faces]
            crops = [(f, c) for f, c in crops if blur_score(c) >= min_blur]
            if not crops:
                stats["too_blurry"] += 1
                continue
            if len(crops) == 1:
                save(crops[0][1], ident, src, crops[0][0])
                stats["single_face"] += 1
            else:
                pending_multi.append((ident, src, crops))

    # group photos: choose the face that matches the person
    if pending_multi:
        centroids = {}
        if embedder is not None:
            by_id = defaultdict(list)
            for r in rows:
                by_id[r["identity"]].append(r["crop"])
            for ident, cps in by_id.items():
                ims = [imread_any(c) for c in cps[:50]]
                e = embedder([i for i in ims if i is not None])
                if len(e):
                    c = e.mean(0)
                    centroids[ident] = c / (np.linalg.norm(c) + 1e-9)
        for ident, src, crops in pending_multi:
            if ident in centroids:
                e = embedder([c for _, c in crops])
                sims = e @ centroids[ident]
                j = int(np.argmax(sims))
                if sims[j] >= centroid_thr:
                    save(crops[j][1], ident, src, crops[j][0])
                    stats["group_matched"] += 1
                else:
                    stats["group_no_match"] += 1
            else:
                f, c = max(crops, key=lambda fc: fc[0].size * (0.5 + frontal_score(fc[0].landmarks)))
                save(c, ident, src, f)
                stats["group_largest"] += 1

    log(f"  preparation stats: {dict(stats)}  -> {len(rows)} usable face crops")
    return rows


def write_manifest(rows: list[dict], path: str):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


# --------------------------------------------------------------------------- splitting
def split_identities(rows: list[dict], val: float = 0.1, test: float = 0.1, min_images: int = 2, seed: int = 42,
                     mode: str = "identity") -> dict[str, list[dict]]:
    """mode='identity': test people are never seen in training (honest open-set test, recommended).
    mode='images'  : every person appears in all splits (closed-set)."""
    by_id = defaultdict(list)
    for r in rows:
        by_id[r["identity"]].append(r)
    ids = sorted(i for i, v in by_id.items() if len(v) >= min_images)
    rng = random.Random(seed)
    out = {"train": [], "val": [], "test": []}
    if mode == "group":
        # hold out whole top-level folders (e.g. whole weddings): the most honest test
        def group_of(ident):
            g = ident.split("::", 1)[-1].split("/", 1)[0]
            return g.split("_E", 1)[0] if g.startswith("T") and "_E" in g else g  # T01_E002 -> T01 (whole client)
        # folders starting with "_" (e.g. _shared: people seen in several weddings) are always training-only
        groups = sorted({group_of(i) for i in ids if not group_of(i).startswith("_")})
        rng.shuffle(groups)
        n = len(groups)
        n_test = max(1, round(n * test))
        n_val = max(1, round(n * val)) if n >= 3 else 0
        gsplit = {g: "test" for g in groups[:n_test]}
        gsplit.update({g: "val" for g in groups[n_test:n_test + n_val]})
        for i in ids:
            out[gsplit.get(group_of(i), "train")].extend(by_id[i])
        return out
    if mode == "identity":
        rng.shuffle(ids)
        n = len(ids)
        n_test, n_val = max(1, int(n * test)), max(1, int(n * val))
        groups = {"test": ids[:n_test], "val": ids[n_test:n_test + n_val], "train": ids[n_test + n_val:]}
        for split, members in groups.items():
            for i in members:
                out[split].extend(by_id[i])
    else:
        for i in ids:
            items = by_id[i][:]
            rng.shuffle(items)
            k = len(items)
            nt, nv = max(1, round(k * test)), max(1, round(k * val)) if k >= 3 else 0
            out["test"].extend(items[:nt])
            out["val"].extend(items[nt:nt + nv])
            out["train"].extend(items[nt + nv:])
    return out


def save_split(split: dict, path: str):
    Path(path).write_text(json.dumps({k: [r["crop"] + "|" + r["identity"] for r in v] for k, v in split.items()}),
                          encoding="utf-8")


# --------------------------------------------------------------------------- datasets
def _to_tensor(img: np.ndarray) -> torch.Tensor:
    x = img[..., ::-1].astype(np.float32)
    x = (x - 127.5) / 127.5
    return torch.from_numpy(np.ascontiguousarray(x.transpose(2, 0, 1)))


def _train_views(img: np.ndarray, strength: float, with_clean: bool):
    """-> (augmented,) or (augmented, clean). The clean copy has the same flip but no damage, so the frozen
    teacher can say what this face *should* look like while the student sees the degraded version."""
    if not with_clean:
        return (_to_tensor(augment(img, strength)),)
    if random.random() < 0.5:
        img = np.ascontiguousarray(img[:, ::-1])
    return _to_tensor(augment(img, strength, allow_flip=False)), _to_tensor(img)


class CropDataset(Dataset):
    def __init__(self, items: list[tuple[str, int]], train: bool, aug_strength: float = 1.0, with_clean: bool = False):
        self.items, self.train, self.s, self.with_clean = items, train, aug_strength, with_clean

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        path, label = self.items[i]
        img = imread_any(path)
        if img is None:
            img = np.zeros((112, 112, 3), np.uint8)
        if img.shape[:2] != (112, 112):
            img = cv2.resize(img, (112, 112))
        if self.train:
            return (*_train_views(img, self.s, self.with_clean), label)
        return _to_tensor(img), label


class LmdbFaceDataset(Dataset):
    """Vec2Face HSFace LMDB (msgpack [jpeg, label]); optionally limited to the first N classes."""

    def __init__(self, path: str, label_offset: int = 0, max_classes: int | None = None,
                 train: bool = True, aug_strength: float = 1.0, with_clean: bool = False):
        import lmdb, msgpack
        self.path, self.offset, self.train, self.s = path, label_offset, train, aug_strength
        self.with_clean = with_clean
        env = lmdb.open(path, subdir=False, readonly=True, lock=False, readahead=False)
        with env.begin() as txn:
            keys = msgpack.unpackb(txn.get(b"__keys__"))
            labels = []
            index = []
            for k in keys:
                rec = msgpack.unpackb(txn.get(k if isinstance(k, bytes) else str(k).encode()))
                lab = int(rec[1])
                if max_classes is not None and lab >= max_classes:
                    continue
                index.append(k if isinstance(k, bytes) else str(k).encode())
                labels.append(lab)
        env.close()
        self.keys, self.labels = index, labels
        self.num_classes = (max(labels) + 1) if labels else 0
        self.env = None

    def __len__(self):
        return len(self.keys)

    def __getstate__(self):  # LMDB handles can't cross process boundaries; each worker reopens
        state = self.__dict__.copy()
        state["env"] = None
        return state

    def __getitem__(self, i):
        import lmdb, msgpack
        if self.env is None:
            self.env = lmdb.open(self.path, subdir=False, readonly=True, lock=False, readahead=False)
        with self.env.begin() as txn:
            rec = msgpack.unpackb(txn.get(self.keys[i]))
        img = cv2.imdecode(np.frombuffer(rec[0], np.uint8), cv2.IMREAD_COLOR)
        if self.train:
            return (*_train_views(img, self.s, self.with_clean), self.labels[i] + self.offset)
        return _to_tensor(img), self.labels[i] + self.offset


# --------------------------------------------------------------------------- PK sampling (hybrid training)
class PKBatchSampler(torch.utils.data.Sampler):
    """Batches of P people x K faces each, so every batch holds positive pairs for the pair loss.

    Wedding twist: `cooccur` maps a person to people photographed in the same photo. Those are guaranteed
    different people seen under the same light, camera and white balance - the hardest and most honest
    negatives there are. A `cooccur_frac` share of each batch's people is drawn as such photo-mates.
    `weights` (one per item) make weak-spot faces (dark, side, soft) likelier inside each person.
    """

    def __init__(self, labels: list[int], p: int, k: int, batches: int, cooccur: dict | None = None,
                 cooccur_frac: float = 0.5, weights: list[float] | None = None, seed: int = 0,
                 pose: list[int] | None = None):
        """`pose` (one per item: 1 side face, 0 frontal, -1 unknown): a person who has both gets at least one
        side and one frontal face in every batch, so each batch holds cross-pose positive pairs."""
        self.p, self.k, self.batches = p, k, batches
        self.pose = np.asarray(pose) if pose is not None else None
        self.by = defaultdict(list)
        for i, l in enumerate(labels):
            self.by[l].append(i)
        self.people = [l for l, v in self.by.items() if len(v) >= 2]
        self.w = np.asarray(weights, np.float64) if weights is not None else None
        self.cooccur = {a: [b for b in bs if b in self.by and len(self.by[b]) >= 2] for a, bs in (cooccur or {}).items()}
        self.cooccur = {a: bs for a, bs in self.cooccur.items() if bs and a in self.by}
        self.cooccur_frac = cooccur_frac
        self.rng = random.Random(seed)

    def __len__(self):
        return self.batches

    def _faces(self, person: int) -> list[int]:
        idx = self.by[person]
        if self.pose is not None and self.k >= 2:
            side = [i for i in idx if self.pose[i] == 1]
            front = [i for i in idx if self.pose[i] == 0]
            if side and front:
                rest = self.rng.choices(idx, weights=None if self.w is None else self.w[idx].tolist(), k=self.k - 2)
                return [self.rng.choice(side), self.rng.choice(front)] + rest
        if self.w is None:
            return self.rng.choices(idx, k=self.k) if len(idx) < self.k else self.rng.sample(idx, self.k)
        w = self.w[idx]
        return self.rng.choices(idx, weights=w.tolist(), k=self.k)

    def __iter__(self):
        seeds = list(self.cooccur)
        for _ in range(self.batches):
            chosen: list[int] = []
            want_pairs = int(self.p * self.cooccur_frac) if seeds else 0
            while len(chosen) < want_pairs:
                a = self.rng.choice(seeds)
                for q in [a, self.rng.choice(self.cooccur[a])]:
                    if q not in chosen and len(chosen) < want_pairs:
                        chosen.append(q)
            while len(chosen) < self.p:
                q = self.rng.choice(self.people)
                if q not in chosen:
                    chosen.append(q)
            yield [i for q in chosen for i in self._faces(q)]


class PoseTagged(Dataset):
    """Adds each item's pose flag (1 side, 0 frontal, -1 unknown) just before the label."""

    def __init__(self, ds, pose: list[int]):
        self.ds, self.pose = ds, pose

    def __len__(self):
        return len(self.ds)

    def __getitem__(self, i):
        *x, y = self.ds[i]
        return (*x, self.pose[i], y)


def cooccurrence(train_rows: list[dict], id_map: dict, attr_files) -> dict:
    """Person -> set of other training people who share at least one photo (from the builder's cache, matched
    by face id = file stem, the same way the weak-spot sampler matches faces)."""
    import json as _json
    ids = {Path(r["source"]).stem: id_map[r["identity"]] for r in train_rows}
    photo_people = defaultdict(set)
    for f in attr_files:
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                r = _json.loads(line)
                if r.get("id") in ids:
                    photo_people[r["photo"]].add(ids[r["id"]])
    out = defaultdict(set)
    for people in photo_people.values():
        for a in people:
            out[a] |= people - {a}
    return dict(out)
