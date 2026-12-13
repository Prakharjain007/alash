# Plan: beat Wedza in the eight areas where it leads

> **Trimmed by the owner on 2026-12-11.** Wave 1 is built. Of Waves 4 and 6, only three items stay:
> **B6 credit notes and refunds**, **T10 crew payouts** and **M3 collect reviews after delivery** (built next).
> Dropped as overkill for 2–8 person studios: B7 TDS, R1 month close, R2 Tally export, R3 cash-flow forecast,
> R7 saved views and scheduled email, R8 accountant polish, T1 new roles, T2 permission matrix, T3 own-only scope,
> T4 Today per role, T5 crew board. Parked for later: M4 SEO, M7 wedding stories, M6, M8, B5 bank reconcile.
> The GST report, Excel exports and full data download already cover what a CA needs; the crew schedule covers
> who is where. Waves 2 (leads), 3 (selling quote) and 5 (after the shoot) stay as written, not started.

Written 2026-12-08. A plan only: nothing here is built yet. Following the CAMTOM review decision, coding starts
only when the owner says go, one wave at a time.

**Sources:** our feature map (`docs/FEATURE_MAP.md`), the Wedza template study (`wedza-template-study.md`), the
Wedza gap list (`docs/PRODUCT_EXPANSION.md`) and the offline culling research (`offline-photo-culling.md`).
Wedza's figures come from its own guides plus one read-only look at the partner account. They have not been
measured hands-on, so treat them as Wedza's claims.

**Rule (CLAUDE.md):** copy ideas, never Wedza's names, wording, layouts or colours. Everything is built in
Oxblood Editorial Luxury, follows the rejected-scope list and puts cost first.

---

## 0. Where we start and where we aim

### 0.1 Corrected starting scores

The 2026-12-08 chat comparison scored Slate before re-reading the feature map. These are already built:
- payment plans (instalments with due dates), "I've paid" reports and the family tracking page
- the portfolio web quote (behind `WEB_QUOTE_PLANS`), 24 document templates and the invoice designer
- the deliverables tracker with progress the family can see
- the studio page with enquiry funnel, time slots and follow-ups
- the GST report with input tax credit, and suppliers
- the crew schedule and editor access to one booking at a time
- the `desktop-cull/` offline culling prototype

The corrected scores:

| Area | Old score | Corrected | Wedza | Target (end of plan) | How we win |
|---|---|---|---|---|---|
| Quotations and document design | 8.0 | 8.3 | 9.0 | **9.4** | The quote is a live, selling web page tied to the booking, not just a PDF |
| Billing and collecting payments | 7.5 | 8.0 | 8.5 | **9.2** | The money collects itself: schedule → reminder → UPI/link → auto-receipt → Tally |
| Leads and enquiries | 7.0 | 7.3 | 8.5 | **8.8** | We turn the studio's *own* channels (WhatsApp, Instagram, page) into booked dates fastest. No marketplace needed |
| Crew and team roles | 7.5 | 7.6 | 8.5 | **9.0** | Crew need no app or login and never clash; every role opens to its own Today |
| Post-production deliverables | 7.0 | 7.4 | 8.5 | **9.2** | Online album proofing plus a family-facing progress page Wedza doesn't link up |
| Studio page and marketing | 7.0 | 7.0 | 8.5 | **8.8** | One look runs from page to quote to gallery to guest page; reviews collected after delivery |
| Reports and accounting | 7.0 | 7.3 | 8.0 | **9.0** | A CA-ready month: GST, Tally export, cash-flow forecast, booking cost sheet |
| Desktop: culling, tethering, album | 2.0 | 4.5 (prototype, not packaged or validated) | 9.0 | **7.5 → 8.5** | Explainable culls that learn the photographer's taste, on Windows; the keepers go straight to the web gallery |

Desktop is the only area where beating Wedza outright is not realistic yet. Its retouch and album design are
years of work. The aim there is to **win on culling and hand-off** and match the rest later.

### 0.2 Guardrails (apply to every item)

1. **Rejected scope stays rejected:**
   - contracts and e-sign
   - profit per wedding
   - a client portal (the tracking page is approved)
   - crew logins and crew accepting jobs
   - lead ownership and round robin
   - a sales board or enquiry pipeline
   - Mac app, mobile apps, desktop sync
   - marketplace, other languages

   Items that touch these are marked **⚠️ owner decision** with a version that fits inside scope.
2. **No hardcoded prices.** Plan gates go through config like `WEB_QUOTE_PLANS` and `plans.*`.
3. **Cost first.** Anything with a running cost (WhatsApp templates, Claude API calls, custom hostnames, the
   Razorpay partner route) gets a per-studio daily cap and an off switch, like the existing SMS/WhatsApp switches.
