# US market and competitor analysis: can Studio Slate launch in the US?

Written 2026-11-20. Desk research from public sources (listed at the end), plus a scan of our own code.
Figures from vendor or affiliate blogs are marked as such; verify prices on vendor pages before using them.

**Short verdict:** a general US launch is **not feasible now**. A narrow launch aimed at **South Asian
wedding photographers in the US** is **feasible as a phase-2 move (after India traction)**, but only after
about 2–3 months of US-readiness work and a legal review of face recognition under Illinois BIPA.

---

## 1. Market size

| Measure | Figure | Source / note |
|---|---|---|
| US marriages per year | ~2.0 million (2,041,926 in 2023) | CDC, via Walnut Invest |
| Couples hiring a photographer | 88% | The Knot 2026 Real Weddings Study (2025 weddings) |
| Average photographer spend | $3,000 | The Knot |
| Average wedding cost / guests | $34,000 / 117 guests | The Knot |
| Photographer spend per year | **≈ $5.3 billion** | 2.0M × 88% × $3,000 (our estimate) |
| Photographers (all kinds) | ~145,000 jobs (2025), −1% projected to 2035 | BLS |
| Wedding photographers | ~100,000 (dated, ~2008 estimate) | SLR Lounge |
| Weddings per photographer business | ~21 a year | SLR Lounge (2008 survey) |

**Software spend.** A typical US wedding photographer pays for a CRM ($16–129/month) plus a gallery
($11–50/month), so roughly **$500–1,500 a year**. With ~100k wedding photographers, CRM + gallery software
for this segment is a market of very roughly **$50–150M a year**. Large, but already well served.

### The niche that fits us: South Asian weddings in the US

| Measure | Figure | Note |
|---|---|---|
| Indian-alone population | ~5.4M (5.9M incl. multiracial) | 2025 ACS, via IANS; 4.8M in 2022 (Pew) |
| Growth | ~55% from 2010 to 2020 | Carnegie |
| Marriages if at the national rate (6.1 per 1,000) | ~33,000 a year | our estimate, Indian-origin only |
| Multi-day South Asian-style weddings | **~15,000–30,000 a year** | our estimate: some marriages are small or inter-cultural; Pakistani, Bangladeshi, Sri Lankan, Nepali weddings add to it |
| Specialist studios | **~1,000–2,000** | our estimate: 15–25 such weddings each; clusters in NJ/NY, Bay Area, Dallas/Houston, Chicago, Atlanta, DC |

These weddings look like our Indian product: several functions (Mehendi, Sangeet, Haldi, wedding,
reception), 300–600 guests, team shoots with several crew, large photo counts, and guests who live on
WhatsApp. Budgets are well above the US average. No reliable count exists, so treat the estimates as a range to test.

---

## 2. Competitors

### a) Studio management / CRM (bookings, proposals, invoices, contracts)

| Product | Price (2026, as reported) | Notes |
|---|---|---|
| HoneyBook | $29 / $49 / $109 per month (annual) | Market leader; proposals + contracts + payments in one; earns on payments |
| Dubsado | ~$40/month | Very customisable, hard to set up |
| Studio Ninja | ~$16–27/month | Budget pick for photographers; plan limits on active jobs |
| 17hats | ~$45–60/month | Long-time photographer favourite |
| Sprout Studio, Táve / VSCO Workspace | — | Photographer-specific all-in-ones |
| Pixieset Studio Manager | bundled with Pixieset | Gallery company moving into CRM |

A survey of 173 photographers found no single winner (17hats and Pixieset 17% each, Sprout 13%, Studio
Ninja 11%, HoneyBook and VSCO Workspace 10%). The market is fragmented, and switching is common.

### b) Client galleries and delivery

| Product | Price (2026, as reported) | Face search |
|---|---|---|
| Pic-Time | from ~$26/month; free tier | **Yes**: guest selfie search since Nov 2025, can be made mandatory; says selfies aren't stored |
| Pixieset | ~$30 Pro / $50 Ultimate per month | Not found |
| ShootProof | free; $10.99–50/month | Not found |
| CloudSpot | free core / ~$19/month (sources conflict) | Not found |

### c) AI face-matched event delivery

Waldo Photos (US, camps/schools/events, revenue-share model), Kamero, FotoOwl and Samaro (India-born,
selling globally), Fotify. Prices are mostly unpublished. This category is growing but crowded, and
Pic-Time already brings face search to wedding galleries.

### d) Where Studio Slate stands against them

