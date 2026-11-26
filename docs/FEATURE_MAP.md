# Feature map

Every V1 requirement from the PRD (https://claude.ai/artifact/LjwZV9vMb463NpKfdcaBeA), mapped to its build slice and code location. The **Status** column changes only when the feature is implemented **and** tested.

Slices are built in order. Each slice is finished end to end (DB → API → UI → tests) before the next starts.

| Slice | Scope |
| --- | --- |
| S1 Foundation | Repo, core backend, auth (email/password, phone OTP, Google), sessions + CSRF, studios + onboarding, team + roles, clients (records), crew, bookings + functions + POCs + clash check, calendar, audit log, job queue |
| S2 Billing | Quotations (made in the app or uploaded PDF/JPG/PNG) with versions, invoices (GST presets, numbering, versions), receipts, payments, account book, expenses, order PDF, share links, billing passcode |
| S3 Drive + upload | Google Drive connect (drive.file), presigned R2 uploads, web copies, Drive forwarding queue, Drive import, folders by function |
| S4 Gallery + selection | Themes, access (PIN / album ID + date), signed image delivery, selection (swipe, marks, limits, multi-selector, timer, reminders, report, export) |
| S5 Face AI + guests | Faceprints, guest sign-in, consent, selfie match + liveness, people view, WhatsApp delivery, QR poster, guest downloads |
| S6 Business | Subscriptions + Razorpay, CRM tasks/reminders, Excel exports, notifications centre, portfolio + Enquire, referral, analytics, super-admin, privacy exports/deletion |

## Requirement map

Status key: **Built** = implemented and covered by automated tests run locally on 2026-11-09. **Built, needs credentials** = implemented and tested against fakes/console providers; the live third-party path is unverified until keys are configured (see `DEPLOYMENT.md`).

| PRD | Requirement | Slice | Backend | Frontend | Tests | Status |
| --- | --- | --- | --- | --- | --- | --- |
| A | Email/password and phone OTP login | S1 | `features/auth` | `app/(auth)/*` | `test_auth*.py`, e2e `auth.spec.ts` | Built |
| A | Google sign-in (OIDC + PKCE) | S1 | `features/auth`, `integrations/google` | login/register | `test_auth*.py` (mocked) | Built, needs credentials |
| A | Email confirmation banner with resend; switching between studios for people in more than one | S1 | `features/auth` | app shell (`verify-email-banner.tsx`, `studio-switcher.tsx`) | e2e `account-switching.spec.ts` | Built |
| A | 3-step onboarding (name, logo, Drive) | S1 + S3 | `features/studios`, `features/media/drive.py` | `app/onboarding` | `test_studios.py`, e2e | Built (Drive step needs credentials) |
| A | Studio profile, colours, contacts, socials | S1 | `features/studios` | `settings/studio` | `test_studios.py` | Built |
| A | Watermark (on the fly, studio name) | S4 | `gallery/images.py` | gallery panel toggle | `test_gallery.py::test_viewer_is_view_only_and_watermarked` | Built |
| A | Multiple business profiles / letterheads | S2 | `features/billing` | `settings/billing` | `test_billing.py`, e2e `billing.spec.ts` | Built |
| B | Staff logins with roles, assign to functions | S1 | `features/team`, `features/bookings` | `team`, booking detail | `test_team.py`, e2e `team-permissions.spec.ts` | Built |
| B | Team payment tracking (expenses per crew/member) | S2 | `features/billing` | `billing/expenses` | `test_billing.py::test_expenses_and_summary` | Built |
| C | Client records | S1 | `features/clients` | `clients` | `test_clients_crew.py` | Built |
| C | Account book per client | S2 | `features/billing` | `clients/[id]` | `test_billing.py` | Built |
| C | Tasks + due reminders | S6 | `features/crm` | `tasks`, client page | `test_business.py`, e2e `studio-business.spec.ts` | Built |
| C | Excel export (clients, selections, views) | S6 | `features/exports` | clients page, gallery panel | `test_business.py` | Built |
| C | Enquire leads (gallery, guest page, portfolio), Turn into booking (a Query) | S6 | `features/crm`, `growth/router.py` | `leads`, Enquire buttons | `test_business.py`, `test_faces.py`, e2e | Built |
| D | Order booking (package, amount, advance) | S1/S2 | `features/bookings` | `bookings/new` | `test_bookings.py` | Built |
| D | Multiple custom-named functions, 1–2 POCs | S1 | `features/bookings` | booking form | `test_bookings.py` | Built |
| D | Date + crew double-booking warning | S1 | `bookings/service.check_clashes` | clash dialog | `test_bookings.py`, e2e | Built |
| D | Crew master list, WhatsApp share to crew | S1 | `features/crew` | `crew`, booking detail | `test_clients_crew.py`, e2e | Built |
| D | Calendar | S1 | `GET /calendar` | `calendar` | `test_bookings.py`, e2e | Built |
| D | Order PDF, order expenses | S2 | `billing/router.py` | booking detail | `test_billing.py` | Built |
| D | Unlimited folders, folders per function | S3 | `features/media` | photos panel | `test_media.py` | Built |
| E | Quotations: maker pre-filled from the booking, uploads (PDF/JPG/PNG, drag and drop), versions, sent lock, booking-changed warning, agreed version, invoice lines | S2 | `features/billing/documents.py`, `pdf.py` | booking Quotation tab, client page, `billing/quotations` | `test_billing.py`, `test_quotations.py`, `quote-totals.test.ts`, e2e `quotation-flow` | Built |
| D | Booking stages: Query (tentative dates, Declined) and Booked; Mark as booked re-checks clashes and records the advance | S2 | `features/bookings/service.py` | booking page, calendar, Today | `test_quotations.py`, e2e `quotation-flow` | Built |
| E | Invoices: GST presets, numbering, revisions, receipts, payments | S2 | `features/billing` | `billing/invoices` | `test_billing.py`, e2e `billing.spec.ts` | Built |
| E | Billing passcode, relock after 15 idle min or with "Lock billing now" | S2 | `billing` + `AuthSession.billing_unlocked_until` | `BillingGate`, `LockBillingButton` | `test_billing.py::test_passcode_lock`, e2e | Built |
| F | Presigned upload → web copies (400/2048 WebP) | S3 | `media/processing.py` | photos panel | `test_media.py`, e2e | Built (local storage); R2 needs credentials |
| F | Forward originals to studio Drive, quota pause/resume | S3 | `media/drive.py`, `integrations/google_drive.py` | `settings/drive` | `test_media.py` (fake Drive) | Built, needs credentials |
| F | Import from Drive (Picker) | S3 | `media/router.py` | `drive-picker.tsx` | — | Built, needs credentials (Picker + `drive.file` scope question still open) |
| G | Gallery themes, access (PIN / album ID + date), visibility, downloads | S4 | `features/gallery` | gallery panel, `/g/[code]` | `test_gallery.py`, e2e `gallery-selection.spec.ts` | Built |
| G | Signed, cacheable image delivery with watermark | S4 | `/api/v1/img/{token}` (ADR 0013) | — | `test_gallery.py` | Built |
| H | Selection: Selected / Important / Remove, comments, pick limit, deadline timer, multiple selectors, others' marks, submit, reopen | S4 | `gallery/public.py` | `/g/[code]` | `test_gallery.py`, e2e | Built |
| H | Daily WhatsApp reminders, selection report + Excel | S4 | `maintenance.py`, `exports` | gallery panel | `test_gallery.py::test_hourly_maintenance_and_insights` | Built (WhatsApp delivery needs credentials) |
| H | Delete display copies of Remove-marked photos after close | S4 | `maintenance.py` | — | `test_gallery.py::test_hourly_maintenance_and_insights` | Built |
| I | Faceprints on upload (engine interface, model name/version stored) | S5 | `features/faces/providers.py` | — | `test_faces.py` (mock engine) | Built; ONNX engine needs licensed model files |
| I | Guest sign-in (WhatsApp OTP / Google), consent, two selfies + blink/turn liveness, match tiers, "This is me" | S5 | `faces/guests.py`, `faces/service.py` | `/guest`, `/guest/[code]` | `test_faces.py`, unit `liveness-steps.test.ts`, e2e `guest-selfie.spec.ts` | Built (camera step verified by unit test, not in a real browser camera) |
| I | People view, QR poster, WhatsApp delivery | S5 | `faces/guests.py` | gallery panel, `bookings/[id]/poster` | `test_faces.py` | Built (WhatsApp Cloud needs credentials) |
| J | Downloads: single, ZIP per folder, export to Drive | S4/S5 | `gallery/public.py`, `gallery/exports.py` | `/g/[code]`, gallery panel | `test_gallery.py` | Built (Drive export needs credentials) |
| K | In-app notifications centre, email/SMS/WhatsApp | S6 | `features/notifications`, `integrations/*` | bell in app shell | `test_business.py`, e2e | Built (live providers need credentials) |
| L | Portfolio page + QR, referral | S6 | `features/growth` | `settings/portfolio`, `/p/[slug]` | `test_business.py`, e2e | Built |
| M | Event insights (views, downloads, guests, picks) | S6 | `growth/service.insights` | gallery panel | `test_gallery.py::test_hourly_maintenance_and_insights` | Built |
| N | Audit log, rate limits, signed URLs | S1/S3 | `features/audit`, `core/rate_limit` | — | `test_maintenance.py`, `test_auth.py`, `test_gallery.py` | Built |
| N | Consent, selfie never stored, faceprint/guest auto-delete, "Forget me" | S5 | `faces`, `maintenance.py` | guest app | `test_faces.py`, `test_gallery.py::test_hourly_maintenance_and_insights`, e2e | Built |
| N | Studio data export, studio and account deletion | S6 | `features/privacy` | `settings/data` | `test_business.py::test_admin_and_privacy`, e2e | Built |
| O | Plans, trial, AI credits, packs, Razorpay checkout + webhook, platform GST invoices | S6 | `features/subscriptions` | `settings/plan` | `test_business.py` (signed fakes) | Built, needs credentials (prices are placeholders by design) |
| O | Plan picker in onboarding and Settings; auto-renewing Razorpay subscriptions (cards, UPI AutoPay): trial checkout charged at trial end, renewals with a GST invoice each, failed-payment grace, cancel at period end, upgrade now with a prorated charge, downgrade or Free at period end; plan limits (live galleries, AI events, gallery days) enforced | S6 | `features/subscriptions` (`service.py`, `SubscriptionCheckout`), `gallery/service.py` | `onboarding` step 4, `settings/plan`, `features/subscription/plan-picker.tsx` | `test_subscriptions.py` (Razorpay mocked), e2e `studio-business.spec.ts` | Built, needs credentials (webhooks and live keys unverified; test-mode checkout opens) |
| P | Super-admin: overview, studios, prices, payments/refunds, usage, audit | S6 | `features/admin` | `/admin` | `test_business.py::test_admin_and_privacy` | Built |
| G | Best photos first: sharpness score at upload plus a love score (picks, comments, downloads), with a highlights strip (Wave 1, 2026-11-26) | W1 | `media/processing.py`, `gallery/scoring.py`, `gallery/public.py` | gallery panel toggle, client gallery | `test_wave1.py::test_best_first_highlights_love_score_and_sizes` | Built |
| M | "Most loved photos" in event insights | W1 | `gallery/scoring.py`, `growth/service.py` | Insights tab | `test_wave1.py` | Built |
| E | Quotation link for the family: shows only versions the studio sent (never a draft); the family accepts or asks for changes (both alert the studio); the studio confirms the agreed version (not a signature) | W1 | `billing/documents.py` (`share_info`, `accept_share`, `comment_share`, `agree`), `quotation_comments` table | `/q/[token]`, booking quotation "From the family" | `test_wave1.py::test_family_accepts_a_quotation_online` | Built |
| J | Download sizes: original (couple), 2048 px, 1080 px for Instagram and WhatsApp | W1 | `gallery/public.py`, `gallery/images.py` | photo viewer menu | `test_wave1.py` | Built |
| I | One studio QR listing opted-in live events (search stays per event) | W1 | `gallery/studio_qr.py` | Settings, Studio QR; `/s/[code]` | `test_wave1.py::test_studio_qr_lists_only_opted_in_live_events` | Built |
| I | VIP people (listed first); "Delivered" upload lock for photographers and editors | W1 | `faces/guests.py`, `media/service.py` | People list, gallery Sharing step | `test_wave1.py` | Built |
