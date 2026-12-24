# CLAUDE.md

Guidance for Claude Code in this repository. Read this before writing any code.

## What we are building

A web app for Indian wedding/event photography studios. It covers booking, billing, photo upload, client album selection and AI face-matched photo delivery to guests.

- **Source of truth for scope:** the V1 PRD: https://claude.ai/artifact/LjwZV9vMb463NpKfdcaBeA (personas, journeys, task flows TF1–TF8, features by phase).
- **Phases:** V1 = launch web app · 1.1 = 2–4 months after · Later = phase 3+. Build only V1 unless told otherwise.
- **Platform order:** web first → Windows desktop (Tauri 2) later → mobile (React Native/Expo) later. No mobile/Mac work now.
- **English only.** No i18n scaffolding beyond keeping strings out of logic.
- **Pricing is not decided.** Never hardcode prices; plans and limits come from config/DB.
- Product name: **Studio Slate** (final, 2026-11-12). Never copy any competitor's name, logo, copy or visual design.

### Do NOT build (rejected scope)
Enquiry pipeline, full shoot-day details (only 1–2 POCs per wedding), profit per wedding, contract e-sign, pay-balance-to-unlock, client portal, crew accept-flow / crew logins, Hindi, per-GB or per-seat pricing, photographer mobile apps, Mac app, desktop sync. Don't add features that aren't in the PRD unless asked. (2026-11-26: an optional "Review us on Google" card is now allowed, never a gate; see `docs/research/pixaconnect-gap-plan.md`. 2026-12-01: the owner asked for a deliverables tracker with client-visible progress, follow-up tasks on enquiries and white label, so those are in scope. 2026-12-06: the owner approved payment plans (instalments with due dates), an "I've paid" report the studio approves, and the booking link as the family's tracking page; still no contracts or e-sign. The portfolio-style web quote is for plans with the `web_quote` entitlement. 2026-12-20: plan features and count limits are per-plan entitlements in plan config, edited in `/admin` (`app/features/subscriptions/entitlements.py`); gate with `entitlements.require` (`plan_feature_locked`) and `require_room` (`plan_limit_reached`), never by plan code. 2026-12-08: the owner approved O1–O8 in `docs/research/beat-wedza-plan.md`: studios connect their own Razorpay for client payments (we never hold money), own domain per studio (top plan, later), a booking cost sheet that never says "profit", Windows desktop culling and hand-off now (no tethering SDKs, retouch, album design or Mac), capped automatic WhatsApp messages, crew-manager and post-manager roles, a code-signing certificate, couple-consented public wedding stories.)

## Hard rules

1. **Never view real photos.** Do not open, read, print or display wedding photos, face crops, `review.html`, manifests or anything under `ml/data/wedding_ds` or `ml/cache`. Deny rules in `.claude/settings.json` enforce this; never work around them. For ML work, only run scripts and report counts/metrics. Use neutral folder names (W01, W02…) in logs.
2. **Biometric data.** Selfies are deleted right after matching and never stored. Faceprints and guest data auto-delete on event expiry/deletion. Every guest flow shows a consent screen first (DPDP Act).
3. **Cost first.** Don't add always-on paid infra (NAT gateways, GPU instances, managed services) without asking. Heavy bytes never go through AWS egress.
4. **Ask before swapping** any tech-stack choice below.
5. **Face model licences.** InsightFace pretrained weights (SCRFD, buffalo_l, antelopev2), LVFace, EdgeFace and Ultralytics YOLO (AGPL) are **not** cleared for commercial use. Keep the model behind an interface so it can be swapped. AuraFace-v1 (Apache-2.0), YuNet + SFace and MediaPipe BlazeFace are the clean candidates.

## Tech stack

Decided 2026-11-09; reasons in `docs/adr/`. Ask before changing any of it.

| Layer | Choice |
| --- | --- |
| Shape | Modular monolith: `backend/` FastAPI + `frontend/` Next.js (ADR 0001) |
| Web | Next.js 16 App Router, React 19, Tailwind 4, shadcn (Base UI style), TanStack Query, React Hook Form + Zod; antd (+ dayjs) and prefixed daisyUI on booking surfaces only (ADR 0015) |
| API | FastAPI (Python 3.14, uv), REST at `/api/v1`, OpenAPI is the contract (ADR 0010) |
| Database | PostgreSQL on AWS RDS Mumbai; SQLAlchemy 2 async + asyncpg; Alembic migrations; pgvector for faces (ADR 0002); float16 rows + per-event in-memory search for now (ADR 0012) |
| Jobs | Procrastinate (Postgres-backed queue), separate worker process; no Redis (ADR 0003) |
| Auth | Own implementation: opaque session cookie + HMAC CSRF token; email+password (Argon2id), phone OTP (MSG91), Google OIDC with PKCE (ADR 0004) |
| Storage | Cloudflare R2 (S3 API via boto3) for web copies; studio Google Drive (`drive.file`) for originals, uploaded straight there (ADR 0005, 0018) |
| Edge | Cloudflare CDN/WAF; no business logic at the edge (ADR 0007). Images are served by the signed `/api/v1/img/{token}` route behind the CDN instead of a Worker (ADR 0013) |
| Face AI | ONNX Runtime CPU workers in the same Python codebase, behind provider interfaces (ADR 0006) |
| Payments | Razorpay, server-created orders, verified signatures, idempotent webhooks (ADR 0011) |
| Documents | Billing PDFs from Jinja HTML templates rendered by WeasyPrint (Pango), bundled OFL fonts, no network fetches; quotations first, invoices next (ADR 0016) |
| Messaging | Resend email, MSG91 SMS, WhatsApp Business Cloud API |
| Tests | pytest (+ contract test), Vitest + Testing Library, Playwright |
| Infra | Beta: one Oracle Cloud Always Free ARM server (Mumbai/Hyderabad) with Postgres in Docker and nightly dumps to R2 (ADR 0014). Production: AWS Mumbai (ECS), RDS, Cloudflare |

## Repository layout

```
backend/
  app/core/          config, errors, logging, middleware, security, permissions, rate limiting
  app/database/      engine/session, base model, model registry, Alembic migrations (+ pinned SQL)
  app/features/<x>/  models.py, schemas.py, service.py, router.py (auth, studios, team, clients, crew, bookings, audit…)
  app/integrations/  messaging (email/SMS), google, storage (R2 / local)
  app/jobs/          Procrastinate app + tasks
  tests/             integration/, contract/ (real Postgres, rebuilt from migrations)
  scripts/           export_openapi.py, reset_db.py
  openapi.json       committed API contract
frontend/
  src/app/           (auth)/ sign-in pages, (studio)/ signed-in pages, onboarding/, invite/
  src/features/      feature hooks and components (studio-data.ts holds the query hooks)
  src/lib/api/       generated schema.d.ts, client.ts (CSRF), errors.ts (call/ApiError), server.ts
  src/components/    ui/ (shadcn), layout/, shared/, film-strip.tsx
  tests/unit, tests/e2e
docs/                ARCHITECTURE, SYSTEM_DESIGN, DATABASE_DESIGN, API_DESIGN, SECURITY, STORAGE_DESIGN,
                     DEPLOYMENT, TESTING_STRATEGY, DEVELOPMENT_GUIDE, FEATURE_MAP, adr/,
                     design/ (DESIGN_SYSTEM, PAGE_ARCHITECTURE, COMPONENT_CATALOG, DESIGN_DECISIONS)
ml/                  local training/benchmark scripts (data dirs are off-limits, see Hard rules)
```

Build order is slices S1–S6 in `docs/FEATURE_MAP.md`. S1–S6 are built and tested locally (see the feature map for what still needs live credentials). Update the feature map's Status column only after the feature is tested.

## Architectural decisions

### Hybrid storage (originals in the studio's Google Drive)
- Originals/RAW live permanently in the **studio's own Google Drive**. Use the `drive.file` scope only (app-created folders) to avoid restricted-scope review.
- Drive folders mirror the wedding and its function names. Exports go to `/<Wedding>/Selected/<Function>/`.
- **Upload pipeline (TF2, ADR 0018):** browser → the studio's Drive directly (a resumable session the API opens; 16 MB chunks, resume after drops and reloads; the token never reaches the browser) · the browser makes the 400 px thumb + 2048 px display copy and puts them to R2 (the worker makes them from the Drive original when it can't) · complete checks Drive's size and MD5 · face AI reads the **original** back from Drive (2048 px is too small for back-row faces). Full / rate-limited / revoked Drives switch to the next connected Drive. The desktop cull app sends its gallery JPEGs the same way (`/cull/folders/{id}/drive-uploads`); nothing is staged in R2.
- Selection export: originals are copied inside the studio's Drive into `/<Wedding>/Selected/{Important,Selected,With comments}/<Function>/` plus `Comments.txt`; re-export follows changed picks (stale copies go to the Drive bin). The studio downloads the folder from Drive; no ZIP of originals goes through our servers.
- Drive limit: 750 GB/day per user. Queue Drive work per studio and spread it across days. On quota errors, pause and resume the next day, and notify the studio.
- Watermarks are applied on the fly, never stored as separate copies.
- Delete display copies of "Remove"-marked photos after selection closes. Free-plan galleries last 30 days. On expiry, delete web copies and faceprints; originals stay in Drive.
- NAS and hosted originals are paid add-ons (1.1). Don't build them into V1 paths.

