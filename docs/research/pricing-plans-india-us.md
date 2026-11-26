# Studio Slate plans: India and US (proposal)

Written 2026-11-20. **A proposal for the owner to decide, not a decision.** Prices are entered in the
admin console (Plans, AI packs), never in code (CLAUDE.md). Competitor prices come from
`candids-in-competitor-research.md`, `pixaconnect-competitor-research.md`, `us-market-feasibility.md`
and the earlier India market notes; check vendor pages again before publishing.

**Goal:** stay well above running costs even for a studio that uses its full limits, and price against
what each market already pays.

---

## 1. What competitors charge

### India (per studio)

| Product | What it covers | Price |
|---|---|---|
| Camtom | Gallery + face search, Drive storage | ₹1,299 / ₹1,999 a year |
| Pixaconnect (Drive) | Gallery + face search, originals in Drive | ₹499 / ₹2,499 / ₹4,499 a year |
| Pixaconnect (cloud) | Same, hosted originals | ₹4,999 / ₹8,999 / ₹14,999 a year |
| FotoOwl | Gallery + face search + WhatsApp | ~$16–31 a month (≈ ₹1,300–2,600) |
| Candids (studio) | Guest photo sharing, face search | ₹4,999 / ₹12,999 / ₹29,999 a month |
| Candids Faces | Face search for one event | ₹1,499 per event |

Most Indian tools only do **delivery**. None of them cover bookings, crew, quotations, GST invoices and
album selection together, which is where Studio Slate earns a higher price. The owner's working price
was ₹10,000 a year.

### US (per photographer/studio, monthly)

| Product | What it covers | Price |
|---|---|---|
| HoneyBook | CRM, proposals, contracts, payments | $29 / $49 / $109 (annual billing) |
| Studio Ninja | Photographer CRM | ~$16–27 |
| Dubsado / 17hats | CRM | ~$40 / ~$45–60 |
| Pixieset | Galleries (+ studio manager) | ~$30 / $50 |
| ShootProof | Galleries | free; $11–50 |
| Pic-Time | Galleries; selfie face search on higher plans | from ~$26 |

A US studio usually pays for **a CRM and a gallery**: about **$55–160 a month** together.

---

## 2. What it costs us to run

Per wedding, from the earlier cost model and the admin cost dashboard's unit costs:

| | India | US |
|---|---|---|
| Wedding without face AI (web copies kept a year, Drive forwarding, selection, email) | ~₹60 | ~$0.75 |
| Extra when face AI + WhatsApp guest delivery is on | ~₹130 | ~$3 (US WhatsApp rates are higher) |
| Payment fees | Razorpay ~2.36% (2% + GST on the fee) | Stripe 2.9% + $0.30 per charge |
| Fixed costs (estimate) | ~₹25,000/month for production in Mumbai (AWS, email, monitoring); the beta on Oracle's free tier costs almost nothing | ~$250/month US hosting, ~$1,500/yr insurance, ~$800/yr US entity |

Originals stay in each studio's Google Drive, so the biggest cost of photo apps (storing full-size files)
is not ours. The costly parts are face AI and WhatsApp, so those are **metered** (AI events included,
then packs) instead of unlimited.

---

## 3. India plans (yearly, prices before 18% GST)

| | **Starter** | **Studio** (recommended) | **Pro** |
|---|---|---|---|
| Price | **₹4,999 / year** | **₹9,999 / year** | **₹24,999 / year** |
| Monthly option | ₹499 / month | ₹999 / month | ₹2,499 / month |
| For | Solo photographer, up to ~20 weddings a year | Growing studio with a team and crew | Large studio or multi-team operation |
| Active galleries (weddings with live galleries) | 20 | 60 | Unlimited (fair use ~150) |
| AI face-matching events included per year | 2 | 10 | 30 |
| Team members (logins) | 2 | 5 | 15 |
| Bookings, calendar, clash warnings, Today view | ✓ | ✓ | ✓ |
| Crew list and crew scheduling | ✓ | ✓ | ✓ |
| Packages, quotation maker, versions, PDFs | ✓ | ✓ | ✓ |
| GST invoices, payments, receipts, expenses | ✓ | ✓ | ✓ |
| Client album selection (multiple selectors, merge, reminders) | ✓ | ✓ | ✓ |
| Originals in your Google Drive, export of picks | ✓ | ✓ | ✓ |
| Gallery themes, watermark, your logo | ✓ | ✓ | ✓ |
| Leads and enquiries, tasks | ✓ | ✓ | ✓ |
| Gallery validity | 1 year | 1 year | 1 year |
| Support | Email | Email + WhatsApp | Priority WhatsApp |

**AI event packs (one-time, never expire):** 5 events ₹1,499 (₹300 each) · 20 events ₹4,999 (₹250 each).
That's well below Candids' ₹1,499 per event.

