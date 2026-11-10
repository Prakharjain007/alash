# ADR 0006 — Self-hosted CPU face AI behind a provider interface

**Status:** Accepted (2026-11-09)

## Context
Guests find their photos with a selfie. Faces in wedding group shots are small, so detection must run on originals. Managed APIs are too expensive (AWS Rekognition costs about ₹775 per event), restricted (Azure requires Limited Access approval) or lack recognition entirely (Google Vision).

## Decision
- `FaceDetector` and `FaceEmbedder` interfaces live in `backend/app/features/faces/providers/`, and config (`FACE_PROVIDER`) picks the implementation. A deterministic `mock` provider exists for development and tests only; the app refuses to start with it when `ENV=production`.
- ONNX Runtime runs on CPU workers in Mumbai (the `ai` queue). Workers scale to zero. GPU is used only if queues demand it, with the same code.
- Embeddings are stored in PostgreSQL with pgvector and tagged with the model name and version. Every search is scoped to one event.
- Liveness is a MediaPipe blink check in the browser. The selfie is embedded, matched and deleted within the same request; it is never stored.

## Licensing constraint
InsightFace pretrained weights, LVFace, EdgeFace and Ultralytics YOLO are not cleared for commercial use. The candidates are AuraFace-v1 (Apache-2.0), YuNet + SFace, and MediaPipe BlazeFace. The final model will be chosen from the local benchmark and training results.

## Trade-offs
We own model operations, and accuracy is limited by the models we're licensed to ship.

## Revisit when
A commercial licence is obtained, or match precision on real events falls below the target in docs/TESTING_STRATEGY.md.
