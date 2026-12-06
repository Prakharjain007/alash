"""The large-model pass for the "models" and "hybrid" engines (cull/engines.py).

Runs after the per-photo pass, in the main process, on the 1500 px review copies already in the
cache: one copy of each model in memory (about 1 GB in all) with ONNX Runtime using every core,
instead of one copy per worker. Resumable: photos already done are skipped.

Per photo: DINOv2 fingerprint (replaces the colour descriptor for bursts, moments and clock sync),
SigLIP 2 image embedding (zero-shot blur and exposure, and scene names).
Per face: SigLIP 2 eyes, mouth and smile on the face crop fill gaps in MediaPipe measurements.
People retain the SFace embeddings from the first pass.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from cull.catalog import Catalog

MODELS = Path(__file__).resolve().parent.parent / "models"
CONFIG = MODELS / "deep_models.json"
TEXT = MODELS / "siglip2_text.npz"
BATCH = 8
MAX_FACES = 4  # largest faces per photo that get the face checks
MIN_FACE_CHECK = 40  # px in the review copy
MIN_FACE_PRINT = 32
ARC = np.array([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655], [70.7299, 92.2041]],
               np.float32)
AURAFACE = MODELS / "auraface_ft.onnx"
CORE_MODELS = ("dinov2", "siglip2")

_sessions: dict = {}
_lock = threading.Lock()


def available(*, auraface: bool = False) -> bool:
    if not CONFIG.exists() or not TEXT.exists() or (auraface and not AURAFACE.is_file()):
        return False
    try:
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        return all((MODELS / cfg[key]["file"]).is_file() for key in CORE_MODELS)
    except (OSError, KeyError, TypeError, ValueError):
        return False


def _load(*, auraface: bool = False) -> dict:
    with _lock:
        if _sessions and ("auraface" in _sessions) == auraface:
            return _sessions
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = max(1, (os.cpu_count() or 2) - 1)
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        sessions = {}
        for key in CORE_MODELS:
            session = ort.InferenceSession(str(MODELS / cfg[key]["file"]), opts, providers=["CPUExecutionProvider"])
            sessions[key] = (session, session.get_inputs()[0].name, cfg[key])
        with np.load(TEXT, allow_pickle=False) as text:
            sessions["text"] = {key: text[key] for key in text.files}
        if auraface:
            session = ort.InferenceSession(str(AURAFACE), opts, providers=["CPUExecutionProvider"])
            sessions["auraface"] = (session, session.get_inputs()[0].name, {})
            sessions["yunet"] = cv2.FaceDetectorYN.create(
                str(MODELS / "yunet.onnx"), "", (640, 640), 0.7, 0.3, 50
            )
        _sessions.clear()
        _sessions.update(sessions)
        return _sessions


def _tensor(images: list[Image.Image], cfg: dict, crop: bool) -> np.ndarray:
    size = cfg["size"]
    out = []
    for img in images:
        if crop:  # shorter side to `size`, then the centre square (DINOv2, CLIP)
            w, h = img.size
            s = size / min(w, h)
            img = img.resize((max(size, round(w * s)), max(size, round(h * s))), Image.Resampling.BICUBIC)
            w, h = img.size
            img = img.crop(((w - size) // 2, (h - size) // 2, (w - size) // 2 + size, (h - size) // 2 + size))
        else:  # squash to a square (SigLIP's own preprocessing)
            img = img.resize((size, size), Image.Resampling.BICUBIC)
        arr = (np.asarray(img, np.float32) / 255 - np.array(cfg["mean"], np.float32)) / np.array(cfg["std"], np.float32)
        out.append(arr.transpose(2, 0, 1))
    return np.stack(out).astype(np.float32)


def _run(key: str, batch: np.ndarray) -> np.ndarray:
    s, name, _ = _sessions[key]
    return s.run(None, {name: batch})[0]


def _bad_share(emb: np.ndarray, pair: np.ndarray, scale: float) -> np.ndarray:
    """Share of the (good, bad) prompt pair that goes to "bad", per row."""
    logits = scale * (emb @ pair.T)
    logits -= logits.max(axis=1, keepdims=True)
    p = np.exp(logits)
    return p[:, 1] / p.sum(axis=1)


def _landmarks(bgr: np.ndarray) -> np.ndarray:
    h, w = bgr.shape[:2]
    scale = 640 / max(h, w)
    small = cv2.resize(bgr, (max(1, round(w * scale)), max(1, round(h * scale))), interpolation=cv2.INTER_AREA)
    pad = np.zeros((640, 640, 3), np.uint8)
    pad[: small.shape[0], : small.shape[1]] = small
    _, faces = _sessions["yunet"].detect(pad)
    if faces is None:
        return np.zeros((0, 15), np.float32)
    faces = faces.copy()
    faces[:, :14] /= scale
    return faces


def _iou(a, b) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    ix = max(0.0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0.0, min(ay + ah, by + bh) - max(ay, by))
    inter = ix * iy
    return inter / (aw * ah + bw * bh - inter + 1e-6)


def _align(bgr: np.ndarray, points: np.ndarray) -> np.ndarray:
    m, _ = cv2.estimateAffinePartial2D(points.astype(np.float32), ARC, method=cv2.LMEDS)
    if m is None:
        m = cv2.getAffineTransform(points[:3].astype(np.float32), ARC[:3])
    return cv2.warpAffine(bgr, m, (112, 112), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def _face_crop(rgb: np.ndarray, box) -> Image.Image:
    x, y, w, h = box
    side = int(max(w, h) * 1.4)
    cx, cy = x + w // 2, y + h // 2
    x0, y0 = max(0, cx - side // 2), max(0, cy - side // 2)
    return Image.fromarray(np.ascontiguousarray(rgb[y0: y0 + side, x0: x0 + side]))


def _faceprints(rgb: np.ndarray, faces: list[dict]) -> dict[int, bytes]:
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    landmarks = _landmarks(bgr)
    if not len(landmarks):
        return {}
    crops, ids = [], []
    for face in faces:
        if face["size"] < MIN_FACE_PRINT:
            continue
        box = json.loads(face["box"])
        best = max(landmarks, key=lambda row: _iou(box, row[:4]))
        if _iou(box, best[:4]) >= 0.4:
            crops.append(_align(bgr, best[4:14].reshape(5, 2)))
            ids.append(face["id"])
    if not crops:
        return {}
    batch = np.stack(crops)[..., ::-1].astype(np.float32)
    batch = ((batch - 127.5) / 127.5).transpose(0, 3, 1, 2).copy()
    vectors = _run("auraface", batch)
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True) + 1e-6
    return {face_id: vector.astype(np.float32).tobytes() for face_id, vector in zip(ids, vectors)}


def _photo_batch(cat: Catalog, ids: list[int]) -> None:
    s = _sessions
    text, scale = s["text"], float(s["text"]["logit_scale"])
    images = []
    for photo_id in ids:
        with Image.open(cat.cache_path(photo_id, "preview")) as preview:
            images.append(preview.convert("RGB"))
    dino = _run("dinov2", _tensor(images, s["dinov2"][2], crop=True))
    dino /= np.linalg.norm(dino, axis=1, keepdims=True) + 1e-6
    sig = _run("siglip2", _tensor(images, s["siglip2"][2], crop=False))
    blurry = _bad_share(sig, text["pair_sharp"], scale)
    badexp = _bad_share(sig, text["pair_exposure"], scale)
    face_rows = cat.q(
        f"""SELECT id, photo_id, box, size FROM faces
            WHERE photo_id IN ({','.join('?' for _ in ids)}) ORDER BY size DESC, id""", ids,
    )
    faces_by_photo: dict[int, list[dict]] = {pid: [] for pid in ids}
    for row in face_rows:
        faces_by_photo[row["photo_id"]].append(dict(row))
    crops, checked = [], []
    embeddings: dict[int, bytes] = {}
    for n, pid in enumerate(ids):
        faces = faces_by_photo[pid]
        if not faces:
            continue
        rgb = np.asarray(images[n])
        if cat.engine.auraface:
            embeddings.update(_faceprints(rgb, faces))
        for face in faces[:MAX_FACES]:
            if face["size"] >= MIN_FACE_CHECK:
                crops.append(_face_crop(rgb, json.loads(face["box"])))
                checked.append(face["id"])

    updates = []
    for start in range(0, len(crops), BATCH):
        emb = _run("siglip2", _tensor(crops[start:start + BATCH], s["siglip2"][2], crop=False))
        for face_id, closed, speech, smile in zip(
            checked[start:start + BATCH], _bad_share(emb, text["pair_eyes"], scale),
            _bad_share(emb, text["pair_mouth"], scale), _bad_share(emb, text["pair_smile"], scale)
        ):
            c, t, sm = float(closed), float(speech), float(smile)
            updates.append((c, t, sm, c, t, sm, face_id))
    with cat.lock, cat.db:
        cat.db.execute("BEGIN")
        for n, pid in enumerate(ids):
            cat.db.execute("UPDATE photos SET descriptor=? WHERE id=?", (dino[n].astype(np.float16).tobytes(), pid))
            cat.db.execute("INSERT OR REPLACE INTO deep(photo_id, aesthetic, p_blurry, p_badexp, scene) VALUES(?,?,?,?,?)",
                           (pid, None, float(blurry[n]), float(badexp[n]),
                            sig[n].astype(np.float16).tobytes()))
        # MediaPipe's measurements win where it has them (hybrid); SigLIP fills the gaps (and is
        # all there is in the models engine). SFace embeddings stay intact.
        cat.db.executemany("""UPDATE faces SET ai_closed=?, ai_talking=?, ai_smile=?,
                                  blink=COALESCE(blink, ?), speech=COALESCE(speech, ?), smile=COALESCE(smile, ?) WHERE id=?""", updates)

        if embeddings:
            cat.db.executemany("UPDATE faces SET embedding=? WHERE id=?",
                               [(value, face_id) for face_id, value in embeddings.items()])


def run(cat: Catalog, progress, cancel: threading.Event) -> None:
    import time

    todo = [r["id"] for r in cat.q("""SELECT p.id FROM photos p LEFT JOIN deep d ON d.photo_id = p.id
                                       WHERE p.error IS NULL AND p.analysed > 0 AND d.scene IS NULL ORDER BY p.id""")]
    if not todo:
        return
    progress.stage, progress.message = "models", "Running the AI models"
    progress.total, progress.done, progress.per_second = len(todo), 0, 0.0
    _load(auraface=cat.engine.auraface)
    t0 = time.time()
    for start in range(0, len(todo), BATCH):
        if cancel.is_set():
            return
        chunk = todo[start: start + BATCH]
        _photo_batch(cat, chunk)
        progress.done += len(chunk)
        progress.per_second = progress.done / max(0.001, time.time() - t0)


def scene_categories(embeddings: list[bytes | None]) -> list[str | None]:
    """Classify saved SigLIP images only when one category has a clear lead."""
    categories: list[str | None] = [None] * len(embeddings)
    if not TEXT.exists():
        return categories
    with np.load(TEXT, allow_pickle=False) as text:
        names = text["scene_names"]
        prompts = text["scene_embeddings"].astype(np.float32)
    for i, value in enumerate(embeddings):
        if value is None:
            continue
        vector = np.frombuffer(value, np.float16).astype(np.float32)
        if vector.size != prompts.shape[1]:
            continue
        scores = prompts @ vector
        best = int(scores.argmax())
        next_best = np.partition(scores, -2)[-2]
        if scores[best] - next_best >= 0.015 and names[best] != "other":
            categories[i] = str(names[best])
    return categories


def label_chapters(cat: Catalog, per_chapter: int = 12, min_share: float = 0.45) -> dict[int, str]:
    """Names chapters from the SigLIP 2 embeddings already stored (no extra model run)."""
    if not TEXT.exists():
        return {}
    text = np.load(TEXT, allow_pickle=False)
    names, scenes = list(text["scene_names"]), text["scene_embeddings"].astype(np.float32)
    out = {}
    for ch in cat.q("SELECT id, user_named FROM chapters"):
        rows = cat.q("""SELECT d.scene FROM photos p JOIN deep d ON d.photo_id = p.id
                        WHERE p.chapter=? AND d.scene IS NOT NULL ORDER BY p.score DESC LIMIT ?""", (ch["id"], per_chapter))
        if not rows:
            continue
        emb = np.stack([np.frombuffer(r["scene"], np.float16).astype(np.float32) for r in rows])
        votes = (emb @ scenes.T).argmax(axis=1)
        best = int(np.bincount(votes, minlength=len(names)).argmax())
        if (votes == best).mean() >= min_share and names[best] != "other":
            out[ch["id"]] = names[best]
            cat.x("UPDATE chapters SET label=? WHERE id=?", (names[best], ch["id"]))
            if not ch["user_named"]:
                cat.x("UPDATE chapters SET name=? WHERE id=?", (names[best], ch["id"]))
    return out
