# Studio Slate expansion plan

## Status (2026-12-01)

Owner decision: build what isn't on CLAUDE.md's Do NOT build list, and only the web parts of the big items.

- **Built** (see FEATURE_MAP, wave W3): studio page with enquiry form, channel links, QR, website embed and
  funnel; date availability with daily capacity; message templates; studio-owned WhatsApp number; quotation
  priced per function with "Included" days; studio default quotation design; staff opens not counted;
  suppliers; monthly GST report with input tax credit, Excel, auditor email and 5th-of-month reminder;
  invoice designer; dispatch dates and courier labels; crew schedule; per-booking editor access; private
  favourites; the couple naming people; A5 table cards; gallery closing warnings; films in galleries;
  Fill with AI for clients, expenses, payments and the price list; bookable time slots; client-paid
  gallery renewal (paid to the studio directly); business data as CSV files; follow-ups on enquiries;
  optional Instagram/Facebook follow card; deliverables tracker with family-visible progress; white label
  (without own domain yet). Earlier: roles and access, price list
  with costs, reports hub, accepted quotations on Today ("Accepted: mark as booked").
- **Not built (rejected scope):** instalments, contract e-sign and signing records, client order portal,
  crew logins and payslips, profit per wedding, sales board, lead ownership and round robin, desktop app (ingest, tethering, culling, retouch, album design),
  mobile apps, marketplace, ad management, other languages.
- **Still open (needs a decision or more work):** several named albums per gallery; alerts to guests when
  new photos of them arrive (needs stored guest faceprints: a biometric/DPDP decision); moving a gallery to
  another booking; half-day shading on the studio calendar; team-only/client-only folders (folders can
  already be hidden); an AI
  chat assistant beyond Fill with AI; a dashboard builder.

## Delivery sequence

Each row in the scope checklist below is a deliverable. Initial status is planned. Resolve dependencies in this order. Reuse the existing FastAPI services, PostgreSQL migrations, typed API client, Next.js routes and worker jobs. Preserve historical bookings, existing links and studio isolation.

1. Gallery handoff. Add copyable selection filenames to the existing studio picks panel. Follow with a manifest including folder and photo identity, ambiguous RAW matching review, named ordered albums, folder permissions and per-album locks. Verify duplicate filenames across cameras and conflicting family picks.
2. Sales intake. Add studio service catalogue visibility, availability rules and slot inventory. Enforce overlap and capacity transactionally across channels. Deliver standalone and embedded enquiry forms, channel links and QR, source funnel, ownership, round robin, drafts and timed follow-ups. Test two concurrent enquiries and conversion without losing attribution.
3. Booking and quotes. Carry occasion-specific price lines and shared package totals through every document and message. Add owner pricing defaults, preview semantics and accepted-quote queue. Integrate calendars, business-specific templates and capacity views.
4. Client portal and finance. Scope client access to individual orders, add instalments, payment proof review with idempotent receipt posting, editable contract drafts and immutable signed versions. Add suppliers, payables, project profitability, auditor reports, invoice layouts, dispatch schedule and printable labels. Reconcile totals against existing receipts and test cross-client access.
5. Operations. Turn agreed quotation items into assigned deliverables, track revisions and client-visible progress. Add scoped editor and crew access, rosters, payroll, payslips, group chat, mood boards and notifications. Verify access at API, folder and document level.
6. Delivery and guests. Add private favourites, guest result links, incremental matching and notifications, renewal, deletion notices, gallery transfer and video delivery. Verify expiry, consent withdrawal, migration and retry paths.
7. Desktop. Build local project library, checked ingest, drive reconnection, camera capture, clock alignment, selective sync and reversible exports. Add AI stages below, album layout, print preflight and online proof links. Validate restart recovery and originals by checksum.
8. Acquisition and platforms. Add hosted storefront, reviews, marketplace discovery, requests, chat and checkout. Integrate provider onboarding, referrals and ledger reversals, managed campaigns and attribution. Add branded domains, mobile clients, localisation, role-specific dashboards, self-service export and support onboarding. Verify provider callbacks, domain ownership and tenant boundaries.
9. Release. Exercise studio, client, editor, crew and guest journeys. Record migrations, rollback, coverage and live-provider verification in the feature map. Release independently usable slices.

