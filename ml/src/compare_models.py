"""Head-to-head face model comparison on the held-out weddings. Prints numbers only (no names, no paths).

Every model runs the same two pipelines on the same photos:

  1. PHOTO UPLOAD  every photo of the test events: detect all faces -> align (ArcFace 112x112 template)
                   -> faceprint (mirror-averaged). Measures: share of labelled faces found (by face size),
                   faces per photo, seconds per photo.
  2. SELFIE MATCH  for every test person with >= 4 labelled faces, a "selfie" is cut from their best photo
                   (face + surroundings), run through the same model's detector, embedded and searched in
                   the event. Measures, per labelled face: recall at 99 / 99.5 / 99.9 % precision with 1 and
                   2 selfies, plus photo-level search recall (whole photos ranked, as the guest sees them).

Models (--models, comma list):
  ours        FaceFinder (YuNet tiles + mirror) + our fine-tuned AuraFace (facepipe default, round 2)
  auraface    FaceFinder + AuraFace-v1 as downloaded (Apache-2.0)
  buffalo_l   InsightFace pack: SCRFD-10G detector + ResNet50 (WebFace600K)   - NON-COMMERCIAL weights
  antelopev2  InsightFace pack: SCRFD-10G detector + ResNet100 (Glint360K)    - NON-COMMERCIAL weights
  adaface     FaceFinder + AdaFace IR-50 (official checkpoint)                - research weights (MS1MV2/WebFace4M)
  ckpt:<path> FaceFinder + any checkpoint saved by train.py (e.g. a round 3 final.pt)

Hybrid / fair-comparison switch:
  --detector own         each model uses its own detector (InsightFace packs: SCRFD with the same tiling)
  --detector facefinder  every model uses our FaceFinder: isolates the RECOGNITION model
  --detector scrfd       every model uses SCRFD-10G (from buffalo_l): e.g. SCRFD + our AuraFace

Licence: buffalo_l, antelopev2 and AdaFace weights may only be used to MEASURE here (research). They are not
cleared for the product; this report is input for the InsightFace licence decision (CLAUDE.md hard rule 5).

Ground truth: the automatic dataset builder's gold labels for the test clients of --run (never used in
training). Two honest limits: those labels were found by YuNet, so detection recall is slightly biased
towards YuNet-based pipelines; and people only label confident faces, so the photo-level numbers count some
real appearances as false matches (equally for every model). The face-level numbers do not have that problem.

Usage (from ml/src):
  ..\\.venv\\Scripts\\python.exe compare_models.py --run ..\\runs\\round2 --models ours,auraface,buffalo_l,antelopev2,adaface \\
      --insightface-dir ..\\models\\insightface --adaface-repo ..\\third_party\\AdaFace \\
      --adaface-ckpt ..\\models\\adaface\\adaface_ir50_webface4m.ckpt --max-photos 250
"""
from __future__ import annotations

import argparse
import gc
import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_pipeline import load_attrs, load_test  # noqa: E402
from facepipe.config import PipeConfig  # noqa: E402
from facepipe.detector import FaceFinder, fuse  # noqa: E402
from facepipe.faces import landmark_ok  # noqa: E402
from facetrain.detect import align, imread_any  # noqa: E402

ML = Path(__file__).resolve().parents[1]
DEV = "cuda" if torch.cuda.is_available() else "cpu"
SIZE_BUCKETS = [("16-32px", 16, 32), ("32-64px", 32, 64), ("64-128px", 64, 128), (">128px", 128, 1e9)]
FLIP_LM = [1, 0, 2, 4, 3]


def log(m):
    print(time.strftime("[%H:%M:%S] ") + m, flush=True)


