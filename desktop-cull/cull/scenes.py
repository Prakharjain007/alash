"""Optional: naming chapters (Haldi, Mehendi, Sangeet, Pheras, Reception…) with a CLIP image model.

Only runs when `models/scene_clip_visual.onnx` and `models/scene_labels.npz` exist (made once by
`tools/export_scene_model.py`, from OpenCLIP ViT-B-32 trained on LAION-2B, MIT licence). It looks
at a few of the strongest photos per chapter, never every photo, and only names a chapter when it's
confident; a name the photographer typed always wins.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from cull.catalog import Catalog

MODELS = Path(__file__).resolve().parent.parent / "models"
VISUAL = MODELS / "scene_clip_visual.onnx"
LABELS = MODELS / "scene_labels.npz"
PER_CHAPTER = 10
MIN_SHARE = 0.45  # at least this share of the sampled photos must agree
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], np.float32)
STD = np.array([0.26862954, 0.26130258, 0.27577711], np.float32)


def available() -> bool:
    return VISUAL.exists() and LABELS.exists()


def _prep(path: Path) -> np.ndarray:
    img = Image.open(path).convert("RGB")
    w, h = img.size
    s = 224 / min(w, h)
    img = img.resize((max(224, round(w * s)), max(224, round(h * s))), Image.Resampling.BICUBIC)
    w, h = img.size
    img = img.crop(((w - 224) // 2, (h - 224) // 2, (w - 224) // 2 + 224, (h - 224) // 2 + 224))
    arr = (np.asarray(img, np.float32) / 255 - MEAN) / STD
    return arr.transpose(2, 0, 1)


def label_chapters(cat: Catalog) -> dict[int, str]:
    """Writes `chapters.label` (and the name, unless the photographer named it). Returns labels."""
    if not available():
        return {}
    import onnxruntime as ort

    data = np.load(LABELS, allow_pickle=False)
    names, text = list(data["names"]), data["embeddings"].astype(np.float32)
    session = ort.InferenceSession(str(VISUAL), providers=["CPUExecutionProvider"])
    input_name = session.get_inputs()[0].name
    out: dict[int, str] = {}
    for ch in cat.q("SELECT id, user_named FROM chapters"):
        rows = cat.q("""SELECT id FROM photos WHERE chapter=? AND error IS NULL AND analysed > 0
                        ORDER BY (ai_label = 'pick') DESC, score DESC LIMIT ?""", (ch["id"], PER_CHAPTER))
        paths = [cat.cache_path(r["id"], "preview") for r in rows]
        paths = [p for p in paths if p.exists()]
        if not paths:
            continue
        batch = np.stack([_prep(p) for p in paths])
        emb = session.run(None, {input_name: batch})[0].astype(np.float32)
        emb /= np.linalg.norm(emb, axis=1, keepdims=True) + 1e-6
        votes = (emb @ text.T).argmax(axis=1)
        best = int(np.bincount(votes, minlength=len(names)).argmax())
        share = float((votes == best).mean())
        if share >= MIN_SHARE and names[best] != "other":
            out[ch["id"]] = names[best]
            cat.x("UPDATE chapters SET label=? WHERE id=?", (names[best], ch["id"]))
            if not ch["user_named"]:
                cat.x("UPDATE chapters SET name=? WHERE id=?", (names[best], ch["id"]))
    return out