## AI implementation

- Helper. Start with permission-scoped read tools for the current booking, balance and deadlines. Then add typed drafts for leads, services, payments and expenses from text, speech or attachments. Show source fields and ask about ambiguous amounts or clients. Confirm writes with version checks, idempotency keys and audit records. Evaluate extraction accuracy, cross-studio isolation, duplicate submissions and unsupported requests.
- Fixer. Diagnose failed upload parts, Drive quota pauses, missing booking fields and stalled exports using existing job status. Explain the evidence and preview the specific repair. Execute allowlisted service operations under the current user permissions. Test stale diagnoses, retries and concurrent edits.
- Culling. Build local thumbnails, burst and duplicate groups, focus and eye-state scores, VIP weighting and a review queue with manual overrides. Evaluate keeper recall, erroneous rejection, burst coverage, latency and memory on licensed evaluation sets. Use reversible picks and resumable per-event indexing.
- Retouch. Store versioned recipes for exposure, white balance, crop and local portrait adjustments. Add mask previews, strength controls, batch apply, undo and derivative export. Evaluate colour fidelity, skin texture, jewellery preservation, model licensing and original checksums. Compare export quality across supported file types.

## Priority and verification status

1. Client collections and order portal. Implemented the shared invoice balance, bank details and exact-balance UPI link for eligible invoices. Outstanding work includes instalments, proof submission, reconciliation and the unified order page.
2. Post-production board. Convert quoted deliverables into assigned work with deadlines, private and client notes, folder access and client-visible progress.
3. Contracts. Add templates, versioned agreements, two-party signing, signing records and PDF delivery.
4. Sales intake. Add service availability, source-aware enquiry links, lead ownership and funnel reporting.
5. Selection handoff. Implemented filename copying and local RAW candidate lookup. Multiple matches require review. Outstanding work includes confirmed file copying, manifests and album-scoped selections.
6. Accounting. Add supplier balances, event margins and auditor exports.
7. Remaining scope. Complete the gallery, staff, desktop, AI, marketplace, branding and platform work in the feature checklist below. Operator services and external provider integration require separate operational verification.

## Original feature checklist

1. Lead generation, sales CRM, and storefront
Feature	Studio Slate today	Wedza feature or optimisation we’re missing
Public enquiry form	Partial. Gallery and guest enquiries produce leads that can become booking queries.	A standalone studio enquiry page customers can open before they have a gallery. Customers choose a service, event dates or slots, and leave their number.
Availability-aware enquiry	Missing. We check booking clashes within the studio.	Public form shows availability, blocks selection of booked slots, and can show the free half of a partially booked day.
Channel links and QR	Missing. Our reusable studio QR serves gallery guests.	Separate enquiry links for Instagram, Facebook, WhatsApp, Google, website, and QR campaigns. Each link attributes the incoming enquiry.
Website embed	Missing.	An enquiry form that can be embedded on an existing website and still sends leads to the CRM with source attribution.
Lead conversion analytics	Missing. We track event views, picks, guests, and downloads.	A source-by-source sales funnel covering opens, form starts, submissions, quotes, and orders.
Lead intake and ownership	Partial. Enquiries have a source and basic lifecycle. The studio can also create booking queries.	One sales inbox for manually entered and incoming enquiries, including calls, walk-ins, WhatsApp, Instagram, and referrals. Lead ownership, round-robin assignment, and a grouped sales board.
Lead follow-up workflow	Partial. CRM tasks and due reminders exist.	Follow-up directly on the lead, with a date/time and a cue such as five days before the event. Wedza also shows leads received in the last hour and groups quoted, accepted, and lost leads.
Lead entry convenience	Partial. Inline client creation, Excel client import, booking forms, and Quick Gallery exist.	Save an unfinished lead as a cross-device draft. Start a lead from text, voice, a WhatsApp conversation, or a screenshot. Set a per-lead switch to suppress automated client notifications.
Public vendor marketplace	Missing.	Location and category search, vendor profiles, packages, photos, prices, capacity, reviews, available dates, booking requests, chat, and consumer checkout. Partner tools include KYC, listing management, booking alerts, and marketplace analytics.
Studio website and reviews	Missing in the current app. The old public portfolio and referrals were removed.	Free one-page studio site, client review collection links, booking badge, and separate controls for whether each service appears in the marketplace, enquiry form, or website. Paid tools add templates, photo pages, SEO, editing, hosting, and a custom domain.
Managed marketing and referrals	Missing.	Facebook and Instagram ad management with spend, views, clicks, and leads in the CRM. Also partner wallet referrals with recurring credit and a separate creator affiliate programme.


