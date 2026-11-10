"""facepipe: the integrated face pipeline for wedding galleries.

  photo upload  -> FaceFinder (YuNet, full-res tiles + mirror, box fusion)
                -> align (ArcFace template) -> quality gate (size, blur, light, landmarks)
                -> faceprint (fine-tuned AuraFace + mirror) -> event index
                -> per-event self-calibration (faces in the same photo are different people)
                -> people grouping inside the event (same-photo cannot-link)
  guest search  -> 1-3 selfies + "this is me" confirmations -> scores (max of selfies, mean query,
                   group boost) -> two tiers: "Your photos" (sure) and "Maybe you" (borderline / small faces)

Every stage is plain Python + PyTorch/OpenCV, runs on GPU (fast) or CPU (servers), and never stores
selfies: only faceprints of event photos are kept.
"""
from .config import PipeConfig  # noqa: F401
