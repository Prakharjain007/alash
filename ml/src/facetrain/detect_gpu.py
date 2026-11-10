"""GPU version of the YuNet face detector (same model, same results as detect.FaceDetector, ~5-10x faster).

The OpenCV pip build has no CUDA, so YuNet (ONNX) is converted to PyTorch with onnx2torch and run on the GPU.
Box/landmark decoding and NMS follow OpenCV's FaceDetectorYN exactly:
  score = sqrt(clamp(cls) * clamp(obj)); centre = (grid + offset) * stride; size = exp(d) * stride;
  landmarks = (grid + offset) * stride; per-pass NMS; then the same global NMS over all passes.
All full-resolution tiles of a photo are batched in one GPU call.
Thread-safe: one shared instance, the GPU part runs under a lock while decoding/aligning stays in CPU threads.
"""
from __future__ import annotations

import threading
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F
import torchvision

from .detect import Face

STRIDES = (8, 16, 32)


class GpuFaceDetector:
    def __init__(
        self,
        model_path: str | Path,
        score_thr: float = 0.6,
        nms_thr: float = 0.3,
        global_max_side: int = 1600,
        tile: int = 1280,
        overlap: float = 0.25,
        min_face: int = 20,
        batch: int = 8,
        top_k: int = 5000,
        device: str = "cuda",
        half: bool = False,
    ):
        import onnx
        from onnx2torch import convert
        self.net = convert(onnx.load(str(model_path))).to(device).eval()
        self.half = half  # fp16 is ~25% faster but drops ~1% of borderline faces; off by default
        self.dev = device
        self.score_thr, self.nms_thr, self.top_k = score_thr, nms_thr, top_k
        self.global_max_side, self.tile, self.overlap, self.min_face = global_max_side, tile, overlap, min_face
        self.batch = batch
        self.lock = threading.Lock()
        torch.backends.cudnn.benchmark = True

    # ------------------------------------------------------------------ core
    @torch.no_grad()
    def _forward(self, x: torch.Tensor) -> list[torch.Tensor]:
        """x: (B,3,H,W) float BGR 0..255, H and W multiples of 32 -> per image (n,15) after per-pass NMS."""
        B, _, H, W = x.shape
        with torch.autocast("cuda", dtype=torch.float16, enabled=self.half):
            outs = [o.float() for o in self.net(x)]
        dets = []
        for si, s in enumerate(STRIDES):
            rows, cols = H // s, W // s
            cls = outs[si].reshape(B, -1)
            obj = outs[3 + si].reshape(B, -1)
            bb = outs[6 + si].reshape(B, -1, 4)
            kp = outs[9 + si].reshape(B, -1, 10)
            idx = torch.arange(rows * cols, device=x.device)
            r = (idx // cols).float()
            c = (idx % cols).float()
            score = torch.sqrt(cls.clamp(0, 1) * obj.clamp(0, 1))
            w = torch.exp(bb[..., 2]) * s
            h = torch.exp(bb[..., 3]) * s
            x1 = (c + bb[..., 0]) * s - w / 2
            y1 = (r + bb[..., 1]) * s - h / 2
            kx = (kp[..., 0::2] + c[:, None]) * s
            ky = (kp[..., 1::2] + r[:, None]) * s
            lm = torch.stack([kx, ky], -1).flatten(-2)
            dets.append(torch.cat([torch.stack([x1, y1, w, h], -1), lm, score[..., None]], -1))
        d = torch.cat(dets, 1)
        res = []
        for b in range(B):
            db = d[b][d[b][:, 14] >= self.score_thr]
            if len(db):
                xyxy = torch.cat([db[:, :2], db[:, :2] + db[:, 2:4]], 1)
                keep = torchvision.ops.nms(xyxy, db[:, 14], self.nms_thr)[: self.top_k]
                db = db[keep]
            res.append(db)
        return res

    def _forward_safe(self, x: torch.Tensor) -> list[torch.Tensor]:
        """Run in chunks of self.batch; halve the chunk size on GPU out-of-memory."""
        out, i = [], 0
        while i < len(x):
            n = max(1, self.batch)
            try:
                out += self._forward(x[i:i + n])
                i += n
            except torch.OutOfMemoryError:
                torch.cuda.empty_cache()
                if self.batch == 1:
                    raise
                self.batch = max(1, self.batch // 2)
        return out

    @staticmethod
    def _pad32(t: torch.Tensor, h: int, w: int) -> torch.Tensor:
        """(3,h0,w0) -> zero-pad bottom/right to (3,h,w) like OpenCV."""
        return F.pad(t, (0, w - t.shape[2], 0, h - t.shape[1]))

    def _to_chw(self, img: np.ndarray) -> torch.Tensor:
        return torch.from_numpy(np.ascontiguousarray(img)).to(self.dev, non_blocking=True).permute(2, 0, 1).float()

    # ------------------------------------------------------------------ raw passes
    def raw(self, img: np.ndarray, use_tiles: bool = True, small: float | None = None) -> np.ndarray:
        """All detections (n,15: x,y,w,h, 5 landmarks, score) of the global pass + full-resolution tiles,
        before the final merge. `small`: keep tile detections only if smaller than this (original px)."""
        H, W = img.shape[:2]
        s = min(1.0, self.global_max_side / max(H, W))
        small_img = cv2.resize(img, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA) if s < 1 else img
        found = []
        with self.lock:
            g = self._to_chw(small_img)
            gh, gw = -(-g.shape[1] // 32) * 32, -(-g.shape[2] // 32) * 32
            f = self._forward_safe(self._pad32(g, gh, gw)[None])[0].clone()
            f[:, :14] /= s
            found.append(f)
            if use_tiles and s < 1.0:
                T = self.tile
                step = max(1, int(T * (1 - self.overlap)))
                ys = list(range(0, max(H - T, 0) + 1, step)) or [0]
                xs = list(range(0, max(W - T, 0) + 1, step)) or [0]
                if ys[-1] + T < H:
                    ys.append(H - T)
                if xs[-1] + T < W:
                    xs.append(W - T)
                full = self._to_chw(img)
                th, tw = -(-min(T, H) // 32) * 32, -(-min(T, W) // 32) * 32
                coords = [(y, x) for y in ys for x in xs]
                tiles = torch.stack([self._pad32(full[:, y:y + T, x:x + T], th, tw) for y, x in coords])
                for (y, x), t in zip(coords, self._forward_safe(tiles)):
                    if len(t):
                        t = t.clone()
                        t[:, 0] += x
                        t[:, 1] += y
                        t[:, 4:14:2] += x
                        t[:, 5:14:2] += y
                        if small is not None:
                            t = t[torch.minimum(t[:, 2], t[:, 3]) < small]
                        found.append(t)
                del full, tiles
            return torch.cat(found, 0).cpu().numpy()

    # ------------------------------------------------------------------ public API (same as FaceDetector)
    def detect(self, img: np.ndarray, use_tiles: bool = True) -> list[Face]:
        allf = self.raw(img, use_tiles)
        if len(allf) == 0:
            return []
        keep = cv2.dnn.NMSBoxes(allf[:, :4].tolist(), allf[:, 14].tolist(), self.score_thr, self.nms_thr)
        faces = []
        for i in np.array(keep).reshape(-1):
            r = allf[i]
            face = Face(box=r[:4].copy(), landmarks=r[4:14].reshape(5, 2).copy(), score=float(r[14]))
            if face.size >= self.min_face:
                faces.append(face)
        return faces
