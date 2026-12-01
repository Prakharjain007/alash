# Studio Slate

A web app for Indian wedding photography studios: bookings with multi-function weddings, crew and team scheduling, billing, client album selection and AI face-matched photo delivery to guests.

- Product requirements: [V1 PRD](https://claude.ai/artifact/LjwZV9vMb463NpKfdcaBeA)
- What's built and what's next: [docs/FEATURE_MAP.md](docs/FEATURE_MAP.md)
- Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [decision records](docs/adr/README.md)

## Status

The app includes booking and team workflows, client records and enquiries, quotations and invoices, payment and expense tracking, photo delivery, and subscription management.

- **Run the studio.** Create a Query, send a quotation link to the family, and mark the booking as booked after confirming the details. Track invoices, payments and expenses in Billing and Reports.
- **Deliver photos.** Start from a booking or use Quick gallery. Upload into function folders, publish from the Gallery tab, and share the client link. Resumable uploads continue from completed parts when the browser can recover the source file.
- **Serve couples and guests.** Couples can make album selections. Guests can find their photos through an event link or the studio QR, then download their matches. Face search stays within the chosen event.
- **Set up the studio.** New studios start with solo mode. Settings includes team tools, gallery defaults, Google Drive, billing, services, packages and plans.

See the [feature map](docs/FEATURE_MAP.md) for code and test references and the [deployment guide](docs/DEPLOYMENT.md) for provider setup.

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