### Face AI
- Self-hosted on CPU workers in Mumbai that scale to zero (spot). GPU only if needed, using the same ONNX code.
- One faceprint per detected face in pgvector. **Search is scoped to one event**; never query across events.
- Selfie flow (TF1): guest sign-in (WhatsApp/Google) → consent → selfie + blink liveness → embed on the API server → match within the event → **delete the selfie** → show photos and send them on WhatsApp.
- The model sits behind a `FaceDetector` / `FaceEmbedder` interface with configurable thresholds, so licensed models can be swapped without schema changes. Store model name and version with each embedding.

### Domain model essentials
- Studio → Users (roles: owner, manager, photographer, editor) → Clients → Orders/Weddings → **Functions** (custom name, date, time, venue) → Folders → Photos.
- A wedding has 1–2 **POCs** (name, phone, relation), shown on every function.
- **Crew** is a studio-owned master list (name, role, phone, rate). Crew are assigned to functions but are never users.
- Booking saves run a **date and crew clash check** that warns but doesn't block.
- Bookings have two stages: **Query** (dates tentative: shown and warned, never block crew; can be Declined) and **Booked**.
- A function's date may be left empty ("Date to be decided": no clash checks, not on the calendar) or ticked **tentative** (pencilled in: shown as tentative, its clashes only warn), in either stage. Mark as booked re-checks clashes, records the advance and fixes the agreed quotation version.
- Quotation (owner decision 2026-11-11, extends the V1 PRD): one per booking with numbered versions, either made in the app's quotation maker (a large window that autosaves; package-style: programs with what's included as counts, deliverables, complimentary items, one price for the event with a discount in % or ₹, add-ons with their own prices, notes, bride and groom names; the payment policy and T&C come from the billing profile and print only in the PDF, frozen when sent; PDF rendered by the server) or uploaded (PDF/JPG/PNG). Drafts follow the booking; sending freezes a version; later booking changes are flagged, never silently applied. No quotation templates and no e-signing; premade **packages** (Settings, Packages: price, what's included at every function, deliverables, complimentary, add-ons; owner decision 2026-11-12) fill a booking's package and total and are where its first quotation starts. The share link shows the latest **sent** version, never a draft; the family can accept it or ask for changes there (both alert the studio), and the studio confirms the agreed version (2026-11-26). Invoices are built in-app with GST presets (18/12/5%, inclusive, exclusive or none), custom numbering and versions.
- Billing screens sit behind a billing passcode that relocks after 15 minutes idle.
- Selection: Selected / Important / Remove per selector, a pick limit per package, multiple selectors with a merge view, a timer, WhatsApp reminders (at most 5, tapering over 3 weeks, to save message fees), and 1-year validity.
- Gallery access: PIN, or album ID + shoot date. Visibility is private or face-only.

### API and code conventions
- Multi-tenant: every tenant table carries `studio_id`; services get it from `StudioContext` (active studio on the session) and every query filters by it. Foreign IDs return 404. Never accept `studio_id` from the client.
- Permissions are capabilities (`app/core/permissions.py`) checked in services with `ctx.require(...)`. The UI hides actions with `useCan()` but never enforces.
- Layering: router (HTTP only) → service (rules, permissions, one commit) → SQLAlchemy queries. Relationships are `lazy="raise"`; load with `selectinload`.
- Pydantic schemas are the contract. After changing them: `uv run python scripts/export_openapi.py` then `npm run api:generate`. Never hand-write API types in the frontend; call the API through `api` + `call()`.
- Errors: raise `AppError` subclasses with a stable `code`; the frontend switches on `code`, not on message text.
- Long work goes on Procrastinate jobs, never in request handlers. Jobs are idempotent, and their arguments never contain secrets.
- Media is served only through short-lived signed URLs. Every public endpoint is rate limited. Studio actions are written to an audit log.
- Money is stored as integer paise. Dates are stored in UTC and shown in IST.
- WhatsApp: guest-first flows, so replies are free service messages. Templates are needed only for studio-initiated messages.
- Keep the gallery and selection routes light. They must work on low-end Android over 4G.

## Design (frontend)

Studio Slate has one permanent identity: **Oxblood Editorial Luxury, in colour** (2026-12-08): oxblood anchor
(sidebar, featured stat), rose-ivory workspace, espresso text, rani pink for energy (primary CTA gradient,
active states, progress), gold for celebration and money, peacock for photos and guest AI, Cormorant Garamond
titles (bold), Inter for everything operational. Colour comes through topic tones (`shared/tone.ts`) and the
gradients listed in DESIGN_SYSTEM.md only; every page surfaces its next step (`NextStep`) and loads with skeletons.
- `docs/design/` is the source of truth; tokens live in `frontend/src/app/globals.css` and must match it.
- For any frontend work, use the project skill `studio-slate-design` (`.claude/skills/studio-slate-design/`) **and** the
  installed `frontend-design` skill. Path rules in `.claude/rules/frontend-design.md` load automatically.
- No arbitrary design deviations: no new colours, fonts, radii or shadows in feature code; extend the
  system (tokens + docs + `DESIGN_DECISIONS.md`) or don't.
- Every new page follows the UX sequence and templates in `docs/design/PAGE_ARCHITECTURE.md`, reuses the
  components in `docs/design/COMPONENT_CATALOG.md`, and is verified in the browser at 1366/768/375px.

Before any frontend work, read `docs/design/DESIGN_SYSTEM.md` (the `studio-slate-design` skill points to it). It is
not imported here so backend-only sessions don't pay for it on every message.

## Skills to use

Use only these. Invoke the matching skill before that kind of work.

| When | Skill |
| --- | --- |
| Any UI page or component | `studio-slate-design` (project), `frontend-design`, `fullstack-dev-skills:nextjs-developer`, `fullstack-dev-skills:react-expert` |
| Polishing UI that looks generic / AI-made | `unslop` (project); its fixes must stay inside the Studio Slate tokens, never a new direction |
| Transitions and animation (`motion` package) | `motion` (project); honour the Motion rules in DESIGN_SYSTEM.md and `prefers-reduced-motion` |
| TypeScript types, shared packages | `fullstack-dev-skills:typescript-pro` |
| FastAPI routes, dependencies, Pydantic | `fullstack-dev-skills:fastapi-expert`, `fullstack-dev-skills:python-pro` |
| API design / OpenAPI | `fullstack-dev-skills:api-designer` |
| Schema, migrations, pgvector, slow queries | `fullstack-dev-skills:postgres-pro`, `fullstack-dev-skills:database-optimizer` |
| Face AI (ONNX, pgvector) | `fullstack-dev-skills:ml-pipeline`, `fullstack-dev-skills:python-pro` |
| Architecture choices / ADRs | `fullstack-dev-skills:architecture-designer` |
| Auth, uploads, signed URLs, payments, PII | `fullstack-dev-skills:secure-code-guardian` |
| Tests | `fullstack-dev-skills:test-master`, `fullstack-dev-skills:playwright-expert` |
| Docker, CI, Terraform, deploy | `fullstack-dev-skills:devops-engineer` |
| Logging, metrics, alerts | `fullstack-dev-skills:monitoring-expert` |
| Bugs | `fullstack-dev-skills:debugging-wizard` |
| Before calling work done | `code-review`, `security-review` (auth/payments/media/biometrics), `simplify` |
| Run and check the app | `run` + the built-in browser |
| Docs / PDFs / Excel output | `docs`, `pdf`, `xlsx` |
| New repeatable conventions | `skill-creator` |

Project skills: `studio-slate-design` (frontend design system), `unslop` (UI polish, CC BY 4.0, from heydamir/unslop), `motion` (Motion animation, MIT, from secondsky/claude-skills). Planned custom project skills don't exist yet: prd-writer, fastapi-feature, db-schema, media-pipeline, face-ai, razorpay-payments, gst-invoicing, notifications, google-drive-integration, qa-e2e, devops, compliance. If one is needed, say it's missing and offer to build it.

## Commands

| Task | Command |
| --- | --- |
| Start local Postgres (port 5433) | `"C:/Program Files/PostgreSQL/18/bin/pg_ctl.exe" -D backend/.local/pgdata -o "-p 5433" -l backend/.local/pg.log start` |
| API | `cd backend && uv run uvicorn app.main:app --reload --port 8000` |
| Web | `cd frontend && npm run dev` |
| Backend checks | `cd backend && uv run ruff check app tests && uv run mypy app && uv run pytest` |
| Frontend checks | `cd frontend && npm run typecheck && npm run lint && npm test` |
| End-to-end | `cd frontend && npm run test:e2e` |
| Dev email/SMS/WhatsApp outbox | http://localhost:3000/api/v1/dev/outbox |
| Copy MediaPipe WASM (runs automatically before dev/build) | `cd frontend && node scripts/copy-mediapipe.mjs` |

## Working lean (usage limits)
- No subagents unless the user asks; do the work inline.
- No browser screenshots unless a visual change needs proof; read pages with `get_page_text` / `read_page`.
- Run only the checks that cover what changed (one test file, `-k`, one Vitest file); Playwright only when asked.
- Keep test output short: `pytest -q --no-header -rN` (add `| tail -30`), `vitest run --reporter=dot`, `| tail` on long logs.
- Don't poll or sleep-wait; run long commands in the background and wait for the notification.
- After a task is done, suggest a fresh session for the next unrelated task.

## Open items (don't assume answers)
- Final face model, pending the local training/benchmark results and the InsightFace licence quote.
- Whether a Google Picker folder selection grants file access under `drive.file`.
- Plan prices, trial length, AI event pack sizes.
