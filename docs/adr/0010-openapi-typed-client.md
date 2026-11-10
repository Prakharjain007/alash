# ADR 0010 — OpenAPI is the contract; a generated TypeScript client

**Status:** Accepted (2026-11-09)

## Context
The frontend (TypeScript) and backend (Python) must agree on every request and response without hand-copied types.

## Alternatives
Hand-written TypeScript types; a GraphQL schema; tRPC (not possible across languages).

## Decision
- Pydantic request and response schemas in each backend feature define the contract, and FastAPI emits `openapi.json`.
- `npm run api:generate` in `frontend/` exports the spec from the backend and runs `openapi-typescript` to produce `src/lib/api/schema.d.ts`. All calls go through `openapi-fetch` in `src/lib/api/client.ts`. API types are never hand-written.
- A backend contract test compares the live spec with the committed `backend/openapi.json` and fails on drift. The frontend type-check catches breaking changes.
- A breaking change requires a new version path (`/api/v2`).

## Why
Every type has exactly one definition, and breaking changes surface as compile errors.

## Trade-offs
Regenerating the client is an extra step after backend schema changes; CI enforces it.

## Revisit when
Never, unless we leave REST.
