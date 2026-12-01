"""Recognition backbones and margin heads.

Backbones
  - auraface : AuraFace-v1 ResNet100 (Apache-2.0), ONNX converted to PyTorch so it can be fine-tuned.
  - mobilefacenet : small model trained from scratch (fast on CPU servers).
  - checkpoint : a model saved by train.py.

Heads (training only)
  - AdaFace : margin adapts to image quality (via feature norm). Good for blurry,
              dark and small faces, which are common at weddings.
  - ArcFace : classic additive angular margin.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


# --------------------------------------------------------------------------- preprocessing
def to_tensor(batch_bgr: list[np.ndarray] | np.ndarray) -> torch.Tensor:
    """List of 112x112 BGR uint8 crops -> float tensor N,3,112,112 in RGB, scaled to [-1, 1]."""
    arr = np.stack(batch_bgr) if isinstance(batch_bgr, list) else batch_bgr
    arr = arr[..., ::-1].astype(np.float32)  # BGR -> RGB
    arr = (arr - 127.5) / 127.5
    return torch.from_numpy(np.ascontiguousarray(arr.transpose(0, 3, 1, 2)))


# --------------------------------------------------------------------------- backbones
class OnnxBackbone(nn.Module):
    """Wrap an ONNX model converted with onnx2torch."""

    def __init__(self, onnx_path: str | Path):
        super().__init__()
        import onnx
        from onnx2torch import convert
        # load into memory first: passing a path makes onnx2torch use a temp file that Windows locks
        self.net = convert(onnx.load(str(onnx_path)))

    def forward(self, x):
        out = self.net(x)
        if isinstance(out, (list, tuple)):
            out = out[0]
        return out.flatten(1)


class _ConvBn(nn.Sequential):
    def __init__(self, i, o, k=1, s=1, p=0, g=1, act=True):
        layers = [nn.Conv2d(i, o, k, s, p, groups=g, bias=False), nn.BatchNorm2d(o)]
        if act:
            layers.append(nn.PReLU(o))
        super().__init__(*layers)


class _DepthWise(nn.Module):
    def __init__(self, i, o, s, g, residual):
        super().__init__()
        self.residual = residual
        self.block = nn.Sequential(
            _ConvBn(i, g), _ConvBn(g, g, 3, s, 1, g=g), _ConvBn(g, o, act=False)
        )

    def forward(self, x):
        y = self.block(x)
        return x + y if self.residual else y


class MobileFaceNet(nn.Module):
    """MobileFaceNet (Chen et al. 2018), ~1M params, 512-d embedding."""

    def __init__(self, emb: int = 512):
        super().__init__()
        def res(c, n, g):
            return nn.Sequential(*[_DepthWise(c, c, 1, g, True) for _ in range(n)])
        self.body = nn.Sequential(
            _ConvBn(3, 64, 3, 2, 1),
            _ConvBn(64, 64, 3, 1, 1, g=64),
            _DepthWise(64, 64, 2, 128, False), res(64, 4, 128),
            _DepthWise(64, 128, 2, 256, False), res(128, 6, 256),
            _DepthWise(128, 128, 2, 512, False), res(128, 2, 256),
            _ConvBn(128, 512),
            _ConvBn(512, 512, 7, 1, 0, g=512, act=False),
        )
        self.fc = nn.Linear(512, emb, bias=False)
        self.bn = nn.BatchNorm1d(emb)

    def forward(self, x):
        return self.bn(self.fc(self.body(x).flatten(1)))


def build_backbone(kind: str, path: str | Path | None = None) -> nn.Module:
    if kind == "auraface":
        return OnnxBackbone(path)
    if kind == "mobilefacenet":
        return MobileFaceNet()
    if kind == "checkpoint":
        ck = torch.load(path, map_location="cpu", weights_only=False)
        model = build_backbone(ck["kind"], ck.get("base_path"))
        model.load_state_dict(ck["state_dict"])
        return model
    raise ValueError(f"unknown backbone {kind}")


@torch.no_grad()
def embed(model: nn.Module, crops: list[np.ndarray], device: str, batch: int = 64, flip_tta: bool = True) -> np.ndarray:
    """Normalised embeddings for aligned 112x112 BGR crops (flip test-time augmentation optional)."""
    model.eval()
    outs = []
    for i in range(0, len(crops), batch):
        x = to_tensor(crops[i:i + batch]).to(device)
        with torch.autocast(device_type="cuda", enabled=device.startswith("cuda")):
            e = model(x).float()
            if flip_tta:
                e = e + model(torch.flip(x, dims=[3])).float()
        outs.append(F.normalize(e, dim=1).cpu().numpy())
    return np.concatenate(outs) if outs else np.zeros((0, 512), np.float32)


# --------------------------------------------------------------------------- heads
class _SubCenter(nn.Module):
    """Class weights with K sub-centres per person (Sub-center ArcFace, Deng et al., ECCV 2020).

    Each person gets K prototypes and a face only has to be close to the nearest one. Wrongly labelled
    faces (the automatic dataset builder is never perfect) gather in a minor sub-centre instead of pulling
    the person's main prototype away, and genuinely different looks (bridal make-up vs. a casual haldi
    photo) can each get their own. K = 1 is the ordinary single-prototype head.
    """

    def __init__(self, emb: int, n_cls: int, k: int = 1):
        super().__init__()
        self.n_cls, self.k = n_cls, max(1, int(k))
        self.W = nn.Parameter(torch.randn(emb, n_cls * self.k) * 0.01)

    def init_from_centroids(self, centroids: torch.Tensor):
        """Every sub-centre starts at the person's average face (plus a little noise so they can separate)."""
        with torch.no_grad():
            c = F.normalize(centroids, dim=1)
            if self.k > 1:
                c = c.repeat_interleave(self.k, dim=0)
                c = F.normalize(c + 0.02 * torch.randn_like(c), dim=1)
            self.W.copy_(c.t())

    def cosine(self, emb_normed: torch.Tensor, eps: float) -> torch.Tensor:
        cos = emb_normed @ F.normalize(self.W, dim=0)
        if self.k > 1:
            cos = cos.view(-1, self.n_cls, self.k).max(dim=2).values
        return cos.clamp(-1 + eps, 1 - eps)

    @torch.no_grad()
    def dominant_weights(self) -> torch.Tensor:
        """(n_cls, emb) normalised main prototype of each person (for reports and checks)."""
        W = F.normalize(self.W, dim=0).t().view(self.n_cls, self.k, -1)
        return W[:, 0]


