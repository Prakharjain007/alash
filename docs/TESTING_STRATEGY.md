# Testing strategy

Tests check business behaviour through the same interfaces users and the frontend use. Nothing is mocked except third-party HTTP (Google, email, SMS) and the AI model (S5).

## Layers

| Layer | Tool | Location | What it proves |
| --- | --- | --- | --- |
| Backend integration | pytest + httpx ASGI client + real PostgreSQL | `backend/tests/integration` | Every endpoint: success, validation, permissions, cross-tenant isolation, rate limits, CSRF, audit |
| Contract | pytest | `backend/tests/contract` | Committed `openapi.json` matches the code; every operation documents errors |
| Migrations | pytest session start | `backend/tests/conftest.py` | The schema is built only from Alembic migrations |
| Frontend unit | Vitest + Testing Library | `frontend/tests/unit` | Money/date formatting, API error mapping, film strip, people picker, clash list |
| Type contract | `tsc` over generated types | `frontend/src/lib/api/schema.d.ts` | Frontend calls match the API |
| End-to-end | Playwright | `frontend/tests/e2e` | Real journeys against a production build and an isolated API + DB |

## Persona coverage

| Persona | Backend integration tests | End-to-end (Playwright) |
| --- | --- | --- |
| Studio owner | auth, studios, team, bookings, billing, media, gallery, business | `owner-journey`, `billing`, `gallery-selection`, `studio-business` |
| Photographer / editor (staff) | permissions, staff uploads only to assigned bookings, no billing | `team-permissions` |
| Couple and family (selectors) | selection flow, viewer access, album ID + date | `gallery-selection` |
| Wedding guest | WhatsApp OTP, consent, selfie match tiers, "This is me", forget, enquiry | `guest-selfie` (camera step posted via API; liveness logic unit-tested) |
| Enquirer / portfolio visitor | portfolio enquiry, lead conversion | `studio-business` |
| Platform admin | overview, studio changes, prices, refunds, privacy | non-admins are redirected away from /admin (`studio-business`) |
| Phone users | — | `mobile` |

E2E tests run against a fresh `studio_e2e` database with console email, SMS and WhatsApp, local storage, eager jobs and the mock face engine. Test images are synthetic colour blocks generated in the test; no real photos are used.

## Running

```bash
# backend (needs the local Postgres on 5433, see DEVELOPMENT_GUIDE.md)
cd backend && uv run pytest
uv run ruff check app tests && uv run mypy app

# frontend
cd frontend && npm test && npm run typecheck && npm run lint
npm run test:e2e   # builds the app, starts an isolated API on 8001, resets studio_e2e
```

## Rules

- Each test starts from an empty database (tables truncated after every test). Order doesn't matter.
- Test data is created through the API (`tests/helpers.py`, `tests/e2e/helpers.ts`), never by inserting rows directly, unless the test is about time (e.g. session idle expiry).
- Databases used by tests must be named `*_test` or `*_e2e`; the helpers refuse anything else.
- A failing test is fixed, not skipped. A flaky e2e test is fixed at the selector or the wait, never with arbitrary sleeps.

## Quality targets (from the PRD success metrics)

Face-match precision and recall targets are set with the S5 benchmark. API p95 latency is under 300 ms for list and detail endpoints at 50 concurrent users (k6 test added in S6).