[Studio Slate CRM models](D:/Photo Culling/backend/app/features/crm/models.py) · [Studio Slate feature map](D:/Photo Culling/docs/FEATURE_MAP.md) · Wedza Lead Machine · Wedza marketplace · Wedza CRM feature guide · Wedza Creators
2. Bookings, calendar, and quotation
Feature	Studio Slate today	Wedza feature or optimisation we’re missing
Multi-function weddings	Built. Custom functions, optional dates, contacts, crew, booking numbers, and Query → Booked.	Partial gap in pricing presentation. Wedza gives each occasion its own services and pricing, supports repeated services on a date, and can mark later days of a single-price package Included. The grouping carries through quote, invoice, and WhatsApp.
Service availability rules	Partial. Booking and crew clash checks exist.	Per-service minimum notice, future booking window, same-day controls, blocked dates, daily capacity, and separate rules for customers versus staff booking directly.
Time-slot inventory	Partial. Calendar layers and function scheduling exist.	Reusable bookable slots with different prices and durations, including overnight or multi-day slots. Booking one can block every overlapping slot for that service across packages. Slot details carry into customer documents.
Daily capacity view	Partial. Calendar shows functions and scheduling conflicts.	A day view that combines event count, order payment status, and remaining availability. Half-day shading makes the free half apparent. Long bookings show on each date they occupy.
Quotation builder	Built. Packages, service price list, deliverables, layouts, copy-from, designer, letterheads, document signatures, and terms frozen when sent.	Smaller gaps. Wedza can apply an owner default for itemised versus total-only pricing across the PDF, WhatsApp text, and client page. It also documents a staff preview that avoids recording a customer open.
Family approval	Built. Families can accept a sent version or ask for changes. The studio confirms the agreed version.	Wedza records online acceptance and surfaces accepted quotes in a Ready to convert queue. Our versioned change-request flow is already a useful capability here.
Service-specific onboarding	Partial. Five-step studio onboarding, solo mode, and photography packages.	Business-type selection changes Wedza’s menus, contract templates, and service language for venues, caterers, decorators, and other vendors. This matters primarily if Studio Slate expands beyond photography.


[Studio Slate quotation editor](D:/Photo Culling/frontend/src/features/billing/quote-editor.tsx) · [Studio Slate booking detail tests](D:/Photo Culling/backend/tests/integration/test_booking_details.py) · [Studio Slate page architecture](D:/Photo Culling/docs/design/PAGE_ARCHITECTURE.md) · Wedza CRM tour · Wedza CRM feature guide
3. Contracts, collections, accounting, and shipping
Feature	Studio Slate today	Wedza feature or optimisation we’re missing
Contract lifecycle	Missing. Quotation acceptance, saved signatory images, and frozen quote terms cover parts of the process.	Generate a separate agreement from the booking. Choose a template, prefill dates, services, totals and schedule, edit it, studio-sign it, send it, collect the client’s signature, and retain cancelled agreements. Wedza advertises nine templates plus reusable studio templates.
Signing evidence	Missing.	A signed PDF and signing record with both signatures, timestamps, device/IP details, and a fingerprint of the signed text. Pending edits can notify the client and direct them to the latest version.
Instalment schedule	Partial. Advance, invoice amounts due, payments, receipts, and a client ledger exist.	Multiple milestones on one order with percentage or fixed amount, individual due dates, payment status, and reminders. A paid instalment has a WhatsApp thank-you with the amount and remaining balance.
Client-reported payments	Missing. Staff can record payments.	Client taps I’ve paid against a specific instalment, submits UTR or a screenshot, and staff confirm or decline before it counts as paid. Dashboard, email, and push can alert the studio.
Client payment instructions	Built in part. Studio Slate supports bank details and an exact-balance UPI QR on invoices.	Wedza surfaces payment instructions beside the schedule and lets clients report payments from the order page. Marketplace online checkout is a separate Wedza capability.
GST accounting and auditor handoff	Partial. GST invoicing, letterheads, expenses, and finance reports exist.	Monthly GST report by customer state, B2B/B2C and rate, with CGST/SGST/IGST, supplier GST, input tax credit and net GST. Excel/PDF exports, saved auditor, email or WhatsApp handoff, and a fifth-of-the-month reminder.
Supplier management	Partial. Booking, general, crew, and team expenses exist.	Dedicated supplier directory, category, monthly and lifetime spend, GSTIN for expense bills, and reuse of a supplier on a crew assignment. Expense tracking includes part-paid or unpaid amounts and who paid.
Event profitability	Partial. Billing Reports tracks received, spent, and net. Service prices and costs also exist.	Wedza gives project value, net profit and margin per event, groups multiple orders for larger projects, and rolls overhead into overall profitability. Our received-minus-spent report is useful as a cash view.
Invoice design	Partial. Multiple letterheads, numbering, payment receipts, document signatures, and a quotation designer are built.	Wedza advertises a comparable editor specifically for invoices, with editable labels, field visibility, headers, table, totals, and section order. The 30 November guide lists 55 premium quote/invoice layouts and a service to turn an existing PDF or image into a private template.
Dispatch and courier labels	Missing.	Dispatch and expected delivery dates on the order, plus printable address and return labels in common courier sizes or a custom size. Relevant for album, print, frame, and drive delivery.


