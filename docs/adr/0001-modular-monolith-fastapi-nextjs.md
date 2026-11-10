# ADR 0001 — Modular monolith: FastAPI backend + Next.js frontend

**Status:** Accepted (2026-11-09). Supersedes the NestJS + Prisma + Turborepo choice in the first CLAUDE.md.

## Context
V1 is built by a very small team. It needs one source of truth for business rules, a fast UI for studios, and a light mobile gallery for couples and guests. Face AI is Python (ONNX Runtime).

## Problem
Choose a backend/frontend split that keeps business logic in one place, keeps the AI in the same language as the backend, and doesn't create infrastructure we can't run cheaply.

## Alternatives
1. **NestJS + Prisma backend with a separate Python face service.** One language on the web side, but two backend languages and an extra network hop for every AI call.
2. **Next.js full stack (Server Actions / route handlers).** Fewest moving parts, but business logic gets tied to the hosting model and mixed with UI code.
3. **FastAPI modular monolith + Next.js frontend.** Chosen.
4. **Microservices.** Rejected: there is no team-size or traffic reason for them.

## Decision
- `backend/`: one FastAPI app split into feature modules (`app/features/<feature>/` with router → service → repository → models). It is the only place business rules and authorization live.
- `frontend/`: Next.js App Router. It renders UI and calls the backend over versioned REST (`/api/v1`). No business logic in Server Actions.
- Background work runs in a separate worker process from the same codebase (ADR 0003).
- Face AI runs as worker tasks in the same Python codebase, on separate CPU worker machines (ADR 0006).

## Why
One language for the backend and the AI. Pydantic gives the OpenAPI contract for free (ADR 0010). One API image plus one worker image is cheap to run.

## Trade-offs
- Two languages overall (Python + TypeScript). Types cross the boundary through generated code, not shared source.
- Python's raw I/O throughput is lower than Node's. That doesn't matter at our scale, and the async stack keeps handlers efficient.

## Security and performance
There is a single trust boundary: the browser talks only to the backend, and authorization is enforced in one place. Async SQLAlchemy and asyncpg keep request handlers non-blocking.

## Revisit when
A single module (most likely face AI or media processing) needs to scale or release independently. Split that module out behind its existing interface.