**Trial:** keep the existing 1-month trial with 1 AI event.

**Margins (worst case: a studio using every limit):**

| Plan | Price | Weddings | AI events | Our cost | Margin |
|---|---|---|---|---|---|
| Starter | ₹4,999 | 20 | 2 | ₹1,578 | 68% |
| Studio | ₹9,999 | 60 | 10 | ₹5,136 | 49% |
| Pro | ₹24,999 | 150 | 30 | ₹13,490 | 46% |
| AI pack 5 | ₹1,499 | – | 5 | ₹685 | 54% |
| AI pack 20 | ₹4,999 | – | 20 | ₹2,718 | 46% |

A typical studio uses about half its limits, so typical margins are around 75–80%. With a mix of 40%
Starter, 45% Studio and 15% Pro, the average studio leaves about ₹7,550 a year after its own costs,
so **about 40 paying studios cover ₹3 lakh a year of production fixed costs**.

**Positioning:** Studio at ₹9,999 matches the owner's ₹10k figure. It costs about what Pixaconnect
charges for hosted galleries alone (₹8,999), yet adds bookings, quotations, GST invoices and selection.
Starter at ₹4,999 competes with the delivery-only tools, so cheaper studios have a way in.

---

## 4. US plans (USD, sales tax extra where it applies)

| | **Starter** | **Studio** (recommended) | **Pro** |
|---|---|---|---|
| Monthly | **$29 / month** | **$59 / month** | **$99 / month** |
| Yearly (2 months free) | $290 / year | $590 / year | $990 / year |
| For | Solo photographer | Team shooting multi-day South Asian weddings | Large or multi-team studio |
| Active galleries | 20 | 60 | Unlimited (fair use ~150) |
| AI face-matching events included per year | 3 | 12 | 40 |
| Team members (logins) | 2 | 5 | 15 |
| Bookings, multi-function weddings, calendar, clash warnings | ✓ | ✓ | ✓ |
| Crew list and scheduling | ✓ | ✓ | ✓ |
| Packages, quotations, versions, PDFs | ✓ | ✓ | ✓ |
| Invoices with sales tax, payments, receipts, expenses | ✓ | ✓ | ✓ |
| Client album selection (multiple selectors, merge) | ✓ | ✓ | ✓ |
| Guest photo delivery by selfie, WhatsApp sharing | AI events | AI events | AI events |
| Originals in your Google Drive | ✓ | ✓ | ✓ |
| Support | Email | Email + chat | Priority |

**AI event packs:** 5 events $49 ($9.80 each) · 20 events $149 ($7.45 each).

**Margins (worst case, yearly billing):**

| Plan | Price | Weddings | AI events | Our cost | Margin |
|---|---|---|---|---|---|
| Starter | $290 | 20 | 3 | $33 | 89% |
| Studio | $590 | 60 | 12 | $98 | 83% |
| Pro | $990 | 150 | 40 | $262 | 74% |
| AI pack 5 | $49 | – | 5 | $17 | 66% |
| AI pack 20 | $149 | – | 20 | $65 | 57% |

Monthly billing adds Stripe's $0.30 per charge (about $3.60 a year), which barely changes these margins.
With a mix of 30% Starter, 50% Studio and 20% Pro, the average studio leaves about $520 a year,
so **about 10 paying studios cover US fixed costs** (hosting, insurance, entity). One-off legal advice
on face matching (Illinois BIPA) is extra.

**Positioning:** Studio at $59 costs less than a HoneyBook + Pic-Time stack (~$75+), and it does
multi-function weddings, crew scheduling and album selection, which those tools don't. It is **not**
a full HoneyBook replacement: there are no contracts, e-signatures or client card payments (rejected
scope). So it is priced below the combined stack, not above it.

---

## 5. What's needed before selling these

| Item | India | US |
|---|---|---|
| Enter prices and limits in the admin console | ✓ ready (plans already have price, active-event limit, AI events, gallery days) | needs a currency on plans and packs |
| Team-member limit per plan | small change: plans have no seat limit yet | same |
| Payment for plans | Razorpay (built) | **Stripe subscriptions (not built)** |
| Tax on our own plan invoices | GST 18% (built) | US sales tax on SaaS varies by state; e.g. Stripe Tax |
| Legal | – | Face-matching review under Illinois BIPA before turning AI on for US events |

## 6. Decisions for the owner

1. Approve or change the India prices (Starter ₹4,999 · Studio ₹9,999 · Pro ₹24,999 a year).
2. Approve or change the US prices ($29 · $59 · $99 a month).
3. Should team-member limits be part of the plans? It's a small code change.
4. Monthly plans in India too, or yearly only (Indian studios mostly pay yearly)?
