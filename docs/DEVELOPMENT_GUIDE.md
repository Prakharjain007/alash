# Development guide

## Prerequisites

- Python 3.14 with [uv](https://docs.astral.sh/uv/)
- Node.js 24 + npm
- PostgreSQL 16+ binaries (Windows: the EDB installer under `C:\Program Files\PostgreSQL\18`)
- Pango, for the billing PDFs (WeasyPrint, ADR 0016). Linux/Docker: `libpango-1.0-0 libpangoft2-1.0-0
  libharfbuzz-subset0 fontconfig`. Windows:
  1. `winget install MSYS2.MSYS2` (installs to `C:\msys64`)
  2. In the "MSYS2 UCRT64" shell: `pacman -S --noconfirm mingw-w64-ucrt-x86_64-pango`
  3. Nothing else: the backend points WeasyPrint at `C:\msys64\ucrt64\bin` on Windows. If MSYS2 lives
     elsewhere, set `WEASYPRINT_DLL_DIRECTORIES` to its `ucrt64\bin`.

  Check with `cd backend && uv run python -c "import weasyprint; print(weasyprint.__version__)"`. After
  changing a document template, refresh the picker thumbnails with
  `uv run python scripts/render_document_templates.py` (writes `frontend/public/document-templates/`).

## One-time setup

```bash
# 1. A private Postgres cluster for this project on port 5433 (doesn't touch any system service)
cd backend
mkdir -p .local
"C:/Program Files/PostgreSQL/18/bin/initdb.exe" -D .local/pgdata -U studio --auth=trust -E UTF8 --locale=C
"C:/Program Files/PostgreSQL/18/bin/pg_ctl.exe" -D .local/pgdata -o "-p 5433" -l .local/pg.log start
"C:/Program Files/PostgreSQL/18/bin/psql.exe" -h localhost -p 5433 -U studio -d postgres -c "create database studio_dev;" -c "create database studio_test;" -c "create database studio_e2e;"

# 2. Backend
cp .env.example .env            # then set SECRET_KEY
uv sync
uv run alembic upgrade head

# 3. Frontend
cd ../frontend
npm install
npx playwright install chromium
```

After a reboot, start the database again with the `pg_ctl ... start` line.

## Running

```bash
cd backend && uv run uvicorn app.main:app --reload --port 8000
cd frontend && npm run dev        # http://localhost:3000
```

In the Claude desktop app, `.claude/launch.json` defines `api` and `web` for the preview pane.

In development, emails and SMS go to a console outbox: read them at `http://localhost:3000/api/v1/dev/outbox` (OTP codes, reset and invite links). API docs are at `http://localhost:8000/docs`.

## Adding a feature

1. **Backend:** `app/features/<name>/` with `models.py`, `schemas.py`, `service.py`, `router.py`. Mount the router in `app/api/router.py` and import the models in `app/database/models.py`.
2. **Migration:** `uv run alembic revision --autogenerate -m "<change>"`, review it, then `uv run alembic upgrade head`.
3. **Permissions:** add a `Capability` if needed and enforce it in the service.
4. **Tests:** integration tests for success, validation, permissions and cross-tenant access.
5. **Contract:** `uv run python scripts/export_openapi.py`, then `cd frontend && npm run api:generate`.
6. **Frontend:** hooks in `src/features/studio-data.ts` (or a feature folder), UI in `src/features/<name>/`, page in `src/app/(studio)/<route>/`. Use the generated types; never hand-write API types.
7. **E2E:** extend a journey in `tests/e2e` when the feature changes a user flow.
8. Update `docs/FEATURE_MAP.md`.

## Code standards

- Backend: `ruff check`, `ruff format`, `mypy --strict` must pass. Routers stay thin; business rules live in services; queries are always scoped by `studio_id`.
- Frontend: `eslint`, `tsc`, `prettier`. Server components by default; client components only for interactive pages. All API calls go through `src/lib/api/client.ts` and `call()`. UI text is plain, sentence case, and names actions by what they do.
- Design tokens are in `src/app/globals.css` (ink, paper, line, marigold, sindoor, mehendi). Marigold is only for dates and "next up"; sindoor only for clashes and destructive actions.

## Useful commands

| Task | Command |
| --- | --- |
| Backend tests | `cd backend && uv run pytest` |
| Lint + types | `uv run ruff check app tests && uv run mypy app` |
| Frontend unit tests | `cd frontend && npm test` |
| Frontend checks | `npm run typecheck && npm run lint` |
| End-to-end | `npm run test:e2e` |
| Regenerate API types | `npm run api:generate` |
| Reset a test DB | `DATABASE_URL=...studio_e2e uv run python scripts/reset_db.py` |

## Studio assistant

Set `ASSISTANT_PROVIDER=sarvam` with `SARVAM_API_KEY` for Sarvam, or set `ASSISTANT_PROVIDER=anthropic` with `ANTHROPIC_API_KEY` for Claude. The default `inherit` reuses the Anthropic configuration of AI data entry when enabled. Set `ASSISTANT_PROVIDER=off` to disable new requests. Sarvam defaults to `sarvam-105b-conversations`. Restart the API after changing provider configuration. It sends the question and a bounded selection of authorized booking, task, lead and client fields to the provider. It reads live Postgres records. Contact details, private notes and billing fields are excluded from retrieval.

The edit allowlist contains client city and company. Each proposal shows the old and new values and expires after five minutes. Applying a proposal rechecks studio membership and client permissions, locks the client row, rejects stale state and records the change in the audit log. The provider can propose a value but has no database mutation tool.