# =========================================================================== detectors -> (n,15) rows
# row = [x, y, w, h, 10 landmark coords, score] in the pixels of the image given
class Scrfd:
    """SCRFD decoder for the InsightFace ONNX files (det_10g.onnx / scrfd_10g_bnkps.onnx), onnxruntime."""

    def __init__(self, path: Path, score: float = 0.5, nms: float = 0.4):
        import threading

        import onnx
        model = onnx.load(str(path))
        dims = [d.dim_value if d.HasField("dim_value") else None
                for d in model.graph.input[0].type.tensor_type.shape.dim]
        self.fixed = tuple(dims[2:4]) if all(isinstance(d, int) and d > 0 for d in dims[2:4]) else None
        n_out = len(model.graph.output)
        self.lock = threading.Lock()
        if DEV == "cuda":   # same network converted to PyTorch (checked: max difference 0.002 vs onnxruntime)
            from onnx2torch import convert
            self.torch_net = convert(model).to(DEV).eval()
            self.sess = None
        else:
            import onnxruntime as ort
            so = ort.SessionOptions()
            so.log_severity_level = 3   # the files declare 640 px output shapes; other sizes work but warn
            self.torch_net = None
            self.sess = ort.InferenceSession(str(path), sess_options=so, providers=["CPUExecutionProvider"])
            self.name = self.sess.get_inputs()[0].name
        self.fmc, self.strides, self.anchors = {6: (3, [8, 16, 32], 2), 9: (3, [8, 16, 32], 2),
                                                10: (5, [8, 16, 32, 64, 128], 1), 15: (5, [8, 16, 32, 64, 128], 1)}[n_out]
        self.kps = n_out in (9, 15)
        self.score, self.nms = score, nms
        self._centers = {}

    def _anchor_centers(self, h, w, stride):
        key = (h, w, stride)
        if key not in self._centers:
            c = np.stack(np.mgrid[:h, :w][::-1], axis=-1).astype(np.float32).reshape(-1, 2) * stride
            if self.anchors > 1:
                c = np.stack([c] * self.anchors, axis=1).reshape(-1, 2)
            self._centers[key] = c
        return self._centers[key]

    def __call__(self, img: np.ndarray, side: int = 640) -> np.ndarray:
        H, W = img.shape[:2]
        if self.fixed:
            ih, iw = self.fixed
        else:   # keep the aspect ratio, multiples of 32
            s = side / max(H, W)
            ih, iw = max(32, int(np.ceil(H * s / 32)) * 32), max(32, int(np.ceil(W * s / 32)) * 32)
        scale = min(ih / H, iw / W)
        nh, nw = int(round(H * scale)), int(round(W * scale))
        canvas = np.zeros((ih, iw, 3), np.uint8)
        canvas[:nh, :nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
        blob = cv2.dnn.blobFromImage(canvas, 1.0 / 128, (iw, ih), (127.5, 127.5, 127.5), swapRB=True)
        if self.torch_net is not None:
            with self.lock, torch.no_grad():
                outs = [o.float().cpu().numpy() for o in self.torch_net(torch.from_numpy(blob).to(DEV))]
        else:
            outs = self.sess.run(None, {self.name: blob})
        outs = [o[0] if o.ndim == 3 else o for o in outs]
        boxes, kpss, scores = [], [], []
        for i, st in enumerate(self.strides):
            sc = outs[i].reshape(-1)
            bb = outs[i + self.fmc].reshape(-1, 4) * st
            ctr = self._anchor_centers(ih // st, iw // st, st)
            keep = np.flatnonzero(sc >= self.score)
            if not len(keep):
                continue
            c = ctr[keep]
            b = bb[keep]
            boxes.append(np.stack([c[:, 0] - b[:, 0], c[:, 1] - b[:, 1], c[:, 0] + b[:, 2], c[:, 1] + b[:, 3]], 1))
            scores.append(sc[keep])
            if self.kps:
                k = outs[i + 2 * self.fmc].reshape(-1, 10)[keep] * st
                kpss.append((k.reshape(-1, 5, 2) + c[:, None, :]).reshape(-1, 10))
        if not boxes:
            return np.zeros((0, 15), np.float32)
        b = np.concatenate(boxes) / scale
        s = np.concatenate(scores)
        k = np.concatenate(kpss) / scale if self.kps else np.full((len(b), 10), -1, np.float32)
        xywh = np.stack([b[:, 0], b[:, 1], b[:, 2] - b[:, 0], b[:, 3] - b[:, 1]], 1)
        keep = cv2.dnn.NMSBoxes(xywh.tolist(), s.tolist(), self.score, self.nms)
        keep = np.array(keep).reshape(-1)
        return np.concatenate([xywh, k, s[:, None]], 1)[keep].astype(np.float32)


class TiledScrfd:
    """SCRFD with the same treatment our FaceFinder gets: a 1280 px whole-photo pass, full-resolution 960 px
    tiles that only add small faces, optional mirror pass, weighted box fusion. Fair to SCRFD on 24 MP photos
    (on its default 640 px input most back-row faces simply vanish)."""

    def __init__(self, path: Path, mirror: bool = False, work: int = 1280, tile: int = 960, overlap: int = 160,
                 small_px: int = 64):
        self.det, self.mirror, self.work, self.tile, self.overlap, self.small_px = Scrfd(path), mirror, work, tile, overlap, small_px

    def _passes(self, img):
        H, W = img.shape[:2]
        f = min(1.0, self.work / max(H, W))
        out = [self.det(img, side=self.work)]
        # SCRFD's own 640 px pass adds only the large faces: at 1280 a face filling a third of the frame grows
        # past SCRFD's anchors and vanishes (W01's selfie: found at 640, lost at 1280; close-up portraits too).
        big = self.det(img, side=640)
        out.append(big[np.minimum(big[:, 2], big[:, 3]) >= 0.15 * max(H, W)] if len(big) else big)
        if f < 1.0:
            step = self.tile - self.overlap
            for y in list(range(0, max(H - self.tile, 0) + 1, step)) + ([H - self.tile] if H > self.tile else []):
                for x in list(range(0, max(W - self.tile, 0) + 1, step)) + ([W - self.tile] if W > self.tile else []):
                    t = self.det(img[y:y + self.tile, x:x + self.tile], side=self.tile).copy()
                    if len(t):
                        t[:, 0] += x; t[:, 1] += y
                        t[:, 4:14:2] += x; t[:, 5:14:2] += y
                        t = t[np.minimum(t[:, 2], t[:, 3]) * f < self.small_px]
                        out.append(t)
        return np.concatenate(out)

    def __call__(self, img):
        parts = [self._passes(img)]
        if self.mirror:
            W = img.shape[1]
            m = self._passes(np.ascontiguousarray(img[:, ::-1])).copy()
            if len(m):
                m[:, 0] = W - m[:, 0] - m[:, 2]
                lm = m[:, 4:14].reshape(-1, 5, 2); lm[..., 0] = W - lm[..., 0]
                m[:, 4:14] = lm[:, FLIP_LM].reshape(-1, 10)
            parts.append(m)
        allf = np.concatenate(parts)
        return fuse(allf, 0.45) if len(allf) else allf


class FinderRows:
    def __init__(self):
        self.ff = FaceFinder(PipeConfig())

    def __call__(self, img):
        faces = self.ff(img)
        if not faces:
            return np.zeros((0, 15), np.float32)
        return np.array([[*f.box, *f.landmarks.reshape(-1), f.score] for f in faces], np.float32)


# =========================================================================== recognisers -> (n,512) normalised
class OnnxRec:
    """InsightFace recognition ONNX (w600k_r50 / glintr100) converted to PyTorch for the GPU (same route as
    AuraFace in train.py). Some files normalise inside the graph (Sub + Mul first), then the input is 0..255."""

    def __init__(self, path: Path):
        import onnx
        from facetrain.models import OnnxBackbone
        g = onnx.load(str(path)).graph
        ops = [n.op_type for n in g.node[:8]]
        self.raw = "Sub" in ops and "Mul" in ops
        self.net = OnnxBackbone(path).to(DEV).eval()

    @torch.no_grad()
    def __call__(self, crops):
        x = torch.from_numpy(np.ascontiguousarray(np.stack(crops)[..., ::-1].transpose(0, 3, 1, 2))).float()
        x = x if self.raw else (x - 127.5) / 127.5
        return _flip_embed(self.net, x.to(DEV))


class TorchCkpt:
    def __init__(self, kind: str, path):
        from facetrain.models import build_backbone
        self.net = build_backbone(kind, path).to(DEV).eval()

    @torch.no_grad()
    def __call__(self, crops):
        from facetrain.models import to_tensor
        return _flip_embed(self.net, to_tensor(crops).to(DEV))


class AdaFaceIR50:
    """Official AdaFace IR-50 (github.com/mk-minchul/AdaFace): BGR input in [-1, 1], returns (feature, norm)."""

    def __init__(self, repo: Path, ckpt: Path):
        sys.path.insert(0, str(repo))
        import net  # noqa: the AdaFace repo's net.py
        self.net = net.build_model("ir_50")
        sd = torch.load(str(ckpt), map_location="cpu", weights_only=False)["state_dict"]
        self.net.load_state_dict({k[6:]: v for k, v in sd.items() if k.startswith("model.")})
        self.net = self.net.to(DEV).eval()

    @torch.no_grad()
    def __call__(self, crops):
        x = torch.from_numpy(np.ascontiguousarray(np.stack(crops).transpose(0, 3, 1, 2))).float()
        x = ((x / 255.0) - 0.5) / 0.5
        return _flip_embed(lambda t: self.net(t)[0], x.to(DEV))


def _flip_embed(fn, x, batch=64):
    out = []
    for i in range(0, len(x), batch):
        b = x[i:i + batch]
        with torch.autocast("cuda", enabled=DEV == "cuda"):
            e = fn(b).float() + fn(torch.flip(b, dims=[3])).float()
        out.append(F.normalize(e, dim=1).cpu().numpy())
    return np.concatenate(out) if out else np.zeros((0, 512), np.float32)


# =========================================================================== model registry
def insightface_pack(root: Path, name: str):
    d = root / name
    if (d / name).is_dir() and not list(d.glob("*.onnx")):   # the zip unpacks one level too deep
        d = d / name
    det = next((p for p in d.glob("*.onnx") if p.name.startswith(("det_", "scrfd"))), None)   # not 2d106det
    rec = next((p for p in d.glob("*.onnx") if "w600k" in p.name or "glint" in p.name), None)
    if not det or not rec:
        sys.exit(f"{name}: detector or recognition .onnx not found in {d} (unzip the pack there)")
    return det, rec


def build(model: str, a):
    """-> (label, detector(img)->rows, recogniser(crops)->emb)."""
    shared = None
    if a.detector == "facefinder":
        shared = FinderRows()
    elif a.detector == "scrfd":
        shared = TiledScrfd(insightface_pack(Path(a.insightface_dir), "buffalo_l")[0], mirror=a.scrfd_mirror)
    if model == "ours":
        cfg = PipeConfig()
        return "Ours: FaceFinder + fine-tuned AuraFace", shared or FinderRows(), TorchCkpt("checkpoint", cfg.recog_model)
    if model == "auraface":
        return ("FaceFinder + AuraFace-v1 (base)", shared or FinderRows(),
                TorchCkpt("auraface", ML / "models" / "auraface" / "glintr100.onnx"))
    if model.startswith("ckpt:"):
        p = Path(model[5:])
        return f"FaceFinder + {p.parent.name}/{p.name}", shared or FinderRows(), TorchCkpt("checkpoint", p)
    if model in ("buffalo_l", "antelopev2"):
        det, rec = insightface_pack(Path(a.insightface_dir), model)
        name = {"buffalo_l": "buffalo_l: SCRFD-10G + R50 WebFace600K",
                "antelopev2": "antelopev2: SCRFD-10G + R100 Glint360K"}[model]
        return name, shared or TiledScrfd(det, mirror=a.scrfd_mirror), OnnxRec(rec)
    if model == "adaface":
        if not a.adaface_repo or not a.adaface_ckpt:
            sys.exit("adaface needs --adaface-repo and --adaface-ckpt")
        return "FaceFinder + AdaFace IR-50", shared or FinderRows(), AdaFaceIR50(Path(a.adaface_repo), Path(a.adaface_ckpt))
    sys.exit(f"unknown model {model}")


# =========================================================================== ground truth
def ground_truth(run: Path, max_photos: int, seed: int):
    """Test faces (person, event, photo, box) + every photo of each test event (for distractors)."""
    rows = load_test(run)
    att = load_attrs({r["fid"] for r in rows})
    rows = [r for r in rows if r["fid"] in att]
    fid_event = {}
    event_photos = defaultdict(set)
    for f in (ML / "cache" / "build").glob("*/faces.jsonl"):   # one cache file per event
        photos, hit = set(), None
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                photos.add(r["photo"])
                if hit is None and r.get("id") in att:
                    hit = f
        if hit:
            for r in rows:
                if att[r["fid"]]["photo"] in photos:
                    fid_event[r["fid"]] = str(f)
            event_photos[str(f)] |= photos
    rng = random.Random(seed)
    events = {}
    for k, ev in enumerate(sorted(set(fid_event.values())), 1):
        faces = [{"person": r["ident"], "photo": att[r["fid"]]["photo"], "box": np.array(att[r["fid"]]["box"], np.float32),
                  "size": float(att[r["fid"]]["size"]), "frontal": float(att[r["fid"]].get("frontal", 1.0)),
                  "blur": float(att[r["fid"]].get("blur", 100.0))} for r in rows if fid_event.get(r["fid"]) == ev]
        must = sorted({f["photo"] for f in faces})
        others = sorted(event_photos[ev] - set(must))
        extra = rng.sample(others, min(len(others), max(0, max_photos - len(must)))) if max_photos else others
        if max_photos and len(must) > max_photos:   # keep whole people, drop the rest
            keep = set(rng.sample(must, max_photos))
            faces = [f for f in faces if f["photo"] in keep]
            must, extra = sorted(keep), []
        events[f"E{k:02d}"] = {"faces": faces, "photos": must + extra}
    return events


def iou1(b, B):
    """IoU of one xywh box with many."""
    if not len(B):
        return np.zeros(0)
    x1 = np.maximum(b[0], B[:, 0]); y1 = np.maximum(b[1], B[:, 1])
    x2 = np.minimum(b[0] + b[2], B[:, 0] + B[:, 2]); y2 = np.minimum(b[1] + b[3], B[:, 1] + B[:, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    return inter / (b[2] * b[3] + B[:, 2] * B[:, 3] - inter + 1e-9)


# =========================================================================== pipeline 1: upload
def faces_of(img, det, rec):
    rows = det(img)
    rows = rows[np.minimum(rows[:, 2], rows[:, 3]) >= 16] if len(rows) else rows
    keep = [r for r in rows if r[4] >= 0 and landmark_ok(r[4:14].reshape(5, 2), r[:4])]
    if not keep:
        return np.zeros((0, 4), np.float32), np.zeros((0, 512), np.float32)
    keep = np.array(keep)
    crops = [align(img, r[4:14].reshape(5, 2)) for r in keep]
    return keep[:, :4], rec(crops)


def upload(event, det, rec):
    boxes, emb, photo_of, t_total = [], [], [], 0.0
    for i, p in enumerate(event["photos"]):
        img = imread_any(p)
        if img is None:
            continue
        t0 = time.perf_counter()
        b, e = faces_of(img, det, rec)
        t_total += time.perf_counter() - t0
        boxes.append(b); emb.append(e); photo_of += [i] * len(b)
        if (i + 1) % 25 == 0 or i + 1 == len(event["photos"]):
            log(f"  upload: {i + 1}/{len(event['photos'])} photos, {len(photo_of)} faces, "
                f"{t_total / (i + 1):.2f} s/photo")
    B = np.concatenate(boxes) if boxes else np.zeros((0, 4))
    E = np.concatenate(emb) if emb else np.zeros((0, 512))
    return B, E, np.array(photo_of, np.int64), t_total


# =========================================================================== pipeline 2: selfie
def make_selfie(img, box, rng):
    """A selfie-like picture: the face with its surroundings, the face about 3x smaller than the picture."""
    x, y, w, h = box
    cx, cy, s = x + w / 2, y + h / 2, max(w, h) * rng.uniform(2.6, 3.4)
    x0, y0 = int(max(0, cx - s / 2)), int(max(0, cy - s / 2))
    x1, y1 = int(min(img.shape[1], cx + s / 2)), int(min(img.shape[0], cy + s / 2))
    crop = img[y0:y1, x0:x1]
    f = 480 / max(crop.shape[:2])
    crop = cv2.resize(crop, None, fx=f, fy=f, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_CUBIC)
    exp = np.array([(x - x0) * f, (y - y0) * f, w * f, h * f], np.float32)
    return crop, exp


def selfie_print(img, box, det, rec, rng):
    crop, exp = make_selfie(img, box, rng)
    rows = det(crop)
    if not len(rows):
        return None
    ov = iou1(exp, rows[:, :4])
    j = int(np.argmax(ov))
    if ov[j] < 0.3 or rows[j, 4] < 0:
        return None
    return rec([align(crop, rows[j, 4:14].reshape(5, 2))])[0]


def recall_at_precision(s, y, precs=(0.99, 0.995, 0.999)):
    if not len(s) or y.sum() == 0:
        return {f"R@P{100 * p:g}": float("nan") for p in precs}
    o = np.argsort(-s)
    tp = np.cumsum(y[o]); n = np.arange(1, len(o) + 1)
    P, R = tp / n, tp / y.sum()
    out = {f"R@P{100 * p:g}": float(R[P >= p].max()) if (P >= p).any() else 0.0 for p in precs}
    out["AP"] = float(np.sum(P * y[o]) / y.sum())
    return out


def evaluate(events, det, rec, seed):
    rng = random.Random(seed)
    det_hit = defaultdict(lambda: [0, 0])
    n_photos = n_faces = 0
    t_up = 0.0
    face_s = {"1 selfie": ([], []), "2 selfies": ([], [])}
    photo_s = {"1 selfie": ([], []), "2 selfies": ([], [])}
    selfie_fail = selfie_try = 0
    for ev in events.values():
        B, E, photo_of, t = upload(ev, det, rec)
        t_up += t; n_photos += len(ev["photos"]); n_faces += len(B)
        pidx = {p: i for i, p in enumerate(ev["photos"])}
        gt = ev["faces"]
        # labelled face -> detected face of this model (IoU >= 0.4), else missed
        gt_match = []
        for g in gt:
            m = np.flatnonzero(photo_of == pidx[g["photo"]])
            ov = iou1(g["box"], B[m]) if len(m) else np.zeros(0)
            j = int(m[np.argmax(ov)]) if len(m) and ov.max() >= 0.4 else -1
            gt_match.append(j)
            for name, lo, hi in SIZE_BUCKETS:
                if lo <= g["size"] < hi:
                    det_hit[name][0] += j >= 0; det_hit[name][1] += 1
            det_hit["all"][0] += j >= 0; det_hit["all"][1] += 1
        gt_match = np.array(gt_match)
        persons = np.array([g["person"] for g in gt])
        log(f"  selfie search: {sum((persons == q).sum() >= 4 for q in set(persons))} people with 4+ labelled faces")
        for person in sorted(set(persons)):
            idx = np.flatnonzero(persons == person)
            if len(idx) < 4:
                continue
            q = np.array([gt[i]["size"] * (0.5 + gt[i]["frontal"]) * min(1.0, gt[i]["blur"] / 150) for i in idx])
            order = idx[np.argsort(-q)]
            picks = [order[0]] + [i for i in order[1:] if gt[i]["photo"] != gt[order[0]]["photo"]][:1]
            Q = []
            for i in picks:
                selfie_try += 1
                img = imread_any(gt[i]["photo"])
                e = selfie_print(img, gt[i]["box"], det, rec, rng) if img is not None else None
                if e is None:
                    selfie_fail += 1
                else:
                    Q.append(e)
            sel_photos = {pidx[gt[i]["photo"]] for i in picks}
            others = [i for i in range(len(gt)) if pidx[gt[i]["photo"]] not in sel_photos]
            y_face = np.array([persons[i] == person for i in others], int)
            pos_photos = {pidx[gt[i]["photo"]] for i in idx} - sel_photos
            for name, qs in (("1 selfie", Q[:1]), ("2 selfies", Q[:2])):
                if not qs or (name == "2 selfies" and len(Q) < 2):
                    sf = np.full(len(others), -1.0)
                    sp = np.full(len(ev["photos"]), -1.0)
                else:
                    Qm = np.stack(qs)
                    s_all = (E @ Qm.T).max(1) if len(E) else np.zeros(0)
                    if len(qs) > 1 and len(E):
                        mq = Qm.mean(0); mq /= np.linalg.norm(mq)
                        s_all = np.maximum(s_all, E @ mq)
                    sf = np.array([s_all[gt_match[i]] if gt_match[i] >= 0 else -1.0 for i in others])
                    sp = np.full(len(ev["photos"]), -1.0)
                    if len(E):
                        np.maximum.at(sp, photo_of, s_all)
                face_s[name][0].append(sf); face_s[name][1].append(y_face)
                keep = np.array([k for k in range(len(ev["photos"])) if k not in sel_photos])
                photo_s[name][0].append(sp[keep]); photo_s[name][1].append(np.array([k in pos_photos for k in keep], int))
    res = {"upload": {"photos": n_photos, "faces_found": n_faces, "faces_per_photo": n_faces / max(n_photos, 1),
                      "seconds_per_photo": t_up / max(n_photos, 1),
                      "labelled_faces_found": {k: (v[0] / max(v[1], 1), v[1]) for k, v in det_hit.items()}},
           "selfie": {"selfies_without_face": f"{selfie_fail}/{selfie_try}"}}
    for name in face_s:
        if face_s[name][0]:
            res["selfie"][f"faces | {name}"] = recall_at_precision(np.concatenate(face_s[name][0]),
                                                                   np.concatenate(face_s[name][1]))
            res["selfie"][f"photos | {name}"] = recall_at_precision(np.concatenate(photo_s[name][0]),
                                                                    np.concatenate(photo_s[name][1]))
    return res


# =========================================================================== report
def write_report(report: dict, out: Path, a):
    L = ["# Face model comparison", "",
         f"Held-out test clients of `{Path(a.run).name}`; detector mode: **{a.detector}**; "
         f"up to {a.max_photos or 'all'} photos per event. Numbers only.", "",
         "## 1. Photo upload: labelled faces found", "",
         "| Pipeline | all | " + " | ".join(b for b, *_ in SIZE_BUCKETS) + " | faces/photo | s/photo |",
         "|---|---|" + "---|" * len(SIZE_BUCKETS) + "---|---|"]
    for m, r in report.items():
        u = r["upload"]; h = u["labelled_faces_found"]
        cells = [f"{100 * h[k][0]:.1f}% ({h[k][1]})" if k in h else "-" for k in ["all"] + [b for b, *_ in SIZE_BUCKETS]]
        L.append(f"| {m} | " + " | ".join(cells) + f" | {u['faces_per_photo']:.1f} | {u['seconds_per_photo']:.2f} |")
    for level, title in (("faces", "2. Selfie match, per labelled face (main result)"),
                         ("photos", "3. Selfie match, whole photos as the guest sees them")):
        L += ["", f"## {title}", "", "| Pipeline | Selfies | R@P99 | R@P99.5 | R@P99.9 | AP |", "|---|---|---|---|---|---|"]
        for m, r in report.items():
            for name in ("1 selfie", "2 selfies"):
                v = r["selfie"].get(f"{level} | {name}")
                if v:
                    L.append(f"| {m} | {name} | " + " | ".join(f"{100 * v[k]:.1f}%" for k in ("R@P99", "R@P99.5", "R@P99.9", "AP")) + " |")
    L += ["", "Selfies where the model's detector found no face: " +
          ", ".join(f"{m} {r['selfie']['selfies_without_face']}" for m, r in report.items()), "",
          "R@P99.9 = share of the person's faces found while at most 1 in 1,000 results is someone else "
          "(the strict 'Your photos' setting). Detection labels come from YuNet, so 'faces found' slightly favours "
          "YuNet pipelines; photo-level precision counts unlabelled real appearances as mistakes for every model."]
    (out / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (out / "report.json").write_text(json.dumps(report, indent=1, default=float), encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", default=str(ML / "runs" / "round2"), help="training run whose TEST clients are used")
    p.add_argument("--models", default="ours,auraface,buffalo_l,antelopev2,adaface")
    p.add_argument("--detector", choices=["own", "facefinder", "scrfd"], default="own")
    p.add_argument("--scrfd-mirror", action="store_true", help="give SCRFD the mirror pass too (2x slower)")
    p.add_argument("--insightface-dir", default=str(ML / "models" / "insightface"))
    p.add_argument("--adaface-repo", default=str(ML / "third_party" / "AdaFace"))
    p.add_argument("--adaface-ckpt", default=None)
    p.add_argument("--max-photos", type=int, default=250, help="photos per test event (0 = all)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out", default=None)
    a = p.parse_args()
    out = Path(a.out) if a.out else ML / "runs" / ("compare-" + time.strftime("%Y%m%d-%H%M%S"))
    out.mkdir(parents=True, exist_ok=True)
    events = ground_truth(Path(a.run), a.max_photos, a.seed)
    if not events:
        sys.exit("No test events found: check --run (needs split.json and manifest.csv) and the builder cache.")
    log(f"Test events: {len(events)}, photos: {sum(len(e['photos']) for e in events.values())}, labelled faces: "
        f"{sum(len(e['faces']) for e in events.values())}, people: {len({f['person'] for e in events.values() for f in e['faces']})}")
    report = {}
    for m in [x.strip() for x in a.models.split(",") if x.strip()]:
        label, det, rec = build(m, a)
        log(f"=== {label}")
        t0 = time.time()
        r = evaluate(events, det, rec, a.seed)
        report[label] = r
        log(f"  done in {(time.time() - t0) / 60:.1f} min: found {100 * r['upload']['labelled_faces_found']['all'][0]:.1f}% "
            f"of labelled faces; 1 selfie R@P99.9 {100 * r['selfie'].get('faces | 1 selfie', {}).get('R@P99.9', float('nan')):.1f}%, "
            f"2 selfies {100 * r['selfie'].get('faces | 2 selfies', {}).get('R@P99.9', float('nan')):.1f}%")
        del det, rec
        gc.collect()
        if DEV == "cuda":
            torch.cuda.empty_cache()
        write_report(report, out, a)   # after every model, so a crash keeps what is done
    log(f"Report: {out / 'report.md'}")


if __name__ == "__main__":
    main()