class AdaFace(_SubCenter):
    """AdaFace: Quality Adaptive Margin for Face Recognition (Kim et al., CVPR 2022), optionally sub-centre."""

    def __init__(self, emb: int, n_cls: int, m: float = 0.4, h: float = 0.333, s: float = 64.0, t_alpha: float = 0.01,
                 k: int = 1):
        super().__init__(emb, n_cls, k)
        self.m, self.h, self.s, self.t_alpha = m, h, s, t_alpha
        self.eps = 1e-3
        self.register_buffer("batch_mean", torch.ones(1) * 20)
        self.register_buffer("batch_std", torch.ones(1) * 100)

    def forward(self, emb_normed, norms, label):
        cosine = self.cosine(emb_normed, self.eps)
        safe_norms = norms.clamp(0.001, 100).detach()
        with torch.no_grad():
            mean, std = safe_norms.mean(), safe_norms.std()
            self.batch_mean.mul_(1 - self.t_alpha).add_(self.t_alpha * mean)
            self.batch_std.mul_(1 - self.t_alpha).add_(self.t_alpha * std)
        scaler = ((safe_norms - self.batch_mean) / (self.batch_std + self.eps) * self.h).clamp(-1, 1)
        one_hot = torch.zeros_like(cosine).scatter_(1, label.view(-1, 1), 1.0)
        # angular part
        theta = cosine.acos()
        theta = (theta + one_hot * (-self.m * scaler)).clamp(self.eps, math.pi - self.eps)
        cosine = theta.cos()
        # additive part
        cosine = cosine - one_hot * (self.m + self.m * scaler)
        return cosine * self.s


class ArcFace(_SubCenter):
    def __init__(self, emb: int, n_cls: int, m: float = 0.5, s: float = 64.0, k: int = 1):
        super().__init__(emb, n_cls, k)
        self.m, self.s = m, s

    def forward(self, emb_normed, norms, label):
        cosine = self.cosine(emb_normed, 1e-7)
        theta = cosine.acos()
        one_hot = torch.zeros_like(cosine).scatter_(1, label.view(-1, 1), 1.0)
        target = (theta + self.m).clamp(max=math.pi).cos()
        return (one_hot * target + (1 - one_hot) * cosine) * self.s


def build_head(kind: str, emb: int, n_cls: int, m: float | None = None, subcenters: int = 1) -> nn.Module:
    cls = {"adaface": AdaFace, "arcface": ArcFace}[kind]
    kw = {"k": subcenters} if m is None else {"m": m, "k": subcenters}
    return cls(emb, n_cls, **kw)