| Area | Studio Slate | US incumbents |
|---|---|---|
| Multi-function weddings (named functions, dates, venues) | **Strong** | Weak: one event per job is the norm |
| Crew master list, crew/date clash warnings | **Strong** | Weak or missing |
| Query vs Booked, tentative dates | **Strong** | Partly (leads pipelines) |
| Quotation versions, packages | Good | Good (HoneyBook proposals) |
| Album selection with several selectors and merge | **Strong** | Basic favourites/proofing |
| Face-matched guest delivery on WhatsApp | **Strong** for the diaspora | Pic-Time selfie search (web only) |
| Originals in the studio's own Google Drive | **Low cost** | They host originals (that's what you pay for) |
| **Contracts + e-signature** | ✗ (rejected scope) | **Table stakes** |
| **Payment schedules / instalments** | ✗ (rejected scope) | **Table stakes** |
| **Client portal** | ✗ (rejected scope) | Common |
| **Card / ACH payments to the studio** | ✗ (Razorpay only, for our plan) | **Table stakes**, often the vendor's main revenue |
| Review requests, lead/enquiry pipeline | ✗ (rejected scope) | Common |
| Print and product sales in galleries | ✗ | Core revenue for Pixieset, Pic-Time, ShootProof |

**Takeaway:** we win on the shape of a South Asian wedding; we lose on the basics every US photographer
expects. Several of those basics are on our "Do NOT build" list because Indian studios don't use them.
A US launch would mean re-opening those decisions.

---

## 3. Legal and compliance risks

1. **Illinois BIPA (the big one).** It requires written consent before collecting faceprints, a public
   retention policy, and allows private lawsuits with statutory damages ($1,000 per negligent violation,
   $5,000 per reckless one). A class of graduates was certified against **GradImages**, a ceremony
   photographer that matched faces in event photos. That is almost exactly our TF1 flow. Our guest consent
   screen and selfie deletion help, but **everyone else in the photos is indexed without consent**, which
   is the exposure in GradImages.
2. **Texas CUBI and Washington's law.** Notice and consent before capturing biometric identifiers for a
   commercial purpose. Enforcement is by the Attorney General (Texas settled with Meta for $1.4B). Texas's
   TDPSA also treats biometrics as sensitive data needing opt-in.
3. **State privacy laws** (California CCPA/CPRA and ~20 others): privacy notices, deletion rights,
   sensitive-data rules.
4. **SMS:** US business texting needs A2P 10DLC registration and TCPA consent. MSG91 won't work there.
5. **Sales tax:** photography services and digital products are taxed differently by state.

Mitigations: face indexing off by default, turned on per event; written studio + guest consent; no face
indexing for Illinois events (or Illinois-specific written releases) until a lawyer signs off; a published
retention schedule; US privacy counsel and cyber/E&O insurance before launch.

---

## 4. What US readiness would take in our code

A scan of `backend/app` and `frontend/src` finds India-specific code throughout:

| Item | Files touched (backend / frontend) | US change |
|---|---|---|
| Money in paise, ₹ formatting | 53 / 38 (paise), 4 / 13 (₹) | Currency per studio (USD in cents) |
| GST presets and invoices | 30 / 35 | US sales tax (e.g. Stripe Tax), no GSTIN |
| IST display, `Asia/Kolkata` | 8 / 2 hard-coded zones | Time zone per studio |
| Razorpay | 20 / 11 | Stripe for plans **and** Stripe Connect for studios' client payments |
| MSG91 SMS / phone OTP | 4 / 1 | Twilio with 10DLC, or email-first |
| Hosting in Mumbai / Hyderabad | infra | US region (R2 already global) |
| DPDP-only consent text | — | BIPA / CUBI / CCPA wording and flows |
| Missing table stakes | new | Contracts + e-sign, payment schedules (decide build vs integrate) |

Rough effort: **2–3 months** for one developer with Claude for localisation, Stripe, US tax, US hosting and
compliance flows; contracts, e-sign and payment schedules add **another 1–2 months**. Business setup
(a US entity or Stripe Atlas, US bank account, privacy counsel) runs alongside.

Good news: dates are already stored in UTC, money is already integer minor units, prices come from config,
the face model is behind an interface with an Apache-2.0 option (AuraFace), and Drive + R2 keep storage
costs low in any country.

---

## 5. Pricing benchmark (not a decision)

Pricing is still open (CLAUDE.md). For reference only: US photographers already pay ~$30–50/month for a
CRM and ~$25–50/month for galleries. A combined product for South Asian studios would sit around
**$35–60/month ($400–700/year)**: about 3–5× the ₹10,000/year Indian price, against similar running costs.

Illustrative niche revenue: 1,500 specialist studios × 15–25% share × ~$500/year ≈ **$110k–190k a year**.
Worth having, but on its own not a large business. Growth would come from multi-day and multicultural
weddings and team-based studios generally, where we must then compete on the full US feature set.