4. **Privacy.** Guest and family data stays scoped to the event or booking, and nothing exports guest phone numbers.
5. **Done means:**
   - pytest integration test, plus Vitest for UI logic
   - OpenAPI re-exported and types regenerated
   - checked in the browser at 1366, 768 and 375 px
   - feature map row updated only after testing
   - one Playwright run per wave, not per change

### 0.3 Sizes

S = up to 2 days · M = 3–5 days · L = 1–2 weeks · XL = more than 2 weeks (split before starting).

---

## 1. Quotations and document design: 8.3 → 9.4

**We have:** a quotation maker tied to the booking that autosaves, with versions, sent lock, per-function prices
and "Included" days. Also 24 templates over 8 layouts, 5 readable colour schemes, fonts, cover photo and
greeting, a WeasyPrint PDF, a family link with Accept or Ask for changes, a web quote behind a plan gate, and
staff opens not counted.

**Wedza leads on:**
- 56 layouts
- show/hide for about 35 fields, with click-to-highlight in the preview
- colour schemes generated from one hue
- web-quote sections: albums, About, Reviews, countdown, sticky Accept bar
- turning the studio's existing PDF into a template
- an owner default for itemised vs total-only pricing everywhere

**Our edge to push:** Wedza's web quote is a themed page. Ours can be the **booking's live sales page**: it knows
the functions, the dates' availability, the payment plan and the deliverables, and it hands off into the
tracking page the moment the family accepts.