[Studio Slate billing models](D:/Photo Culling/backend/app/features/billing/models.py) · [Studio Slate reports implementation](D:/Photo Culling/backend/app/features/reports/service.py) · [Studio Slate quotation acceptance](D:/Photo Culling/frontend/src/features/billing/quote-accept.tsx) · Wedza CRM feature guide
4. Crew, team workflow, post-production, and client access
Feature	Studio Slate today	Wedza feature or optimisation we’re missing
Crew assignment	Built. Crew directory, rates and fees, per-function assignments, clashes, and shareable crew briefs.	A central crew board across orders. Wedza’s brief combines venue map, client/on-day contacts, shift times including overnight, and all crew with their work and phone numbers. Suppliers can appear in the same assignment picker.
Crew pay and self-service	Partial. Crew fees and expenses support cost tracking.	Per-event pay or monthly salary, pay history, downloadable payslips, duty rosters, and a crew login showing their own assignments and pay.
Operational roles	Partial. Studio Slate has role-based permissions and studio membership.	Dedicated Crew Manager and Post Production Manager scopes, personal role dashboards, a permission matrix, and the Wedza model where Sales and Accounts see only their own or assigned records.
Editor access	Partial. Studio Slate has photographer/editor roles and a delivered upload lock.	Give an editor access only to specified galleries or folders and assigned deliverables, with their own pay visible. Wedza also describes those restrictions carrying into its desktop app.
Team boards and chat	Missing as a combined workflow.	Lead and order boards grouped by owner. One team chat with attachments, notifications, and read indicators.
Order planner and mood boards	Partial. Tasks can be linked to bookings and have assignees.	An order-specific planner with notes, up to 10 reference links per plan, a timeline of missed/upcoming work, and reminders the day before and on the day.
Post-production deliverables	Partial. Our quote and package builders capture deliverables as agreed scope.	Turn agreed items into live records with owner, due date, status, photo, link, internal note, and separate client note. Track late and upcoming work across orders. Wedza’s guide lists up to 12 deliverables per order.
Client order portal	Missing as a unified experience. Studio Slate has a quotation link, shareable documents, and a client gallery.	One client order page for payment schedule, services, terms, contracts, documents, delivery progress, and gallery. Optional PIN and mobile OTP account access connect the experience across bookings.
Client-visible progress	Partial. Families can see gallery and selection status.	Separate milestones for photo selection, edit, album, reels, film, and shipment, visible from the order page when the studio chooses to expose them.


