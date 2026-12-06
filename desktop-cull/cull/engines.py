"""Three culling engines that share the app, chosen per launch with CULL_ENGINE.

classic  Fast measurements + small face models (YuNet, MediaPipe, SFace). Runs on any laptop.
models   Learned models only: DINOv2 for bursts and clock sync, SigLIP 2 zero-shot checks for blur,
         exposure, closed eyes and talking, and SFace for people.
hybrid   Classic measurements and MediaPipe eyes, DINOv2 bursts, SFace people, and SigLIP 2
         sharpness and fallback expression cues.

Each engine keeps its own catalog inside the event (.studioslate-cull, -models, -hybrid), so the
three can review the same folder side by side without touching each other's results.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Engine:
    name: str
    label: str
    deep: bool  # runs the large-model pass (cull/deep.py)
    mediapipe: bool
    sface: bool
    match_cosine: float  # clock sync: "same scene" similarity between two cameras
    burst_cosine_shift: float  # added to the profile's burst similarity (DINOv2 scores run lower)
    use_dhash: bool
    same_person: float
    merge_people: float
    weights: tuple[float, ...]  # one per scoring.FEATURES

    auraface: bool = False

    @property
    def store(self) -> str:
        base = ".studioslate-cull" if self.name == "classic" else f".studioslate-cull-{self.name}"
        return f"{base}-auraface" if self.auraface else base


# sharp, eye_sharp, exposure, noise, motion, blink, speech, smile, gaze, faces, vip, face_size, aesthetic, ai_sharp
ENGINES = {
    "classic": Engine("classic", "Classic", False, True, True, 0.92, 0.0, True, 0.42, 0.55,
                      (1.2, 1.6, -0.9, -0.25, -0.8, -1.8, -0.9, 0.5, -0.4, 0.15, 0.9, 0.3, 0.0, 0.0)),
    "models": Engine("models", "Models", True, False, True, 0.80, -0.07, False, 0.42, 0.55,
                     (1.2, 0.6, -0.9, 0.0, 0.0, -1.8, -0.9, 0.5, 0.0, 0.15, 0.9, 0.3, 0.0, 0.0)),
    "hybrid": Engine("hybrid", "Hybrid", True, True, True, 0.80, -0.07, True, 0.42, 0.55,
                     (1.2, 1.6, -0.9, -0.25, -0.8, -1.8, -0.9, 0.5, -0.4, 0.15, 0.9, 0.3, 0.0, 0.5)),
}


def current() -> Engine:
    engine = ENGINES.get(os.environ.get("CULL_ENGINE", "classic").strip().lower(), ENGINES["classic"])
    if engine.deep and os.environ.get("CULL_FACE_MODEL") == "auraface":
        return replace(engine, auraface=True, sface=False, same_person=0.50, merge_people=0.60)
    return engine
