"""Faceprints: fine-tuned AuraFace (or the base model) with mirror averaging."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from facetrain.models import build_backbone, to_tensor

from .config import ML, PipeConfig


def brighten(crop: np.ndarray, target: float = 125.0) -> np.ndarray:
    """Gamma + local contrast (CLAHE on luminance) for dark faces: sangeet / mandap at night."""
    import cv2
    g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    m = max(float(g.mean()), 1.0)
    gamma = float(np.clip(np.log(target / 255.0) / np.log(m / 255.0), 0.4, 1.0))
    lut = (np.linspace(0, 1, 256) ** gamma * 255).astype(np.uint8)
    out = cv2.LUT(crop, lut)
    lab = cv2.cvtColor(out, cv2.COLOR_BGR2LAB)
    lab[..., 0] = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4)).apply(lab[..., 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


class Embedder:
    def __init__(self, cfg: PipeConfig, model: str | None = None):
        model = model or cfg.recog_model
        self.device = cfg.resolved_device()
        if model == "auraface":
            net = build_backbone("auraface", ML / "models" / "auraface" / "glintr100.onnx")
            self.tag = "auraface"
        else:
            net = build_backbone("checkpoint", model)
            self.tag = "ft_" + Path(model).parent.name
        self.net = net.to(self.device).eval()
        self.low_light = cfg.low_light_tta
        self.dark_below = cfg.dark_below

    @torch.no_grad()
    def __call__(self, crops: list[np.ndarray], batch: int = 32) -> tuple[np.ndarray, np.ndarray]:
        """-> (normalised mirror-averaged faceprints (n,512), raw feature norms (n,))."""
        if not crops:
            return np.zeros((0, 512), np.float32), np.zeros(0, np.float32)
        E, N = self._embed(crops, batch)
        if self.low_light:   # dark faces: average with a brightened copy (both mirror-averaged)
            import cv2
            dark = [i for i, c in enumerate(crops)
                    if cv2.cvtColor(c, cv2.COLOR_BGR2GRAY)[20:100, 20:92].mean() < self.dark_below]
            if dark:
                E2, _ = self._embed([brighten(crops[i]) for i in dark], batch)
                E[dark] = E[dark] + E2
                E[dark] /= np.linalg.norm(E[dark], axis=1, keepdims=True)
        return E, N

    @torch.no_grad()
    def _embed(self, crops, batch):
        embs, norms = [], []
        for i in range(0, len(crops), batch):
            x = to_tensor(crops[i:i + batch]).to(self.device)
            with torch.autocast("cuda", enabled=self.device.startswith("cuda")):
                f = self.net(x).float()
                f2 = self.net(torch.flip(x, dims=[3])).float()
            norms.append(f.norm(dim=1).cpu().numpy())
            embs.append(F.normalize(f + f2, dim=1).cpu().numpy())
        return np.concatenate(embs).astype(np.float32), np.concatenate(norms).astype(np.float32)