[Studio Slate crew and booking tests](D:/Photo Culling/backend/tests/integration/test_booking_details.py) · [Studio Slate task model](D:/Photo Culling/backend/app/features/crm/models.py) · [Studio Slate quotation editor](D:/Photo Culling/frontend/src/features/billing/quote-editor.tsx) · Wedza post-production · Wedza team workflows
5. Client galleries, album selection, and FaceFind
Feature	Studio Slate today	Wedza feature or optimisation we’re missing
Gallery access and control	Strong coverage. Studio defaults, themes, PIN or album ID/date access, expiry, watermarks, download quality, gallery settings, and selection settings.	Independent Team and Client, Client Only, and Team Only visibility at both gallery and folder level. Wedza can also move a gallery between orders while preserving the link and password.
Selection workflow	Strong coverage. Family selectors, configurable Selected/Important/Remove marks, limits, deadline, submission/reopen, report, and Drive export.	Multiple explicitly named albums within one gallery, with the client choosing photo order, a note, and a separate lock per album. Wedza advertises up to 10 albums.
Private favourites and notes	Partial. Selection marks, comments, and engagement-based ranking exist.	A private favourites list for the client, double-tap to like, private viewer notes, and a shortcut to turn favourites into an album.
Album handoff	Partial. Excel/selection export and Drive export exist.	Copy selected filenames in one action, map them to local JPEG and RAW, create an album from a VIP, and send a finished album back into the gallery as a photographer-supplied album.
Download formats and video	Partial. Studio Slate supports size options, gallery ZIPs and browser-generated guest bulk downloads.	Wedza advertises selected photo/video downloads, JPG/PNG/WebP saves, and gallery video delivery. I didn’t find an equivalent end-to-end video delivery workflow in the Studio Slate paths reviewed.
Gallery renewal and expiry	Partial. Studio-set validity and plan limits exist.	Client-funded keep-alive after the studio’s gallery would close, studio warnings seven days and one day before file deletion, and an email when a kept gallery is nearing expiry.
People browsing	Partial. Studio Slate has People tools, VIPs, and event-scoped matching.	A client-facing row of people appearing in at least three photos, with tap-to-filter and the option to name a person. The Wedza guide says those names also appear in the desktop app. That specific name handoff is the gap.
Guest match workflow	Strong coverage. Event QR, reusable studio QR with event lookup, guest consent and liveness, match confirmation, WhatsApp delivery, and Download All.	Wedza advertises a persistent personal result link, emailed readiness and follow-up when new matches appear, resuming by reopening the QR, a photo upload alternative to a live selfie, and separate solo/group result tabs.
QR presentation	Partial. Studio QR and event poster already exist.	Wedza advertises branded A4/A5 table-card formats with the event name and guest instructions. This is a print-template gap.
Storage and upload reliability	Strong coverage. Resumable web uploads, cacheable images, Drive forwarding, multiple Drive accounts, warnings, and automatic spillover.	The main Wedza addition is a local folder watcher and desktop recovery across restarts and external-drive disconnects. Studio Slate already addresses interrupted uploads and full Drive accounts through its own workflow.