| ID | Item | What exactly | Touches | Size |
|---|---|---|---|---|
| Q1 | **More layouts from switches, not pages** | Add the switches Wedza's study shows matter: header placement (left/centre/right/band), top box (plain/outline/solid/soft), table style (lines/boxed/striped/minimal), total bar (solid/outline/gradient), section order. 8 layouts × switches gives 40+ distinct looks; ship 16 new named presets (32 total → **40**). The presets are original designs: Indian wedding motifs (mandap arch frame, rangoli corner, marigold rule, temple-border band), plus modern and classic sets | `billing/render/design.py`, templates, `quote-templates.tsx` | L |
| Q2 | **Show/hide fields, click-to-highlight** | About 35 field switches (business, client, top box, services, totals, payment, footer). Clicking a switch scrolls to and outlines the field in the live preview with `data-field` anchors in the HTML | render templates, designer panel | M |
| Q3 | **Schemes from one colour** | Pick any colour → 6 schemes computed in OKLCH (Classic, Bold, Soft, Night, Ivory, Duo), each checked for ≥ 4.5:1 text contrast before it's offered. Extends today's 5 schemes and `POST /billing/document-palettes` | `design.py` | S |
| Q4 | **Itemised vs total-only default** | One studio default (with a per-quote override) that the PDF, web quote, WhatsApp text and invoice lines all follow | billing settings, renderers, message templates | S |
| Q5 | **Web quote v2: a selling page** | Sections:<br>• cover with couple names (optional script font), date chips and a countdown<br>• albums from the studio page photos (up to 6 × 8; reuse `profile` photos, no new storage)<br>• About<br>• Reviews (from S3 below)<br>• the quote by function with date tiles<br>• "Your payment plan" preview (from the booking's plan)<br>• "What you'll receive" (deliverables)<br>• Thank you with Accept / Ask for changes<br><br>Sticky bottom bar (number, total, Accept) after the cover. Light: no JS animation libraries, images through the signed `/img` route, within the gallery JS budget | `web_quote.py`, `web-quote.tsx` | L |
| Q6 | **Per-quote personal touch** | Cover photo, note and album choice per quote, overriding the studio default ("Use for every quote" + override) | quote editor Design tab | S |
| Q7 | **Choose your package on the page** | The studio can send 2–3 package options in one quote. The family taps one and adds add-ons on the web quote. The total updates live, Accept records the chosen option, and the studio confirms the agreed version. *Wedza has one quote = one price* | `documents.py` (options on a version), web quote | L |
| Q8 | **Quote analytics** | Opens, last opened, which sections were viewed, time on page, device. "Opened 3× today, not accepted": a NextStep card on the booking suggests a follow-up. Staff opens are excluded (already built) | `web_quote.py` events table, booking NextStep | M |
| Q9 | **Validity and nudges** | Validity date on the quote. Two days before expiry the studio gets a reminder with a ready WhatsApp draft (the studio sends it: no template cost). Expired quotes show "Ask the studio to renew" | billing, maintenance hourly job | S |
| Q10 | **Make a template from my PDF** | The studio uploads its current quote PDF or image. Claude (vision, structured output) maps it onto our switches (layout, fonts, colours, header, table, field order) and shows a draft design to fine-tune. Nothing is stored except the resulting settings. Capped per studio per day | `ai_entry` provider, designer | M |
| Q11 | **Compare versions** | The family and the studio see what changed between v2 and v3 (added, removed, price changes), highlighted on the web quote and the booking | `documents.py` diff, UI | M |
| Q12 | **Duplicate a quotation to another booking** | For a similar family; dates and functions come from the target booking | quote editor | S |

**Beat test:** a family opens the quote on a ₹8k Android over 4G. It renders in under 2.5 s (LCP), shows their
names, photos and plan, and they accept a chosen package in 2 taps. Our 40 looks pass contrast automatically;
Wedza's 56 don't promise that.

---

## 2. Billing and collecting payments: 8.0 → 9.2

**We have:**
- invoices with GST presets, numbering and versions; receipts, payments and the account book
- billing passcode; letterheads; exact-balance UPI QR
- payment plans with instalments; "I've paid" with UTR or screenshot, which the studio approves
- the tracking page; suppliers; expenses; GST monthly report; USD for US studios

**Wedza leads on:** the payment schedule shown beside payment instructions, online checkout through its
marketplace, and polish around reminders.

**Our edge to push:** an end-to-end loop where a payment records itself, ending in a file the studio's CA
can import.

| ID | Item | What exactly | Touches | Size |
|---|---|---|---|---|
| B1 | **Reminders that follow the plan** | For each instalment:<br>• the owner sets the rule once (e.g. 3 days before, on the day, 3 days after, then weekly × 2)<br>• each reminder is a ready WhatsApp draft the studio sends in one tap (free), or an automatic template message when the studio turns it on (counted against a per-studio monthly cap and shown on the plan page)<br>• stops the moment the instalment is paid | `billing/plan.py`, maintenance job, message templates | M |
| B2 | **Pay online with the studio's own Razorpay** ⚠️ | The studio connects its own Razorpay account (key and secret stored encrypted, like the WhatsApp token). Each instalment gets a payment link. A verified webhook records the payment, issues the receipt and moves the plan. The money never passes through us. ⚠️ Owner decision: connecting studio keys is a new integration; Razorpay Route/partner onboarding is the alternative | new `billing/collect.py`, webhook, `secure-code-guardian` review | L |
| B3 | **UPI per instalment** | The exact-amount UPI QR and intent link for the **next due** instalment, not only the full balance, on the tracking page and in reminders | tracking page, invoice | S |
| B4 | **Auto-match "I've paid"** | When a UTR is entered, check it isn't a duplicate. When a screenshot is sent, Claude reads amount, date and UTR into the approval form for the studio to confirm (extends Fill with AI) | `ai_entry`, plan approval | S |
| B5 | ~~(Later 2026-12-11)~~ **Bank statement reconcile** | Upload a bank CSV or XLS (HDFC, ICICI, SBI, Axis, Kotak formats + generic). Rows are matched to open instalments by amount, date and UTR. The studio ticks the matches and payments are created in bulk. The statement is parsed and dropped, never stored | new `billing/reconcile.py` | M |
| B6 | **Credit notes and refunds** | A GST credit note against an invoice (full or part), a cancellation refund with a reason, kept apart from the original invoice; the GST report nets them | billing models, render, `gst_report.py` | M |
| B7 | ~~(Dropped 2026-12-11)~~ **TDS received** | Mark that a corporate client deducted TDS (section, %, amount). The balance closes correctly and a TDS receivable line feeds reports | payments, reports | S |
| B8 | **Payment-plan presets** | Saved plans such as "30% booking / 40% a week before / 30% on delivery", picked on the booking, with dates worked out from the function dates | settings billing, `plan.py` | S |
| B9 | **Receivables view** | Ageing (0–30, 31–60, 61–90, 90+) across bookings. "Due this week" on Today. One-tap reminder from each row | `reports/service.dues`, Today | S |
| B10 | **Multiple payers** | Instalments can be paid by different family members (bride's side, groom's side), with the payer name on the receipt | payments | S |

**Beat test:** a booking with a 3-part plan goes from sent to fully paid with no manual typing of amounts.
Reminder → link or UPI → webhook or "I've paid" → receipt → GST report. The month exports to Tally (R2).

---

## 3. Leads and enquiries: 7.3 → 8.8

**We have:**
- studio page with consent enquiry form and embed
- channel links (`?via=`), QR and funnel by channel
- date availability and time slots
- follow-ups with reminders
- Enquire from galleries and guest results
- Fill with AI for clients; turn a lead into a Query booking

**Wedza leads on:** a lead marketplace (out of scope), the AI lead from a WhatsApp screenshot, "received in the
last hour", grouped quoted/accepted/lost, and its lead tools.

**Our edge to push:** Indian studios get most leads on **WhatsApp and Instagram DMs**, not on marketplaces. We
catch those leads where they arrive and answer fastest. We already run on the studio's own WhatsApp Business
number.

| ID | Item | What exactly | Touches | Size |
|---|---|---|---|---|
| L1 | **Inbound WhatsApp becomes an enquiry** | A message to the studio's WhatsApp number from an unknown number creates a draft enquiry: name from the profile, phone, the text, and Claude-extracted dates, city, functions and budget. Replies inside the 24-hour window are free service messages. The studio sees it on Leads with a "Reply on WhatsApp" button. No auto-reply unless the studio turns one on | `studios/whatsapp_sender.py` webhook, `crm` | L |
| L2 | **Screenshot or paste to lead** | Extend Fill with AI to Leads: an Instagram DM or WhatsApp screenshot becomes a draft enquiry, asking a short choice question when the date is ambiguous | `ai_entry` | S |
| L3 | **Speed to lead** | "New in the last hour" badge, time to first reply per enquiry, and an alert when a lead is 30 min old with no reply (in-app; email optional). Funnel adds median reply time by channel | `crm`, notifications, Leads funnel | M |
| L4 | **Instant availability answer** | From any enquiry: "Check dates" shows free, tentative or busy for its dates and the crew free on them, with a one-tap WhatsApp reply ("15 Dec is open, here's our page / quote") | `bookings/capacity.py`, Leads | S |
| L5 | **Quote from the lead** | Draft a quotation straight from an enquiry (creates the Query booking silently), so the first quote goes out minutes after the enquiry | `crm` → `bookings` → quote editor | M |
| L6 | **Outcome and lost reasons** | Each enquiry ends as Booked, Lost (price, date taken, went elsewhere, no reply, other) or Spam. The funnel shows loss reasons by channel. This is not a pipeline board (rejected); it's a status and a report | `crm`, reports | S |
| L7 | **Duplicate guard** | The same phone or email as an existing client or open enquiry shows "Already a client / already enquired on 2 Dec" and offers to merge | `crm` | S |
| L8 | **Instagram link-in-bio page** | A light `/p/<slug>/links` page in the studio's look: Enquire, Check date, Latest work, Reviews, WhatsApp. Each tap is tracked by `?via=` | `profile`, public page | S |
| L9 | **Lead source revenue** | The funnel adds booked value and received money per channel: "Instagram: 14 enquiries → 4 booked → ₹9.2 L" | reports | S |
| L10 | **Lead assignment** ⚠️ | Lead ownership and round robin were rejected. Fallback inside scope: "Assigned to" for follow-up tasks only (tasks already have an owner) | – | – |

Marketplace: **out of scope** (rejected). Our answer is better conversion on the channels the studio already
owns. Re-check the score after L1–L4 ship.

**Beat test:** a WhatsApp enquiry arrives, and within 5 minutes and 4 taps the studio has replied with date
availability and sent a priced web quote. Its source is tracked all the way to received money.

---

## 4. Crew and team roles: 7.6 → 9.0

**We have:**
- roles: owner, manager, photographer, editor, sales, accountant, viewer, plus custom capabilities
- assigned-only bookings for crew-type members; per-booking editor access
- crew master list with rates and fees; per-function assignments with brief and fee
- clash warnings; crew schedule; WhatsApp crew brief

**Wedza leads on:**
- Crew Manager and Post-production Manager scopes
- personal role dashboards and a permission matrix
- sales and accounts seeing only their own or assigned records
- a central crew board, overnight shifts, suppliers in the assignment picker
- editors limited to chosen galleries or folders, with their own pay visible

**Our edge to push:** crew never need an app or login (crew logins and accepting jobs are rejected), yet they
get everything on WhatsApp plus a calendar file, and the studio can't double-book them.

| ID | Item | What exactly | Touches | Size |
|---|---|---|---|---|
| T1 | ~~(Dropped 2026-12-11)~~ **Two new roles** | `crew_manager` (crew and assignments, booking read, no money) and `post_manager` (deliverables, editors, media; no money). Capability sets live in `permissions.py`, no new mechanism | `core/permissions.py`, team UI | S |
| T2 | ~~(Dropped 2026-12-11)~~ **Permission matrix screen** | A Roles screen with capabilities as rows and roles as columns. Built-in roles are read-only; a custom role can be cloned from one. Each capability has a one-line plain description | team settings | M |
| T3 | ~~(Dropped 2026-12-11)~~ **"Only what's mine" scope** | A `*.read_own` option for sales (bookings and enquiries they created or are tasked on) and editors (deliverables assigned). Enforced in services with `ctx.require` + filter, with tests for cross-member 404s | services, permissions | M |
| T4 | ~~(Dropped 2026-12-11)~~ **A Today for each role** | Today adapts by capability. Photographer: my next functions, call times, venue maps. Editor: my deliverables by due date. Accountant: due instalments and approvals. Sales: new enquiries and follow-ups. One page with role sections, not separate dashboards | Today page | M |
| T5 | ~~(Dropped 2026-12-11)~~ **Crew board** | A week or month grid of crew × days: assigned, free, marked unavailable, clash. Drag a crew chip onto a function to assign it; clash rules run on drop | `crew/schedule` | L |
| T6 | **Crew unavailability** | The studio marks a crew member away (dates or a range, reason). The picker and the board show it, and assigning anyway warns. No crew login (rejected) | `crew` model, clash check | S |
| T7 | **Overnight shifts and call times** | A function crossing midnight; a separate call time per crew member; travel time note | functions, brief | S |
| T8 | **Crew brief v2 with a calendar file** | One WhatsApp per crew member per booking: dates, call times, venue map links, on-day contacts, the crew list with roles and phones, their brief and fee. Attached `.ics` via a signed link, read-only, no login. A re-send flags what changed since the last brief | crew share, new signed `.ics` route (rate limited) | M |
| T9 | **Suppliers in the assignment picker** | Outside vendors (drone, LED wall, album printer) can be assigned to a function like crew, with clash checks | `billing/suppliers` ↔ assignments | M |
| T10 | **Crew payouts** | Per crew member: earned (assignment fees), paid (expenses linked to that crew), owed. "Pay ₹X" records the expense. Report by month. This is not payslips (rejected) | expenses, crew page, reports | M |
| T11 | **Editor scoped to folders** | Editor access by booking and, optionally, by folder, and only to their assigned deliverables. The editor sees their own pay per deliverable when the owner allows it | `OrderEditor`, media permissions | M |

**Beat test:** 3 weddings on the same Saturday. The crew manager staffs all functions from the board with no
clash. Every crew member gets one WhatsApp with a calendar file. No one besides the studio needed an account.

---

## 5. Post-production deliverables: 7.4 → 9.2

**We have:** a deliverables tracker per booking (or from the quotation) with status, owner, due date, link,
team note and family note. Late items show first. Assignees can edit only some fields, the family sees chosen
items, and films and dispatch dates and courier labels are built.

**Wedza leads on:** up to 12 deliverables per order with owner and photo, late and upcoming across orders, a
post-production manager role, and online proof links for albums.

**Our edge to push:** **online album proofing** that the family uses on a phone, linked to their selection and
the tracking page. Plus deliverable stages that know an album's real lifecycle.

| ID | Item | What exactly | Touches | Size |
|---|---|---|---|---|
| P1 | **Auto-create on Mark as booked** | The agreed quotation's deliverables become tracker items, with due dates from studio SLAs (e.g. teaser 7 days after the last function, album 45 days after selection closes) | `deliverables.py`, settings | S |
| P2 | **Stages per deliverable type** | Studio-defined stages per type, e.g. Album: waiting for selection → designing → family review → revisions → printing → dispatched → delivered. Film: editing → family review → final. Every type can use one simple Not started / In progress / Done | `deliverables.py`, settings | M |
| P3 | **Album proofing online** | The studio uploads album spreads (JPG, through the existing web-copy pipeline; spreads are not originals). The family flips through them on the phone at `/g/<code>/album`, comments on a spread or a pinned point, and requests changes or approves. Each round is a version with a revision count against the package limit (e.g. 2 free rounds). Approval moves the stage to printing. Watermarked, signed URLs, light route | new `gallery/proofs.py`, client gallery route | L |
| P4 | **Selection hands into design** | When selection is submitted: the album deliverable moves to "designing", the editor is notified, and the picks list (filenames, existing copy) and RAW lookup from `desktop-cull` (D6) are one click away | `deliverables`, selection submit | S |
| P5 | **Workload board** | Across bookings: by editor, by due week, late first. Each editor's load in items and estimated hours (an hours estimate per type). Reassign by drag | `/deliverables` | M |
| P6 | **Family progress notifications** | When a family-visible item changes stage, the tracking page updates and, optionally, the family gets a WhatsApp ("Your album is in printing"). Template messages are capped and the studio switches them on | notifications | S |
| P7 | **Due-date risk** | Amber when the item is in an early stage and due within X days, red when overdue. Daily digest to the post manager | maintenance job | S |
| P8 | **Deliverable photo and link** | A cover photo (from the gallery), a final link (Drive or film), and dispatch details tied to the courier label already built | `deliverables` | S |

**Beat test:** after selection, the album goes to design. The family reviews 30 spreads on their phone, leaves
6 pinned comments, approves v2, and watches "Printing → Dispatched (tracking no.)" on the same tracking page,
without a call to the studio.

---

## 6. Studio page and marketing: 7.0 → 8.8

**We have:** a public studio page with about, price list, 12 photos, reviews, enquiry form, greyed booked dates,
slots, channel links, QR, embed and funnel. Guest-page looks with six templates are new, white label is built,
and the follow card and optional Google review card are allowed.

**Wedza leads on:** a hosted storefront, reviews from the studio's website, its marketplace (out of scope) and
custom domains on higher tiers.

**Our edge to push:** **one brand look across every surface the family sees:** page → web quote → tracking page →
gallery → guest page → PDFs. Plus reviews collected at the happiest moment, right after delivery.

| ID | Item | What exactly | Touches | Size |
|---|---|---|---|---|
| M1 | **Page looks from the guest-brand system** | The studio page uses the same 6 looks, studio palette and cover as the guest pages (`features/guest-brand`), so one choice styles both | `profile` page, `guest-brand/look.ts` | M |
| M2 | **Sections and order** | Cover, About, Featured weddings (galleries the couple allowed as public, chosen by the studio), Packages (from Settings, Packages, prices optional), Reviews, FAQ, Availability, Enquire. Each section can be shown or hidden and reordered | `profile` | M |
| M3 | **Collect reviews after delivery** | When a gallery is delivered or the album dispatched, the family (not guests) gets an optional ask: stars and a few words on our page, with the Google review link shown after (allowed, never a gate). The studio approves before a review goes public | `profile` reviews, gallery, deliverables | M |
| M4 | ~~(Later 2026-12-11)~~ **SEO basics** | `schema.org` LocalBusiness + Review markup, OG images rendered in the studio's look, sitemap of public studio pages, fast LCP. The page is a real place the studio can rank | Next metadata, OG route | S |
| M5 | **Own domain** ⚠️ | `photos.studio.com` for the page, quotes, galleries and guest pages through Cloudflare custom hostnames. ⚠️ Running cost per hostname: owner decision on price and plan; gated through config | infra, middleware | L |
| M6 | ~~(Later 2026-12-11)~~ **Instagram posts** | The studio picks posts to show (Instagram oEmbed, no stored copies), or uploads up to 12 photos as now | `profile` | S |
| M7 | ~~(Later 2026-12-11)~~ **Featured wedding stories** | A delivered gallery can become a public story: cover, 12–24 chosen photos, couple names (only with the couple's tick), the studio's note. It links back to Enquire. No face search, no guest data | `gallery` public flag, `profile` | M |
| M8 | ~~(Later 2026-12-11)~~ **Campaign links and QR kit** | Ready links and printable QR cards for Instagram bio, Google profile, expos and visiting cards, each tracked by `?via=` | `profile` | S |

**Beat test:** a couple finds the studio on Instagram, opens the link page, sees a past wedding story in the
studio's look, checks their date, enquires. The quote, tracking page and gallery that follow all look the same.

---

## 7. Reports and accounting: 7.3 → 9.0

**We have:** reports for monthly figures, dues, crew and bookings, with Excel export; the GST monthly report with
input tax credit and a reminder on the 5th; suppliers; a CSV ZIP of business data; and received/spent/net.

**Wedza leads on:** project value, net profit and margin per event, grouped orders, overhead in total profit,
and auditor exports.

**Our edge to push:** **the CA-ready month**: GST + Tally + bank reconcile + TDS in one close, plus a cash-flow
forecast from the payment plans.

| ID | Item | What exactly | Touches | Size |
|---|---|---|---|---|
| R1 | ~~(Dropped 2026-12-11)~~ **Month close** | One screen per month:<br>• unreconciled payments (B5)<br>• missing bills<br>• GST summary and TDS<br>• "Send to CA": the GST Excel, sales and purchase registers, receipts list and Tally file, as one emailed ZIP link (signed, expiring)<br><br>A tick marks the month closed, and edits after that are flagged | `reports`, `exports` | M |
| R2 | ~~(Dropped 2026-12-11)~~ **Tally Prime export** | Sales vouchers, receipts, purchase vouchers (from expenses with a supplier GSTIN), credit notes, as Tally XML, with ledger name mapping saved per studio. A Zoho Books CSV is the second format | new `exports/tally.py` | L |
| R3 | ~~(Dropped 2026-12-11)~~ **Cash-flow forecast** | The next 12 weeks of money due in (instalments by due date, weighted by status), crew payouts owed (T10) and recurring expenses: "Expected in: ₹4.1 L, out: ₹1.3 L". Built from data we already have | `reports` | M |
| R4 | **Booking cost sheet** ⚠️ | Per booking: agreed value, received, crew fees, suppliers and expenses linked to it, balance. ⚠️ "Profit per wedding" was rejected. This sheet shows costs against value **without** calling it profit. Owner decision: allow it, or keep costs only | `reports`, booking Money tab | M |
| R5 | **Year view and comparisons** | This year vs last: bookings, booked value, received, average booking value, wedding-season months, by source (L9) | `reports` | S |
| R6 | **Expense categories and overheads** | Categories (rent, equipment, software, travel, marketing) and a monthly overhead. The P&L by month (studio level, not per wedding) | expenses, reports | S |
| R7 | ~~(Dropped 2026-12-11)~~ **Saved views and scheduled email** | Any report filter saved, and a weekly or monthly email to the owner or the CA. The job runs on Procrastinate | reports, jobs | S |
| R8 | ~~(Dropped 2026-12-11)~~ **Accountant role polish** | The accountant opens straight into the month close; billing passcode rules apply | T4 | S |

**Beat test:** on the 3rd of the month the accountant clicks "Send to CA". The CA imports the Tally file with no
re-typing, and GST is filed from our report.

---

## 8. Desktop: culling, tethering, album: 4.5 → 7.5 (V1 desktop) → 8.5

⚠️ **Owner decision first.** CLAUDE.md puts the Windows desktop (Tauri 2) after the web app, and rejects
desktop sync and the Mac app. `desktop-cull/` already exists as a Python offline culler with a PyInstaller spec.
This plan assumes the owner allows **Windows culling and hand-off only**. Tethering via camera SDKs, retouch and
album design stay later.

**We have (prototype):** verified card import with resume, multi-camera clock alignment, the AI Select cascade
(eyes-first blur, closed eyes, mid-speech, duplicates, best per burst) with a reason on every photo,
presets, review buckets, People and VIP, Wedding Story highlights, XMP for Lightroom, Capture One and Photo
Mechanic, and **Learn my taste**. It is not validated on real data and not packaged or signed.

**Wedza leads on:** a shipped, polished Mac app with tethering, AI edit and retouch, album design and print.

**Our edge to push:**
- every cull is explained and can be undone
- it learns the photographer's taste
- People works on every Windows laptop
- the keepers upload straight into the booking's gallery

| ID | Item | What exactly | Touches | Size |
|---|---|---|---|---|
| D1 | **Validate on real data (owner runs it)** | The owner runs `evaluate_accuracy.py` on consented events and reports numbers only (top-1 per burst, keeper recall, false blink and soft flags, speed, peak memory). **No photos are viewed by Claude.** Exit bar: keeper recall ≥ 95%, false reject ≤ 3%, 5,000 frames in under 15 min on 8 GB Windows | `desktop-cull/` | M (owner time) |
| D2 | **Calibrate the presets** | Tune the blink and speech thresholds per preset for spectacles, dim receptions, side profiles and darker skin under warm light, from D1 numbers | `cull/` config | S |
| D3 | **Folder-watch tethering** | Watch the folder the camera software writes to (EOS Utility, Nikon Webcam Utility, Sony Imaging Edge): live counts, instant scoring, auto-backup to a second drive. Real SDK tethering stays later | `cull/` watcher | M |
| D4 | **Sign in and send to the gallery** | Sign in with the studio account (device flow, opaque token; no stored password). Pick the booking and function, and upload the approved keepers' JPEGs through the existing resumable upload API, so web copies, faces and Drive forwarding happen as today. Originals stay local or go to Drive | new device-auth endpoint, upload API | L |
| D5 | **Windows build** | PyInstaller → signed installer (code-signing certificate ⚠️ yearly cost), auto-update check, crash log opt-in. The Tauri 2 shell is later and doesn't change the engine | build pipeline | M |
| D6 | **Client picks back to RAW** | Pull a submitted selection from the web app: match filenames and capture times to local RAWs, review ambiguous matches, copy them into `Selected/<Function>/`. This feeds P4 | `cull/`, selection export API | M |
| D7 | **Scene and ritual names** | The optional OpenCLIP pass by chapter, downloaded on demand (not bundled), licence checked | `cull/` | M |
| D8 | **Album auto-layout (later)** | Lay out chosen photos into spreads with simple templates; export JPG spreads straight into album proofing (P3). This is the bridge to Wedza's album design | new | XL (split) |
| D9 | **Retouch (later)** | Out of this plan. Needs recipes, masks and colour science, plus licence-clean models | – | – |

**Beat test:** 5,000 frames from 2 bodies are culled in under 15 min on an 8 GB Windows laptop. The
photographer accepts at least 95% of suggestions, and the keepers appear in the booking's gallery without a
browser upload.

---

## 9. Cross-cutting work that raises every score

| ID | Item | Why | Size |
|---|---|---|---|
| X1 | **Hands-on re-score against Wedza** | Before Wave 1 and after each wave, score both products with the same rubric (UI, Flow, Integration, Captured, Shown). Wedza is checked read-only in the owner's partner account, nothing saved, with screens noted in words, not copied | S per wave |
| X2 | **Phone speed budget** | Web quote, tracking page, album proof, guest and gallery routes: LCP < 2.5 s on throttled 4G, JS budget enforced in CI | M |
| X3 | **Message-cost meter** | One place showing WhatsApp template sends this month against the cap, by feature (reminders, progress, reviews) | S |
| X4 | **Help in context** | Each new screen gets a short "How this works" sheet. The help card in the sidebar is already planned | S |
| X5 | **Live-credential pass** | Razorpay, WhatsApp Cloud, Drive and Claude API are tested with real test-mode keys before the beta. Many "Built, needs credentials" rows still need this | M |

---

## 10. Order of work

Each wave is about 2–3 weeks, ends with tests, a feature-map update, one Playwright run and a re-score (X1).
The waves are ordered by **score gain per week** and by what later items need.

| Wave | Theme | Items | Why this order |
|---|---|---|---|
| **0** (1 wk) | Decisions + baseline | Owner decisions (§11), X1 baseline, X5 live-credential pass | Unblocks B2, M5, R4, desktop |
| **1** (3 wks) | **Money collects itself** | B1, B3, B4, B8, B9, B10, Q4, Q9, Q12, R5, R6 | Mostly small items on code we have; big gains in billing and reports |
| **2** (3 wks) | **From enquiry to quote in 5 minutes** | L1, L2, L3, L4, L5, L6, L7, L9, Q8, Q11 | Closes the largest gap (leads) and uses Wave 1's reminders |
| **3** (3 wks) | **The selling quote** | Q1, Q2, Q3, Q5, Q6, Q7, Q10, M3 | The biggest design lift; Q5's Reviews section needs M3, so M3 is done here |
| **4** (3 wks) | **Crew and team** | T1–T4, T6–T8, T10, T11 | Mostly scope and UI on existing models |
| **5** (3 wks) | **After the shoot** | P1–P8, T5, T9 | The album proof is the standout; the board pairs with the crew board |
| **6** (3 wks) | **The CA-ready month + brand** | B5, B6, B7, R1, R2, R3, R4, R7, R8, M1, M2, M4, M6, M7, M8, L8 | Tally needs credit notes and TDS first |
| **7** (parallel, owner-paced) | **Desktop culling** | D1 → D2 → D3 → D5 → D4 → D6 → D7 | Can run beside Waves 1–6 because D1 is owner time. D4 needs only the existing upload API |
| Later | Domain + album design | M5, D8, B2 (if approved), D9 | Cost and size |

**Expected scores after each wave (if the waves land as planned):**

| Area | Now | W1 | W2 | W3 | W4 | W5 | W6 | Wedza |
|---|---|---|---|---|---|---|---|---|
| Quotations | 8.3 | 8.5 | 8.7 | **9.4** | | | | 9.0 |
| Billing | 8.0 | **8.7** | | | | | **9.2** | 8.5 |
| Leads | 7.3 | | **8.6** | | | | **8.8** | 8.5 |
| Crew and team | 7.6 | | | | **8.7** | **9.0** | | 8.5 |
| Post-production | 7.4 | | | | | **9.2** | | 8.5 |
| Studio page | 7.0 | | | 7.6 | | | **8.8** | 8.5 |
| Reports | 7.3 | 7.7 | 8.0 | | | 8.3 | **9.0** | 8.0 |
| Desktop | 4.5 | → 7.5 when D1–D5 ship | | | | | | 9.0 |

By the end of Wave 6 (about 18 weeks), Slate leads Wedza in 7 of the 8 areas, on top of the 6 areas it already
led. Desktop stays behind until album design (D8) and retouch are built.

---

## 11. Owner decisions

**All eight approved by the owner on 2026-12-08, as recommended.**

| # | Decision | Approved answer | Blocks |
|---|---|---|---|
| O1 | Studio connects its own Razorpay for client payments (B2) | **Yes**, the studio's own keys; we never hold the money | B2 |
| O2 | Own domain or subdomain per studio (M5): plan, price and running cost | Later; gate it to the top plan through config | M5 |
| O3 | Booking cost sheet without the word "profit" (R4) | Yes. It is the most-asked report, and it stays a cost view | R4 |
| O4 | Windows desktop culling now (D1–D7), ahead of the "later" platform order | Yes, culling and hand-off only; tethering SDKs, retouch, album design and Mac stay out | Wave 7 |
| O5 | Automatic WhatsApp template messages (B1, P6, M3): monthly cap per plan | On by studio choice, capped; drafts the studio sends itself stay free | B1, P6, M3 |
| O6 | Two new roles: crew manager and post manager (T1) | Yes | T1, T3 |
| O7 | Code-signing certificate for the Windows build (D5) | Yes when D1 passes | D5 |
| O8 | Featured wedding stories need the couple's consent (M7) | Yes, an explicit tick by the couple, removable at any time | M7 |

---

## 12. Risks

| Risk | Mitigation |
|---|---|
| Scope creep into rejected items (a pipeline board, contracts, crew logins) | Each item is checked against §0.2; items marked ⚠️ wait for §11 |
| WhatsApp template costs grow | Drafts first, caps, cost meter (X3) |
| Web quote and album proof get heavy on low-end phones | JS budget and LCP checks in CI (X2) |
| Tally XML formats vary by version | Target Tally Prime 4+; ledger mapping screen; test files from the owner's CA |
| Culling accuracy unproven | D1 exit bar before any packaging or marketing claim |
| Face model licence still open | Guest AI and desktop People stay behind the provider interface; no claims until O-decision on the model |
| Wedza ships the same features | Our edge is how the parts connect (quote → plan → tracking → gallery → proof), and that is harder to copy than any single feature |