# --------------------------------------------------------------------------- extra losses (hybrid training)
def multi_similarity_loss(emb: torch.Tensor, labels: torch.Tensor, alpha: float = 2.0, beta: float = 50.0,
                          base: float = 0.5, margin: float = 0.1) -> torch.Tensor:
    """Multi-Similarity loss (Wang et al., CVPR 2019) on normalised embeddings inside the batch.

    The classification head learns "which of the training people is this"; this pair loss works directly on
    face-to-face similarity, which is what guest search uses. Only informative pairs count: positives that
    are less similar than the hardest negative + margin, and negatives more similar than the easiest
    positive - margin. Needs several faces per person in the batch (the PK sampler gives that).
    """
    S = emb @ emb.t()
    same = labels[:, None] == labels[None, :]
    eye = torch.eye(len(labels), dtype=torch.bool, device=emb.device)
    pos_mask, neg_mask = same & ~eye, ~same
    losses = []
    for i in range(len(labels)):
        pos, neg = S[i][pos_mask[i]], S[i][neg_mask[i]]
        if len(pos) == 0 or len(neg) == 0:
            continue
        neg_keep = neg[neg + margin > pos.min()]
        pos_keep = pos[pos - margin < neg.max()]
        lp = torch.log1p(torch.exp(-alpha * (pos_keep - base)).sum()) / alpha if len(pos_keep) else S.new_zeros(())
        ln = torch.log1p(torch.exp(beta * (neg_keep - base)).sum()) / beta if len(neg_keep) else S.new_zeros(())
        losses.append(lp + ln)
    return torch.stack(losses).mean() if losses else S.new_zeros(())


def relational_kd_loss(student_emb: torch.Tensor, teacher_emb: torch.Tensor) -> torch.Tensor:
    """Similarity-structure distillation: the student's face-to-face similarity matrix should look like the
    original model's. Keeps how the base model arranges *unseen* people (guests are never training people)
    while point-wise distillation alone only keeps each face near its old position."""
    Ss, St = student_emb @ student_emb.t(), teacher_emb @ teacher_emb.t()
    off = ~torch.eye(len(Ss), dtype=torch.bool, device=Ss.device)
    return F.smooth_l1_loss(Ss[off], St[off], beta=0.1)


# --------------------------------------------------------------------------- weight-space ensembling
def average_state_dicts(states: list[dict], weights: list[float] | None = None) -> dict:
    """Weighted average of model weights (checkpoint "soup", Wortsman et al., ICML 2022). Integer buffers are
    taken from the first state."""
    weights = weights or [1.0 / len(states)] * len(states)
    out = {}
    for k, v in states[0].items():
        if torch.is_floating_point(v):
            out[k] = sum(w * s[k].float() for w, s in zip(weights, states)).to(v.dtype)
        else:
            out[k] = v.clone()
    return out


def interpolate_state_dicts(base: dict, tuned: dict, alpha: float) -> dict:
    """WiSE-FT (Wortsman et al., CVPR 2022): alpha * fine-tuned + (1 - alpha) * original weights. Usually more
    accurate and more robust than either end, at zero extra cost when searching."""
    return average_state_dicts([tuned, base], [alpha, 1.0 - alpha])


def save_checkpoint(path, model, kind, base_path, extra=None):
    torch.save({"kind": kind, "base_path": str(base_path) if base_path else None,
                "state_dict": model.state_dict(), **(extra or {})}, path)


def export_onnx(model: nn.Module, path: str | Path):
    import sys
    for s in (sys.stdout, sys.stderr):  # exporter prints emoji; Windows consoles default to cp1252
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    model = model.eval().cpu()
    dummy = torch.zeros(2, 3, 112, 112)
    torch.onnx.export(model, (dummy,), str(path), input_names=["input"], output_names=["embedding"],
                      dynamic_shapes=({0: torch.export.Dim("n", min=1, max=4096)},),
                      opset_version=18, verbose=False)


def cross_pose_loss(emb: torch.Tensor, labels: torch.Tensor, pose: torch.Tensor) -> torch.Tensor:
    """Side faces are pulled toward the same person's frontal faces in the batch (their mean, held fixed), so a
    profile shot lands next to the selfie. Frontal faces are not moved by this term."""
    side, front = pose == 1, pose == 0
    if not side.any() or not front.any():
        return emb.new_zeros(())
    same = labels.unsqueeze(1) == labels.unsqueeze(0)
    Mf = (same & front.unsqueeze(0)).float()          # row i: person i's frontal faces in this batch
    has = side & (Mf.sum(1) > 0)
    if not has.any():
        return emb.new_zeros(())
    c = torch.nn.functional.normalize(Mf[has] @ emb.detach(), dim=1)
    return (1 - (emb[has] * c).sum(1)).mean()
