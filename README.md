# Studio platform

A web app for Indian wedding photography studios: bookings with multi-function weddings, crew and team scheduling, billing, client album selection and AI face-matched photo delivery to guests.

- Product requirements: [V1 PRD](https://claude.ai/artifact/LjwZV9vMb463NpKfdcaBeA)
- What's built and what's next: [docs/FEATURE_MAP.md](docs/FEATURE_MAP.md)
- Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [decision records](docs/adr/README.md)

## Status

**Slice S1 (foundation) is complete and tested:** sign-in with email, phone OTP or Google; studio onboarding and branding; team roles and invitations; clients; crew; bookings with functions, contacts, crew and team assignment, double-booking warnings; calendar; audit log.

Billing, uploads, galleries, selection, face AI and subscriptions follow as slices S2–S6.

## Layout

```
backend/    FastAPI API + worker (Python 3.14, SQLAlchemy 2, Alembic, Procrastinate)
frontend/   Next.js 16 web app (React 19, Tailwind 4, shadcn/Base UI, TanStack Query)
docs/       Architecture, design docs, ADRs, feature map
ml/         Local face-model training and benchmarks (data folders are private)
```

## Quick start

See [docs/DEVELOPMENT_GUIDE.md](docs/DEVELOPMENT_GUIDE.md) for the one-time setup (local Postgres on port 5433). Then:

```bash
cd backend && uv run uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend && npm run dev
```

Open http://localhost:3000. In development, OTP codes and email links appear at http://localhost:3000/api/v1/dev/outbox.

## Tests

```bash
cd backend && uv run pytest
```

```bash
cd frontend && npm test && npm run test:e2e
```

Details: [docs/TESTING_STRATEGY.md](docs/TESTING_STRATEGY.md). Deployment: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Security: [docs/SECURITY.md](docs/SECURITY.md).