---

## 6. Feasibility scorecard

| Factor | Rating | Why |
|---|---|---|
| Market demand (general US) | Medium | Big spend, but saturated and well served |
| Market demand (South Asian niche) | **High fit, small size** | Real gap: multi-function weddings, crew, big guest lists, WhatsApp |
| Competition | High | HoneyBook, Pixieset, Pic-Time, ShootProof entrenched; Pic-Time has face search |
| Product readiness | Low | Missing contracts, e-sign, payment schedules, Stripe, sales tax |
| Legal risk | **High** | BIPA class actions over event face matching |
| Cost to serve | Good | Drive originals + R2 + CPU face AI work anywhere |
| Pricing power | Good | US prices are several times Indian ones |
| Go-to-market | Medium | Niche is reachable (vendor networks, Edison/NJ, Bay Area, Dallas, Instagram) |

## 7. Recommendation

1. **Don't launch in the US with V1.** Win the Indian beta first; the product, pricing and face model are still settling.
2. **Plan the US as a 1.1/Later wedge for South Asian wedding studios.** Lead with multi-function bookings,
   crew scheduling, selection and WhatsApp guest delivery: the things US tools don't do.
3. **Before then, decide** whether to build or integrate contracts, e-sign and payment schedules for the US
   only (they are rejected for India), and get a lawyer's view on BIPA.
4. **Cheap validation first:** interview 15–20 US South Asian wedding photographers and run a US waitlist
   page before writing US code. Pre-sales at ~$40/month would confirm the price band.
5. **Keep the code region-ready** at low cost now: per-studio currency, time zone and tax profile instead of
   new hard-coded INR/IST/GST.

---

## Sources

- [BLS: Photographers](https://www.bls.gov/ooh/Media-and-Communication/Photographers.htm)
- [The Knot: average wedding photographer cost](https://www.theknot.com/content/average-cost-wedding-photographer)
- [The Knot 2026 Real Weddings Study (Business Wire)](https://www.businesswire.com/news/home/20260218045442/en)
- [Walnut Invest: wedding cost statistics (CDC marriages)](https://walnutinvest.com/stats/wedding-cost-statistics)
- [SLR Lounge: wedding photography market size](https://slrlounge.com/?p=1508)
- [Pew: Indian Americans data snapshot](https://www.pewresearch.org/race-and-ethnicity/2024/08/06/indian-americans-a-survey-data-snapshot/)
- [Carnegie: Indian Americans survey](https://carnegieendowment.org/research/2025/06/indian-americans-social-survey-data)
- [Free Press Journal: Indian American population 5.4M](https://www.freepressjournal.in/world/indian-american-population-in-us-crosses-54-million-rises-by-315-lakh-in-a-year)
- [Maroo: best CRM for wedding photographers 2026](https://www.maroo.us/blogs/best-crm-wedding-photographers)
- [Agiled: best CRM for photographers](https://agiled.app/blog/best-crm-for-photographers) (vendor blog)
- [17hats review](https://proposalflowlab.pages.dev/reviews/17hats-review)
- [Hackceleration: Pixieset alternatives](https://hackceleration.com/labs/switch/pixieset)
- [Toolradar: Pixieset vs ShootProof](https://toolradar.com/compare/pixieset-vs-shootproof)
- [Toolradar: CloudSpot pricing](https://toolradar.com/tools/cloudspot/pricing)
- [Pic-Time AI search press release](https://www.accessnewswire.com/newsroom/en/business-and-professional-services/pic-time-reinvents-the-wedding-gallery-with-upgraded-ai-driven-f-1103772)
- [Pic-Time help: guest face scan](https://help.pic-time.com/en/articles/9655382-how-can-gallery-guests-view-or-search-the-gallery-using-face-scan)
- [Shotkit: live AI delivery apps](https://shotkit.com/live-ai-delivery-apps-for-event-and-wedding-photographers/)
- [Waldo Photos pricing](https://waldophotos.com/camps/pricing/)
- [ClassAction.org: GradImages BIPA suit](https://www.classaction.org/news/gradimages-hit-with-bipa-class-action-in-illinois-over-allegedly-unlawfully-use-of-graduates-facial-scans)
- [Mealey's: GradImages class certified](https://www.mealeys.com/mealeys/articles/2437625)
- [Blank Rome: Texas CUBI](https://blankrome.com/publications/meet-cubi-what-companies-need-know-about-texas-biometric-privacy-law)
- [Biometric Update: Texas and Washington laws](https://www.biometricupdate.com/202208/beyond-bipa-mitigating-biometric-data-legal-risks-under-texas-and-washington-biometrics-laws)
