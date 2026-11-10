# ADR 0012 — Face embeddings: float16 rows, per-event search in memory; pgvector later

**Status:** Accepted (2026-11-09, approved by the owner). pgvector stays the planned path once events outgrow in-memory search.

## Context
CLAUDE.md plans pgvector for faceprints. Search is always scoped to one event (never across events). A large Indian wedding produces roughly 5,000–30,000 photos and 20,000–150,000 faces. The local development Postgres (Windows) has no pgvector build, and RDS pgvector is available whenever we turn it on.

## Decision
- Each detected face is a row in `faces` with the event (order) id, photo id, box, score, `model_name`, `model_version` and the embedding as **float16 bytes** (512-d → 1 KB per face).
- Matching loads one event's embeddings into a NumPy matrix (cached per event and invalidated on new faces) and does a dot product against the L2-normalised selfie embeddings. 150k × 512 float16 is about 150 MB worst case and typically far less; one search is a few milliseconds.
- The engine sits behind the `FaceEngine` interface (`app/features/faces/providers.py`), with thresholds for "sure" and "maybe" in settings so a licensed model can be swapped without schema changes. Embeddings from different model versions are never compared.

## Why
No database extension is needed in development or the first deployment, the search is exact (no ANN recall loss), and per-event scoping matches how the product works.

## Trade-offs
Memory per busy event on the API workers, and a cold-cache load on the first search of an event.

## Revisit when
Events regularly exceed ~200k faces, or memory on API workers becomes the constraint. Then add a `vector(512)` column with an HNSW index on RDS (pgvector) filtered by event, keeping the same interface.