[Studio Slate gallery and guest feature map](D:/Photo Culling/docs/FEATURE_MAP.md) · [Studio Slate storage design](D:/Photo Culling/docs/STORAGE_DESIGN.md) · Wedza CRM feature guide · Wedza FaceFind AI · Wedza Gallery
6. Desktop photography — the largest missing product area
Studio Slate’s upload sharpness score, gallery ranking, and guest face search cover parts of photo delivery. Wedza Gallery 2 advertises a broader desktop workflow with its own local library, previews, file operations, capture integration, and editing tools.
Wedza desktop capability	What Studio Slate is missing
Verified ingest and backup	Import a camera card into an event, verify copies, write a second backup concurrently, and leave the card untouched.
Live camera capture	Built-in USB tethering on Mac, live counts for captured and uploaded photos, and a local copy. The Gallery 2 snapshot also advertises Camera Wi‑Fi. Wedza’s public sync page describes Windows tethering through camera software writing into the sync folder.
Local folder and drive sync	Watch a local folder, map subfolders to gallery folders, pause/resume when an SSD is removed, deduplicate, and sync chosen folders only. Original-file mode includes RAW with a preview.
Multi-camera alignment	Detect camera bodies and offset clocks across cameras and time zones to build one chronological timeline.
Burst culling	Group duplicates and bursts, detect blur, closed eyes and mid-speech frames, and pick the strongest image per burst. Sensitivity profiles, review buckets, keyboard overrides, and an approved keepers folder. Our sharpness score sorts gallery photos and provides a starting point for one part of this workflow.
Local people and VIP-weighted picks	Group faces on-device and use VIP status to influence which frames survive culling. Studio Slate’s gallery VIP feature does not currently drive a desktop selection pass.
Scene and ritual recognition	Label recognisable chapters such as Haldi, Mehendi, Sangeet, and reception. Recognise similar shots of the same moment from different cameras.
Wedding Story	Automatically organise photos into chronological chapters, pick 30–150 distinct highlights, and create a folder for each chapter.
AI editing	Local exposure, white balance, tone, crop, batch copying, presets, before/after, and style adjustments learned from the photographer’s changes.
AI retouching	Local skin work, reviewable spot healing, small-object removal, background blur or replacement, and cutout export. Wedza claims its portrait handling preserves jewellery and ceremonial marks.
Non-destructive library and export	Shared preview cache and undo across copies, moves, picks, edits, and exports. Export JPEG, WebP, TIFF or originals and hand off supported stars, labels and edits via XMP. Exact field support depends on the receiving editor.
Client selection to local RAW	Resolve cloud album picks to the correct local JPEG and RAW. Copy RAW, JPEG, or both into a working folder for editing and album production.
Album design and proofing	Templates, automatic layout, alternative spread layouts, text and fonts, guides, bleed, safe area, gutter, editable proof link, and print export with colour profiles, DPI, crop marks, and low-resolution checks.


Performance and accuracy stay unscored here. Wedza’s published 5,000-photo culling timing is a vendor benchmark on a specific Mac. Cross-camera grouping, ritual recognition, and exact RAW matching would need representative wedding sets to assess. Wedza Gallery · Wedza large-studio workflow · AI editing and retouching · Wedza Studio album design
7. AI, notifications, branding, and smaller usability details
Area	Wedza feature or optimisation we’re missing
CRM assistant	Side-panel chat beside the current work, keyboard shortcut, prompt library, lead/order-scoped chat, read-only queries with next-action buttons, and permission-aware confirmation cards for changes. Studio Slate’s face AI serves guest delivery.
AI data entry in existing screens	Convert a WhatsApp screenshot into a lead, a rate card into a service, a bill into an expense, or a payment screenshot into a draft payment. Wedza can ask a short follow-up with choices before showing the proposed record.
WhatsApp from the studio number	A productised setup for a studio’s WhatsApp Business number so quotes, reminders, and gallery messages can come directly from it. Studio Slate already has WhatsApp links and provider integrations. The gap is per-studio configuration and sender identity.
Alerts across the order lifecycle	Role-specific mobile push for events, client payment submission alerts, quote acceptance on the dashboard, gallery deletion warnings, and a monthly GST reminder. Studio Slate already has an in-app notifications centre and provider-based messages.
White labelling	Remove Wedza branding across client pages, PDFs, links, WhatsApp copy, QR cards, and emails. Higher tiers add custom colours, fonts, client domain, and staff CRM domain. Studio Slate already has logos, letterheads, studio branding, and watermarks.
Custom home and navigation	A dashboard builder with 29 advertised widgets and a menu builder for renaming, reordering, adding, or hiding pages. Studio Slate’s solo mode already hides unused team tooling.
Contextual forms and quick actions	Cross-device lead drafts, step-by-step editing in side panels, a global search that can also start new records by intent, and a lead that has just arrived appearing in its own recency tab. Studio Slate already has global search and Quick Gallery.
Languages and distribution	Eleven CRM language options including transliterated Indian languages, per-member language settings, multilingual help, and dedicated iOS/Android apps. Studio Slate has a responsive web app and US pilot support.
Business data export	One owner-only CSV with a preview of record counts across clients, orders, payments, contracts, suppliers, planners, chat, and gallery metadata. Studio Slate already offers a privacy export and targeted Excel exports. The gap is a consolidated, business-readable export workflow.
Assisted onboarding and support	Paid setup with migrated leads and team training, booking a demo from the app, in-app support chat, and a feature/request status workflow. These are support and onboarding services as much as software features.