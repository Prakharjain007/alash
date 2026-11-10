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
class AdaFace(nn.Module):
    """AdaFace: Quality Adaptive Margin for Face Recognition (Kim et al., CVPR 2022)."""

    def __init__(self, emb: int, n_cls: int, m: float = 0.4, h: float = 0.333, s: float = 64.0, t_alpha: float = 0.01):
        super().__init__()
        self.W = nn.Parameter(torch.randn(emb, n_cls) * 0.01)
        self.m, self.h, self.s, self.t_alpha = m, h, s, t_alpha
        self.eps = 1e-3
        self.register_buffer("batch_mean", torch.ones(1) * 20)
        self.register_buffer("batch_std", torch.ones(1) * 100)

    def init_from_centroids(self, centroids: torch.Tensor):
        with torch.no_grad():
            self.W.copy_(F.normalize(centroids, dim=1).t())

    def forward(self, emb_normed, norms, label):
        W = F.normalize(self.W, dim=0)
        cosine = (emb_normed @ W).clamp(-1 + self.eps, 1 - self.eps)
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


class ArcFace(nn.Module):
    def __init__(self, emb: int, n_cls: int, m: float = 0.5, s: float = 64.0):
        super().__init__()
        self.W = nn.Parameter(torch.randn(emb, n_cls) * 0.01)
        self.m, self.s = m, s

    def init_from_centroids(self, centroids: torch.Tensor):
        with torch.no_grad():
            self.W.copy_(F.normalize(centroids, dim=1).t())

    def forward(self, emb_normed, norms, label):
        W = F.normalize(self.W, dim=0)
        cosine = (emb_normed @ W).clamp(-1 + 1e-7, 1 - 1e-7)
        theta = cosine.acos()
        one_hot = torch.zeros_like(cosine).scatter_(1, label.view(-1, 1), 1.0)
        target = (theta + self.m).clamp(max=math.pi).cos()
        return (one_hot * target + (1 - one_hot) * cosine) * self.s


def build_head(kind: str, emb: int, n_cls: int, m: float | None = None) -> nn.Module:
    cls = {"adaface": AdaFace, "arcface": ArcFace}[kind]
    return cls(emb, n_cls) if m is None else cls(emb, n_cls, m=m)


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
