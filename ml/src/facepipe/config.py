"""All pipeline settings in one place (defaults chosen from the benchmark and the evaluator)."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

ML = Path(__file__).resolve().parents[2]


@dataclass
class PipeConfig:
    # ---- models
    detector_model: str = str(ML / "models" / "yunet.onnx")
    recog_model: str = str(ML / "runs" / "round2" / "best.pt")  # round 2 (best); "auraface" = base model
    device: str = "auto"                 # auto | cuda | cpu
    # ---- detection (FaceFinder)
    work_side: int = 2048                # full pass on a copy with this long side (big faces)
    tile: int = 960                      # full-resolution tiles, as in the benchmark FaceFinder
    tile_overlap: float = 160 / 960      # 160 px overlap
    tile_small_px: int = 64              # tiles only add faces smaller than this at work size
    mirror: bool = True                  # repeat on the mirrored photo, then fuse
    fuse_iou: float = 0.45               # weighted box fusion overlap
    det_score: float = 0.6               # candidate score (YuNet junk on decor below ~0.5)
    min_face_px: int = 16                # smaller boxes are ignored entirely
    # ---- quality gate
    match_px: int = 24                   # smaller faces only go to "Maybe you"
    min_blur: float = 15.0               # variance of Laplacian on the aligned crop
    min_quality: float = 0.25            # below: only "Maybe you"
    # ---- calibration (per event, from same-photo pairs = guaranteed different people)
    sure_quantile: float = 99.9          # percentile of different-person similarity (was 99.99 + 0.02 until
    sure_margin: float = 0.0             #   2026-11-29: on a checked wedding every photo above 99.5% was right)
    maybe_quantile: float = 99.5         # "Maybe you" threshold = this percentile
    strict_quantile: float = 99.99       # people groups keep the old, stricter level so relatives don't merge
    strict_margin: float = 0.02
    default_impostor: float = 0.30       # fallback when an event has too few group photos
    fallback_sure: float = 0.62          # measured on held-out weddings (round 2 model): 1 selfie 99.4% precision
    fallback_maybe: float = 0.44
    min_pairs: int = 2000
    # ---- grouping inside an event
    group_k: int = 10
    group_margin: float = 0.06           # link two faces if similarity >= sure threshold + margin
    group_link_min: float = 0.62         # ...and never below this (families look alike)
    # ---- faceprints
    low_light_tta: bool = False          # dark faces: also embed a brightened copy (helps base model +1 pt,
                                         # not the fine-tuned one, which trained on low-light augmentation)
    dark_below: float = 80.0             # mean brightness of the aligned face
    # ---- search
    use_mean_query: bool = True
    use_group_boost: bool = True
    max_selfies: int = 3
    extra: dict = field(default_factory=dict)

    def save(self, path: str | Path):
        Path(path).write_text(json.dumps(asdict(self), indent=1), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "PipeConfig":
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))

    def resolved_device(self) -> str:
        if self.device != "auto":
            return self.device
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
