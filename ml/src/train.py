"""Fine-tune a face recognition model on your own folders and compare accuracy before/after.

Pipeline
  1. choose training folders (--data, repeatable, or --pick for a folder dialog); nested folders OK
  2. find the actual face in every photo (YuNet + tiling), align to 112x112, quality-filter, cache
  3. split by person into train / val / test (test people are never seen in training)
  4. measure the downloaded model (and optional SFace / Intel baselines) BEFORE training
  5. hybrid fine-tuning:
       AdaFace quality-adaptive margin loss            (learn your people, robust to blur/dark/small faces)
     + feature distillation to the frozen original     (keep what the base model already knows)
     + class-centroid head initialisation              (stable start, faster convergence)
     + progressive unfreezing, frozen BatchNorm, AMP, cosine LR with warm-up, early stopping
     + wedding-specific augmentation                   (low light, stage colour, veils, low-res, blur, JPEG)
     + optional synthetic data mix (Vec2Face HSFace, MIT) to avoid over-fitting a small dataset
  6. measure the fine-tuned model AFTER training on the same tests, export ONNX, write a report

Hybrid options (round 3), all chosen on validation weddings only:
  --subcenters 3      sub-centre margin head: wrong automatic labels and very different looks of one person
                      get their own prototype instead of corrupting the main one
  --pk 4 --pair-loss 0.5
                      P people x K faces per batch + Multi-Similarity pair loss, which trains face-to-face
                      similarity (what guest search uses) next to the classification head
  --cooccur-frac 0.5  half of each batch's people are photo-mates (same photo = guaranteed different people,
                      same light and camera): the hardest honest negatives
  --clean-kd          the frozen teacher sees the undamaged face, the student the dark/blurry/low-res one:
                      it learns to map bad photos to where a good photo of that person would be
  --rkd 2.0           relational distillation: keep the base model's face-to-face similarity structure
                      (guests are never training people, so this protects open-set accuracy)
  --soup 3            average the best 3 epochs' weights ("model soup") if that scores higher
  --wise 0.5,0.6,...  WiSE-FT: blend fine-tuned and original weights, keep the best blend on validation

Example
  python train.py --data "D:/wedding_faces" --base auraface --epochs 10
  python train.py --pick --lmdb ../data/vec2face/HSFaces/hsface10k.lmdb --lmdb-classes 2000
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import ConcatDataset, DataLoader, RandomSampler, WeightedRandomSampler

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from facetrain import data as D  # noqa: E402
from facetrain import evaluate as E  # noqa: E402
from facetrain import models as M  # noqa: E402

DEFAULTS = {
    "auraface": ML / "models" / "auraface" / "glintr100.onnx",
    "yunet": ML / "models" / "yunet.onnx",
    "sface": ML / "models" / "sface.onnx",
    "intel0095": ML / "models" / "intel0095.xml",
    "eval_dir": ML / "data" / "eval" / "data",
}


def log(msg):
    print(time.strftime("[%H:%M:%S] ") + msg, flush=True)


def parse():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_argument_group("data")
    g.add_argument("--data", action="append", default=[], help="training root folder (repeatable)")
    g.add_argument("--pick", action="store_true", help="choose training folders with a dialog")
    g.add_argument("--identity-depth", type=int, default=1, help="folder level that names the person")
    g.add_argument("--merge-names", action="store_true", help="same person name in different roots = same person")
    g.add_argument("--aligned", action="store_true", help="images are already aligned 112x112 face crops")
    g.add_argument("--min-face", type=int, default=32)
    g.add_argument("--min-images", type=int, default=2, help="people with fewer images are skipped")
    g.add_argument("--lmdb", default=None, help="optional synthetic HSFace LMDB to mix in")
    g.add_argument("--lmdb-classes", type=int, default=2000, help="how many synthetic people to mix in")
    g.add_argument("--val", type=float, default=0.1)
    g.add_argument("--test", type=float, default=0.1)
    g.add_argument("--split-mode", choices=["identity", "group", "images"], default="identity",
                   help="identity: unseen people; group: unseen top-level folders (whole weddings); images: closed-set")
    g = p.add_argument_group("model")
    g.add_argument("--base", choices=["auraface", "mobilefacenet", "checkpoint"], default="auraface")
    g.add_argument("--base-path", default=None)
    g.add_argument("--head", choices=["adaface", "arcface"], default="adaface")
    g.add_argument("--subcenters", type=int, default=1, help="prototypes per person in the margin head (3 = noise-robust)")
    g = p.add_argument_group("training")
    g.add_argument("--epochs", type=int, default=10)
    g.add_argument("--batch", type=int, default=32)
    g.add_argument("--accum", type=int, default=2, help="gradient accumulation steps")
    g.add_argument("--lr", type=float, default=3e-5, help="backbone learning rate (pretrained)")
    g.add_argument("--head-lr", type=float, default=1e-3)
    g.add_argument("--wd", type=float, default=5e-4)
    g.add_argument("--warmup", type=float, default=0.5, help="warm-up epochs")
    g.add_argument("--freeze", type=float, default=0.6, help="fraction of backbone layers frozen at start")
    g.add_argument("--unfreeze-epoch", type=int, default=3, help="epoch at which frozen part is halved")
    g.add_argument("--kd", type=float, default=1.0, help="distillation weight (0 = off)")
    g.add_argument("--aug", type=float, default=1.0, help="augmentation strength 0..1.5")
    g.add_argument("--steps-per-epoch", type=int, default=0, help="0 = full pass")
    g.add_argument("--balance", action="store_true", help="class-balanced sampling")
    g.add_argument("--hard-weight", type=float, default=0.0,
                   help="oversample weak-spot faces (dark, side angle, soft focus, medium size): weight 1 + w per condition")
    g.add_argument("--patience", type=int, default=3)
    g.add_argument("--pk", type=int, default=0, help="faces per person in each batch (PK sampling); 0 = off")
    g.add_argument("--pair-loss", type=float, default=0.0, help="Multi-Similarity pair loss weight (needs --pk)")
    g.add_argument("--cooccur-frac", type=float, default=0.0,
                   help="share of each PK batch drawn as people from the same photos (hard negatives)")
    g.add_argument("--side-weight", type=float, default=0.0,
                   help="extra sampling weight for side faces (frontal score < 0.5), on top of --hard-weight")
    g.add_argument("--pose-loss", type=float, default=0.0,
                   help="cross-pose loss weight: pull side faces toward the same person's frontal faces (needs --pk)")
    g.add_argument("--clean-kd", action="store_true", help="teacher embeds the undamaged crop (student: augmented)")
    g.add_argument("--rkd", type=float, default=0.0, help="relational (similarity-matrix) distillation weight")
    g.add_argument("--soup", type=int, default=0, help="average the best N epochs if it scores higher (0 = off)")
    g.add_argument("--wise", default="", help="comma list of blend weights for WiSE-FT, e.g. 0.5,0.6,0.7,0.8,0.9")
    g.add_argument("--attr-cache", default=str(ML / "cache" / "build"),
                   help="dataset builder cache (face attributes and photos, for weak-spot and photo-mate sampling)")
    g.add_argument("--llrd", type=float, default=0.6, help="layer-wise LR decay per backbone quarter (1 = off)")
    g.add_argument("--ema", type=float, default=0.999, help="EMA decay of weights for evaluation (0 = off)")
    g.add_argument("--margin-m", type=float, default=0.4, help="AdaFace/ArcFace margin")
    g.add_argument("--auto", action="store_true", help="pick the largest batch that fits the GPU")
    g.add_argument("--effective-batch", type=int, default=128, help="target batch x accumulation with --auto")
    g.add_argument("--resume", action="store_true", help="continue from last.pt in --out")
    g.add_argument("--trial", action="store_true", help="tuning trial: skip baselines/export, write trial.json")
    g.add_argument("--workers", type=int, default=4)
    g.add_argument("--seed", type=int, default=42)
    g = p.add_argument_group("evaluation / output")
    g.add_argument("--eval-sets", default="lfw,cfp_fp,agedb_30,calfw,cplfw")
    g.add_argument("--eval-limit", type=int, default=0, help="pairs per public set (0 = all)")
    g.add_argument("--compare", default="sface,intel0095", help="extra baselines to report ('' = none)")
    g.add_argument("--out", default=None, help="run folder (default runs/<timestamp>)")
    g.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    g.add_argument("--eval-only", action="store_true", help="only measure models, no training")
    return p.parse_args()


# --------------------------------------------------------------------------- helpers
def set_seed(s):
    random.seed(s); np.random.seed(s); torch.manual_seed(s)


def backbone_params(model):
    return [p for n, p in model.named_parameters()]


def apply_freeze(model, frac):
    ps = backbone_params(model)
    k = int(len(ps) * frac)
    for i, p in enumerate(ps):
        p.requires_grad = i >= k
    return sum(p.numel() for p in ps if p.requires_grad)


def freeze_bn(model):
    for m in model.modules():
        if isinstance(m, nn.modules.batchnorm._BatchNorm) or "BatchNorm" in type(m).__name__:
            m.eval()


@torch.no_grad()
def class_centroids(model, ds, n_cls, device, per_class=8, batch=64):
    """Mean embedding per class (labels local to this dataset) from un-augmented images."""
    model.eval()
    idx_by = defaultdict(list)
    labels = [l for _, l in ds.items] if hasattr(ds, "items") else ds.labels
    for i, l in enumerate(labels):
        if len(idx_by[l]) < per_class:
            idx_by[l].append(i)
    sums = torch.zeros(n_cls, 512)
    flat = [(i, l) for l, v in idx_by.items() for i in v]
    was_train, ds.train = ds.train, False
    try:
        for s in range(0, len(flat), batch):
            chunk = flat[s:s + batch]
            x = torch.stack([ds[i][0] for i, _ in chunk]).to(device)
            with torch.autocast("cuda", enabled=device.startswith("cuda")):
                e = F.normalize(model(x).float(), dim=1).cpu()
            for (_, l), v in zip(chunk, e):
                sums[l] += v
    finally:
        ds.train = was_train
    return sums


def make_embedder(model, device):
    return E.TorchEmbedder(model, device)


def val_score(v: dict) -> tuple[float, str]:
    """Validation score: favours the strict, privacy-safe operating points guest search uses."""
    t3 = v.get("tar@far=0.001", v.get("tar@far=0.01", 0.0))
    t4 = v.get("tar@far=0.0001", t3)
    score = 0.45 * t3 + 0.35 * t4 + 0.2 * v.get("accuracy", 0)
    return score, f"acc={v.get('accuracy', 0)*100:.2f}% TAR@1e-3={t3:.4f} TAR@1e-4={t4:.4f} score={score:.4f}"


def measure(name, embedder, args, test_rows, results):
    log(f"Measuring: {name}")
    sets = [s for s in args.eval_sets.split(",") if s]
    r = {"public": E.eval_public(embedder, str(DEFAULTS["eval_dir"]), sets, args.eval_limit or None, log=log)}
    if test_rows:
        r["custom"] = E.eval_custom(embedder, test_rows, log=log)
    results[name] = r
    return r


def check_conversion(onnx_path, torch_model, device):
    """Make sure the ONNX->PyTorch conversion gives the same embeddings as the original file."""
    import onnxruntime as ort
    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    x = torch.randn(2, 3, 112, 112)
    ref = sess.run(None, {sess.get_inputs()[0].name: x.numpy()})[0]
    torch_model.eval()
    with torch.no_grad():
        out = torch_model(x.to(device)).float().cpu().numpy()
    cos = (F.normalize(torch.tensor(ref), dim=1) * F.normalize(torch.tensor(out), dim=1)).sum(1)
    log(f"Conversion check (ONNX vs PyTorch cosine, should be ~1.0): {cos.tolist()}")
    return float(cos.min())


# --------------------------------------------------------------------------- main
def main():
    args = parse()
    set_seed(args.seed)
    out = Path(args.out) if args.out else ML / "runs" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    (out / "args.json").write_text(json.dumps(vars(args), indent=2, default=str))
    dev = args.device
    log(f"Run folder: {out}   device: {dev}")

    base_path = args.base_path or (DEFAULTS["auraface"] if args.base == "auraface" else None)
    base = M.build_backbone(args.base, base_path).to(dev)
    pretrained = args.base in ("auraface", "checkpoint")
    if args.base == "auraface":
        check_conversion(base_path, base, dev)

    # ---------------- 1-3: data
    roots = list(args.data)
    if args.pick:
        roots += D.pick_folders_dialog()
    rows, split = [], {"train": [], "val": [], "test": []}
    if roots:
        log(f"Training folders: {roots}")
        ids = D.scan_folders(roots, args.identity_depth, args.merge_names)
        log(f"Found {len(ids)} people, {sum(len(v) for v in ids.values())} images")
        embedder_for_groups = make_embedder(base, dev) if pretrained else None
        rows = D.prepare(ids, str(ML / "cache" / "crops"), str(DEFAULTS["yunet"]), embedder_for_groups,
                         already_aligned=args.aligned, min_face=args.min_face, log=log)
        if rows:
            D.write_manifest(rows, str(out / "manifest.csv"))
        split = D.split_identities(rows, args.val, args.test, args.min_images, args.seed, args.split_mode)
        D.save_split(split, str(out / "split.json"))
        log("Split (face crops): " + ", ".join(f"{k}={len(v)}" for k, v in split.items()))
    elif not args.lmdb and not args.eval_only:
        sys.exit("No training data: give --data, --pick or --lmdb")

    # ---------------- 4: before
    results = {}
    base_name = {"auraface": "AuraFace-v1 (downloaded)", "mobilefacenet": "MobileFaceNet (untrained)",
                 "checkpoint": "Checkpoint (before)"}[args.base]
    if pretrained and not args.trial:
        measure(base_name, make_embedder(base, dev), args, split["test"], results)
    for extra in [c for c in args.compare.split(",") if c and not args.trial]:
        try:
            emb = E.SFaceEmbedder(DEFAULTS["sface"]) if extra == "sface" else E.OpenVinoEmbedder(DEFAULTS["intel0095"])
            measure({"sface": "OpenCV SFace", "intel0095": "Intel 0095"}[extra], emb, args, split["test"], results)
        except Exception as ex:  # baseline is optional
            log(f"  baseline {extra} skipped: {ex}")
    if not args.trial:
        E.write_report(results, str(out / "report.md"), str(out / "report.json"), "Before training.")
    if args.eval_only:
        log(f"Done (eval only). Report: {out / 'report.md'}")
        return

    # ---------------- 5: training
    id_list = sorted({r["identity"] for r in split["train"]})
    id_map = {k: i for i, k in enumerate(id_list)}
    datasets, n_cls = [], len(id_list)
    if split["train"]:
        datasets.append(D.CropDataset([(r["crop"], id_map[r["identity"]]) for r in split["train"]], True, args.aug,
                                      with_clean=args.clean_kd))
    if args.lmdb:
        log(f"Indexing synthetic data {args.lmdb} (first {args.lmdb_classes} people)...")
        syn = D.LmdbFaceDataset(args.lmdb, label_offset=n_cls, max_classes=args.lmdb_classes, aug_strength=args.aug,
                                with_clean=args.clean_kd)
        datasets.append(syn)
        n_cls += syn.num_classes
        log(f"  synthetic images: {len(syn)}  people: {syn.num_classes}")
    train_ds = ConcatDataset(datasets)
    log(f"Training on {len(train_ds)} images of {n_cls} people")

    head = M.build_head(args.head, 512, n_cls, args.margin_m, args.subcenters).to(dev)
    if pretrained:
        log("Initialising head from class centroids...")
        cents = torch.zeros(n_cls, 512)
        for ds in datasets:
            if isinstance(ds, D.CropDataset):
                cents[:len(id_list)] = class_centroids(base, ds, len(id_list), dev)
            else:
                cents[ds.offset:ds.offset + ds.num_classes] = class_centroids(base, ds, ds.num_classes, dev)
        missing = cents.norm(dim=1) == 0
        cents[missing] = torch.randn(int(missing.sum()), 512)
        head.init_from_centroids(cents.to(dev))

    teacher = None
    base_state = {k: v.detach().cpu().clone() for k, v in base.state_dict().items()} if pretrained else None
    if pretrained and (args.kd > 0 or args.rkd > 0):
        teacher = copy.deepcopy(base).eval()
        for p in teacher.parameters():
            p.requires_grad = False
    student = base
    frozen = args.freeze if pretrained else 0.0
    trainable = apply_freeze(student, frozen)
    log(f"Trainable backbone params: {trainable/1e6:.1f}M (frozen fraction {frozen})")

    if dev.startswith("cuda"):
        torch.backends.cudnn.benchmark = True          # fastest conv algorithms for the fixed 112x112 input
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True

    def make_optimizer():
        """AdamW + layer-wise LR decay: early (generic) layers move slowly, later layers adapt faster."""
        bb = [p for p in student.parameters() if p.requires_grad]
        base_lr = args.lr if pretrained else args.head_lr
        groups, chunks = [], 4
        for c in range(chunks):
            part = bb[c * len(bb) // chunks:(c + 1) * len(bb) // chunks]
            if part:
                lr = base_lr * args.llrd ** (chunks - 1 - c)
                groups.append({"params": part, "lr": lr, "base_lr": lr})
        groups.append({"params": list(head.parameters()), "lr": args.head_lr, "base_lr": args.head_lr,
                       "weight_decay": 0.0})
        return torch.optim.AdamW(groups, weight_decay=args.wd)

    # largest batch that fits the GPU (with headroom for later unfreezing), then accumulate to the target batch
    if args.auto and dev.startswith("cuda"):
        apply_freeze(student, frozen / 2 if pretrained else 0.0)   # probe at the most memory-hungry stage
        probe = make_optimizer()
        for b in (128, 96, 64, 48, 32, 24, 16, 12, 8):
            try:
                x = torch.randn(b, 3, 112, 112, device=dev)
                y = torch.randint(0, n_cls, (b,), device=dev)
                with torch.autocast("cuda"):
                    f = student(x).float()
                    nr = f.norm(dim=1, keepdim=True)
                    loss = F.cross_entropy(head(f / nr, nr, y), y)
                    if teacher is not None:
                        with torch.no_grad():
                            teacher(x)
                loss.backward()
                probe.zero_grad(set_to_none=True)
                del x, y, f, nr, loss
                torch.cuda.empty_cache()
                step = max(4, args.pk)                     # PK batches: a whole number of people
                args.batch = max(2 * step, int(b * (0.7 if args.clean_kd else 0.8)) // step * step)
                break
            except torch.OutOfMemoryError:
                probe.zero_grad(set_to_none=True)
                torch.cuda.empty_cache()
        del probe
        torch.cuda.empty_cache()
        apply_freeze(student, frozen)
        args.accum = max(1, round(args.effective_batch / args.batch))
        log(f"Auto batch: {args.batch} x {args.accum} accumulation = effective {args.batch * args.accum}")

    _att: dict = {}

    def train_attrs():
        """Face attributes of the real training faces, from the dataset builder's cache (matched by face id)."""
        if not _att:
            import json as _json
            ids = {Path(r["source"]).stem for r in split["train"]}
            for f in Path(args.attr_cache).glob("*/faces.jsonl"):
                with open(f, encoding="utf-8") as fh:
                    for line in fh:
                        r = _json.loads(line)
                        if r.get("id") in ids:
                            _att[r["id"]] = r
        return _att

    def pose_flags(n_total):
        """1 side face, 0 frontal, -1 unknown (synthetic faces and faces missing from the cache)."""
        att = train_attrs()
        flags = []
        for r in split["train"]:
            a = att.get(Path(r["source"]).stem)
            flags.append(-1 if a is None else int(a["frontal"] < 0.5))
        return flags + [-1] * (n_total - len(flags))

    def hard_weights():
        """Weak spots found by eval_pipeline.py: dark, side-angle, soft and 64-128 px faces get sampled more."""
        att = train_attrs()
        w, counts = [], np.zeros(4)
        for r in split["train"]:
            a = att.get(Path(r["source"]).stem)
            flags = np.array([a["bright"] < 80, a["frontal"] < 0.5, a["blur"] < 150, 64 <= a["size"] < 128])                 if a else np.zeros(4, bool)
            counts += flags
            w.append(1.0 + args.hard_weight * flags.sum() + args.side_weight * flags[1])
        log(f"  weak-spot sampling: dark {int(counts[0])}, side {int(counts[1])}, soft {int(counts[2])}, "
            f"medium-size {int(counts[3])} of {len(w)} real faces (x{1 + args.hard_weight:.1f} per condition)")
        return w

    all_labels = []
    for ds in datasets:
        all_labels += [l for _, l in ds.items] if isinstance(ds, D.CropDataset) else [l + ds.offset for l in ds.labels]
    batch_sampler = None
    if args.pk > 0:
        P = max(2, args.batch // args.pk)
        args.batch = P * args.pk
        w = None
        if (args.hard_weight > 0 or args.side_weight > 0) and split["train"]:
            w = np.ones(len(all_labels))
            w[:len(split["train"])] = hard_weights()
        cooc = {}
        if args.cooccur_frac > 0 and split["train"]:
            cooc = D.cooccurrence(split["train"], id_map, Path(args.attr_cache).glob("*/faces.jsonl"))
            log(f"  photo-mates: {len(cooc)} of {len(id_list)} training people share photos with others")
        n_batches = args.steps_per_epoch or max(1, len(all_labels) // args.batch)
        pose = pose_flags(len(train_ds)) if args.pose_loss > 0 and split["train"] else None
        if pose is not None:
            pf = np.array(pose)
            log(f"  cross-pose: {int((pf == 1).sum())} side and {int((pf == 0).sum())} frontal real faces; "
                f"people with both get one of each in every batch")
            train_ds = D.PoseTagged(train_ds, pose)
        batch_sampler = D.PKBatchSampler(all_labels, P, args.pk, n_batches, cooc, args.cooccur_frac, w, args.seed,
                                         pose)
        log(f"  PK batches: {P} people x {args.pk} faces = {args.batch}, {n_batches} per epoch")
        sampler = None
    elif args.balance or args.hard_weight > 0 or args.side_weight > 0:
        labels = []
        for ds in datasets:
            labels += [l for _, l in ds.items] if isinstance(ds, D.CropDataset) else [l + ds.offset for l in ds.labels]
        cnt = np.bincount(labels)
        w = 1.0 / np.sqrt(cnt[labels]) if args.balance else np.ones(len(labels))
        if (args.hard_weight > 0 or args.side_weight > 0) and split["train"]:
            hw = hard_weights()
            w[:len(hw)] *= np.array(hw)
        n = args.steps_per_epoch * args.batch if args.steps_per_epoch else len(labels)
        sampler = WeightedRandomSampler(torch.tensor(w, dtype=torch.double), n, replacement=True)
    else:
        n = args.steps_per_epoch * args.batch if args.steps_per_epoch else len(train_ds)
        sampler = RandomSampler(train_ds, replacement=bool(args.steps_per_epoch), num_samples=n)

    batch = args.batch
    if batch_sampler is not None:
        loader = DataLoader(train_ds, batch_sampler=batch_sampler, num_workers=args.workers,
                            pin_memory=dev.startswith("cuda"), persistent_workers=args.workers > 0)
    else:
        loader = DataLoader(train_ds, batch_size=batch, sampler=sampler, num_workers=args.workers,
                            pin_memory=dev.startswith("cuda"), drop_last=True, persistent_workers=args.workers > 0)
    opt = make_optimizer()
    scaler = torch.amp.GradScaler("cuda", enabled=dev.startswith("cuda"))
    steps_per_ep = max(1, len(loader) // args.accum)
    steps_total = args.epochs * steps_per_ep
    warm = max(1, int(args.warmup * steps_per_ep))

    def lr_factor(step):  # linear warm-up, then cosine decay to 1% - one curve for the whole run
        if step < warm:
            return (step + 1) / warm
        return 0.01 + 0.99 * 0.5 * (1 + math.cos(math.pi * min(1.0, (step - warm) / max(1, steps_total - warm))))

    # EMA of weights: a smoothed copy that usually generalises better than the last step
    ema = None
    if args.ema > 0:
        from torch.optim.swa_utils import AveragedModel, get_ema_multi_avg_fn
        ema = AveragedModel(student, multi_avg_fn=get_ema_multi_avg_fn(args.ema), use_buffers=True)

    val_rows = split["val"]
    best, best_ep, bad, start_ep, gstep = -1.0, -1, 0, 0, 0
    ck_path, last_path = out / "best.pt", out / "last.pt"
    if args.resume and last_path.exists():
        ck = torch.load(last_path, map_location=dev, weights_only=False)
        frozen = ck["frozen"]
        apply_freeze(student, frozen)
        student.load_state_dict(ck["student"]); head.load_state_dict(ck["head"])
        opt = make_optimizer(); opt.load_state_dict(ck["opt"]); scaler.load_state_dict(ck["scaler"])
        if ema is not None and ck.get("ema"):
            ema.load_state_dict(ck["ema"])
        best, best_ep, bad, start_ep, gstep = ck["best"], ck["best_ep"], ck["bad"], ck["epoch"] + 1, ck["gstep"]
        log(f"Resumed from epoch {start_ep} (best so far {best:.4f})")
    t_run = time.time()
    top: list = []
    for ep in range(start_ep, args.epochs):
        if pretrained and ep == args.unfreeze_epoch and frozen > 0:
            frozen = frozen / 2
            trainable = apply_freeze(student, frozen)
            opt = make_optimizer()
            log(f"Unfroze more layers: trainable {trainable/1e6:.1f}M")
        student.train()
        head.train()
        if pretrained:
            freeze_bn(student)
        t0, tot, tot_ce, tot_kd, tot_pair, nb = time.time(), 0.0, 0.0, 0.0, 0.0, 0
        opt.zero_grad(set_to_none=True)
        for it, b_ in enumerate(loader):
            x, y = b_[0], b_[-1]
            x_clean = b_[1] if args.clean_kd else None
            pose_b = b_[-2].to(dev, non_blocking=True) if isinstance(train_ds, D.PoseTagged) else None
            if it % args.accum == 0:
                f_lr = lr_factor(gstep)
                for g_ in opt.param_groups:
                    g_["lr"] = g_["base_lr"] * f_lr
            x, y = x.to(dev, non_blocking=True), y.to(dev, non_blocking=True)
            if x_clean is not None:
                x_clean = x_clean.to(dev, non_blocking=True)
            with torch.autocast("cuda", enabled=dev.startswith("cuda")):
                feat = student(x).float()
                norms = feat.norm(dim=1, keepdim=True)
                emb = feat / norms.clamp(min=1e-6)
                logits = head(emb, norms, y)
                ce = F.cross_entropy(logits, y, label_smoothing=0.0)
                kd = torch.zeros((), device=dev)
                rkd = torch.zeros((), device=dev)
                if teacher is not None:
                    with torch.no_grad():   # clean-teacher: the undamaged face says where this face belongs
                        t = F.normalize(teacher(x_clean if x_clean is not None else x).float(), dim=1)
                    if args.kd > 0:
                        kd = (1 - (emb * t).sum(1)).mean()
                    if args.rkd > 0:
                        rkd = M.relational_kd_loss(emb, t)
                pair = M.multi_similarity_loss(emb, y) if args.pair_loss > 0 else torch.zeros((), device=dev)
                xpose = M.cross_pose_loss(emb, y, pose_b) if pose_b is not None else torch.zeros((), device=dev)
                loss = (ce + args.kd * kd + args.rkd * rkd + args.pair_loss * pair + args.pose_loss * xpose) / args.accum
            scaler.scale(loss).backward()
            if (it + 1) % args.accum == 0:
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(list(student.parameters()) + list(head.parameters()), 5.0)
                scaler.step(opt)
                scaler.update()
                opt.zero_grad(set_to_none=True)
                gstep += 1
                if ema is not None:
                    ema.update_parameters(student)
            tot += loss.item() * args.accum; tot_ce += ce.item(); tot_kd += float(kd); tot_pair += float(pair); nb += 1
            if it % 50 == 0:
                rate = nb * batch / (time.time() - t0)
                left = ((args.epochs - ep) * len(loader) - it) * batch / max(rate, 1e-6)
                log(f"ep {ep+1}/{args.epochs} it {it}/{len(loader)} loss={tot/nb:.3f} ce={tot_ce/nb:.3f} "
                    f"kd={tot_kd/nb:.4f} rkd={float(rkd):.4f} pair={tot_pair/nb:.4f} {rate:.0f} img/s  "
                    f"~{left/3600:.1f}h left (max)")
        # validation (on the EMA weights when enabled) - score favours the strict, privacy-safe setting
        eval_model = ema.module if ema is not None else student
        if val_rows:
            v = E.eval_custom(make_embedder(eval_model, dev), val_rows, log=lambda m: None)["verification"]
            score, txt = val_score(v)
            log(f"epoch {ep+1}: val {txt}")
        else:
            pub = E.eval_public(make_embedder(eval_model, dev), str(DEFAULTS["eval_dir"]), ["cplfw", "cfp_fp"], 2000,
                                log=lambda m: None)
            score = float(np.mean([r["accuracy"] for r in pub.values()])) if pub else 0.0
            log(f"epoch {ep+1}: CPLFW/CFP-FP (2000 pairs) acc={score*100:.2f}%")
        if args.soup > 1:   # keep the best N epochs' weights (on the CPU) for the soup
            top.append((score, ep, {k: v.detach().cpu().clone() for k, v in eval_model.state_dict().items()}))
            top.sort(key=lambda t_: -t_[0])
            del top[args.soup:]
        if score > best:
            best, best_ep, bad = score, ep, 0
            M.save_checkpoint(ck_path, eval_model, args.base, base_path, {"epoch": ep, "score": score})
            log("  saved new best checkpoint")
        else:
            bad += 1
        torch.save({"student": student.state_dict(), "head": head.state_dict(), "opt": opt.state_dict(),
                    "scaler": scaler.state_dict(), "ema": ema.state_dict() if ema is not None else None,
                    "epoch": ep, "gstep": gstep, "best": best, "best_ep": best_ep, "bad": bad, "frozen": frozen},
                   last_path)
        if bad >= args.patience:
            log("Early stopping (no improvement).")
            break
    log(f"Training time: {(time.time() - t_run)/60:.1f} min")
    if args.trial:
        (out / "trial.json").write_text(json.dumps({"best_score": best, "best_epoch": best_ep + 1,
                                                    "minutes": (time.time() - t_run) / 60}), encoding="utf-8")
        log(f"Trial done: best score {best:.4f}")
        return

    # ---------------- 5b: weight-space ensembling (soup, WiSE-FT), chosen on validation weddings only
    ft = M.build_backbone("checkpoint", ck_path).to(dev)
    best_name = f"Fine-tuned (best epoch {best_ep+1})"
    final_name, final_score = best_name, best
    choice = {"best_epoch": best_ep + 1, "best_score": best}

    def score_state(state):
        ft.load_state_dict(state)
        v = E.eval_custom(make_embedder(ft, dev), val_rows, log=lambda m: None)["verification"]
        return val_score(v)

    tuned_state = {k: v.detach().cpu().clone() for k, v in ft.state_dict().items()}
    if val_rows and args.soup > 1 and len(top) > 1:
        soup = M.average_state_dicts([t_[2] for t_ in top])
        sc, txt = score_state(soup)
        log(f"Soup of epochs {[t_[1] + 1 for t_ in top]}: val {txt}")
        choice["soup"] = {"epochs": [t_[1] + 1 for t_ in top], "score": sc}
        if sc > final_score:
            tuned_state, final_score = soup, sc
            final_name = f"Soup of epochs {'+'.join(str(t_[1] + 1) for t_ in top)}"
    del top
    if val_rows and args.wise and base_state is not None:
        best_a, wise_scores = 1.0, {}
        for a_ in sorted({float(x_) for x_ in args.wise.split(",") if x_.strip()}):
            if not 0.0 < a_ < 1.0:
                continue
            sc, txt = score_state(M.interpolate_state_dicts(base_state, tuned_state, a_))
            wise_scores[a_] = sc
            log(f"WiSE-FT blend {a_:.2f} x fine-tuned: val {txt}")
            if sc > final_score:
                best_a, final_score = a_, sc
        choice["wise"] = {"scores": wise_scores, "chosen_alpha": best_a}
        if best_a < 1.0:
            tuned_state = M.interpolate_state_dicts(base_state, tuned_state, best_a)
            final_name = f"{final_name}, blended {best_a:.2f} with the base model (WiSE-FT)"
    ft.load_state_dict(tuned_state)
    final_path = out / "final.pt"
    M.save_checkpoint(final_path, ft, args.base, base_path, {"epoch": best_ep, "score": final_score})
    (out / "final_choice.json").write_text(json.dumps({"name": final_name, "val_score": final_score, **choice},
                                                      indent=1, default=str), encoding="utf-8")
    log(f"Final model: {final_name} (val score {final_score:.4f}) -> {final_path}")

    # ---------------- 6: after (test weddings, first look)
    if final_name != best_name:
        best_only = M.build_backbone("checkpoint", ck_path).to(dev)
        measure(best_name, make_embedder(best_only, dev), args, split["test"], results)
        del best_only
    measure(final_name if final_name != best_name else best_name, make_embedder(ft, dev), args, split["test"], results)
    try:
        M.export_onnx(ft, out / "finetuned.onnx")
        log(f"Exported ONNX of the final model: {out / 'finetuned.onnx'}")
    except Exception as ex:
        log(f"ONNX export failed (checkpoint still usable): {ex}")
    notes = (f"Base: {args.base}. Head: {args.head} x{args.subcenters} sub-centres. KD {args.kd}, RKD {args.rkd}, "
             f"clean teacher {args.clean_kd}, pair loss {args.pair_loss} (PK {args.pk}, photo-mates {args.cooccur_frac}). "
             f"Final: {final_name}. Epochs run: {ep+1}. "
             f"Training images: {len(train_ds)}, people: {n_cls}. Split mode: {args.split_mode}.")
    E.write_report(results, str(out / "report.md"), str(out / "report.json"), notes)
    log(f"Done. Report: {out / 'report.md'}")


if __name__ == "__main__":
    main()
