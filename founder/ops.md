# Operations: Studio Slate

This assumes a solo founder, with no team stated, running the beta on one Oracle Always Free server (ADR 0014). It covers the founding batch of up to 50 studios. 👁 marks a step a customer (studio, family or guest) sees.

## The daily cycle (wedding season)

1. **08:00 Check the night.**
   - Job queue: Drive forwards, face indexing, reminders.
   - Failed jobs, the Drive quota pauses, disk use, last night's backup to R2.
2. **08:30** 👁 **WhatsApp helpline.** Answer every founding studio's message from overnight (promised 9am–10pm IST).
3. **09:00** 👁 **Setups in the queue.** Enter package sheets and upcoming bookings for new founding studios (the 2-working-day promise).
4. **Through the day** 👁 **The product does the work:**
   - uploads to R2 staging, then display copies, then face indexing, then the forward to Drive;
   - families select;
   - reminders go out;
   - guests search.
   - The founder only steps in on alerts.
5. **17:00** 👁 **Selection deadlines and exports.** Check that every selection that closed today exported to Drive.
6. **21:00 Close.** The day's sign-ups, trials, payments and refunds go in the sheet. Check the weekly numbers (`marketing.md`).
7. **22:00** The nightly Postgres dump to R2 runs automatically. Check that it finished the next morning (step 1).

**Weekly (Monday):** restore-test one backup, review the error log, triage feature requests, check the founding count, reconcile Razorpay.

## Suppliers (every input in `numbers.json`)

| Input | Supplier | Public price / how to get it | Notes |
|---|---|---|---|
| Server | Oracle Cloud Always Free (oracle.com/cloud/free) | ₹0: up to 4 ARM cores and 24 GB RAM | Capacity in Mumbai/Hyderabad can be unavailable; keep the Hetzner/AWS fallback in ADR 0014 |
| | AWS Mumbai (later production) | Pay as you go (aws.amazon.com/pricing) | Ask before any always-on paid infra (CLAUDE.md) |
| Web copies and backups | Cloudflare R2 (developers.cloudflare.com/r2/pricing) | 10 GB free, then about $0.015 per GB a month, egress free | `numbers.json` has ₹1,500 a month: re-check once 10 studios are live |
| | Backblaze B2 (fallback) | about $6 per TB a month | |
| Originals | The studio's own Google Drive | ₹0 to us; the studio pays Google | 750 GB per day per user upload limit: queue and pause |
| Payments | Razorpay (razorpay.com/pricing) | About 2% standard on domestic cards and UPI | Subscriptions and refunds; KYC needs a business entity and bank account |
| | Cashfree (cashfree.com/pricing) (fallback) | Similar | |
| WhatsApp | Meta WhatsApp Business Cloud API (developers.facebook.com/docs/whatsapp/pricing) | Charged per template message by category and country. Service replies inside a guest-opened chat are free | Check Meta's current India rate card; marketing templates cost far more than utility |
| SMS / OTP | MSG91 (msg91.com/pricing) | Per SMS, with DLT registration | **Quote needed:** DLT template approval takes days |
| Email | Resend (resend.com/pricing) | Free tier, about 3,000 emails a month | Upgrade only past the free tier |
| Domain | Any registrar | about ₹1,000 a year | |

**The face AI cost (₹175 per wedding) has no supplier price.** It is CPU time on our own server plus WhatsApp messages. **Measure it on the first beta wedding** (worker CPU minutes × server cost, plus messages sent × Meta rate), then update `numbers.json` and re-run `/founder-cfo`. No figures were changed here.

## People

There's no hired team, and no wage was stated.

| Role | Who | Hours a week, month 1 (≤10 studios) | Hours a week, 50 studios |
|---|---|---:|---:|
| Product and on-call engineering | Founder | 20 | 15 |
| WhatsApp helpline and support | Founder | 5 | 15 |
| Done-for-you setups (~2 h each) | Founder | 4 | 10 (during the March rush) |
| Marketing (posts, DMs, groups) | Founder | 10 | 8 |
| Bookkeeping and GST | Outside CA | on retainer | on retainer |

- **At 50 studios this is about 48 hours a week for one person**, at peak in December and March.
- **When to hire:** past about 40 studios, hire a part-time support and setup person. That cost isn't in `numbers.json` yet. Flag it to the CFO, along with the founder's own pay (currently ₹0), payroll costs and TDS, which are for the accountant.

## Routines (SOPs)

**1. Morning check (10 minutes)**
1. Open the job dashboard: failed jobs = 0? Retry any that are idempotent.
2. Is any Drive quota pause active? If so, message the affected studio: "Drive's daily limit was reached; uploads resume automatically tomorrow morning."
3. Is disk below 80%? Did last night's backup land in R2?
4. Clear the helpline inbox.

**2. Founding studio setup (target: done within 2 working days)**
1. The payment confirmation arrives, and the "send your package sheet" message has already gone out automatically.
2. Enter their packages, crew list and next 10 bookings.
3. Do a 15-minute video call: send their first real quotation together.
4. Book a check-in for after their first selection closes.

**3. First wedding watch (the guarantee depends on it)**
1. Watch the studio's first upload until the Drive forward finishes.
2. Check the selection link on a low-end Android phone.
3. When the selection closes, confirm the export folder exists in their Drive.
4. If anything fails, it's a priority fix with a 48-hour clock (`offer.md`).

**4. Handling a complaint**
1. Reply within 2 hours, between 9am and 10pm.
2. Say what happened, in plain words.
3. Fix it, or give a date.
4. If the guarantee applies, offer the refund before they ask.
5. Write it in the issue log, then tell them it's fixed.

**5. When a hand-off fails** (board condition)
- **Drive quota or auth error:** originals stay in R2 staging (never deleted before Drive confirms). Tell the studio and resume the next day.
- **WhatsApp template rejected or the account limited:** reminders fall back to email and SMS, and the family gets the link from the studio's own WhatsApp (the share button).
- **Renewal payment failed:** a 14-day grace period with full access, then read-only. Never delete data on a failed payment.
- **Server down:** restore from the latest R2 dump to the fallback host. Practise it once before launch.

**6. Weekly (Monday, 1 hour):** restore-test, Razorpay reconciliation, numbers to the sheet, pick one feature request.

## Tools

| Job | Tool | Price |
|---|---|---|
| Payments | Razorpay Subscriptions | about 2% a transaction |
| Bookkeeping and GST invoices *(of Studio Slate's own sales)* | Studio Slate's own invoices, or Zoho Books Free / Vyapar | Free tier, or see the vendor's page |
| Helpline | WhatsApp Business app (founder's phone) | ₹0 |
| Uptime alert | UptimeRobot free tier | ₹0 |
| Tracking numbers | One Google Sheet | ₹0 |

**Product decision (board condition):** hide **Tasks, Leads and Expenses** in the navigation for founding studios until one of them asks. That keeps the first 15 minutes on booking → quotation → selection → Drive. It's a UI flag, not a deletion, and needs the owner's go-ahead to change the app.

## Licences, registrations and compliance (India)

These are what software businesses usually need. Rules differ by state and change over time, so confirm each with the authority or a professional. Not legal advice.

- [ ] **Business entity:** sole proprietor, LLP or Pvt Ltd (mca.gov.in for LLP or company). The choice affects Razorpay KYC and liability.
- [ ] **GST registration** (gst.gov.in): required above the turnover threshold, and generally needed to charge GST on invoices. A CA confirms the timing.
- [ ] **Udyam (MSME) registration** (udyamregistration.gov.in): free, and needed for the lower trademark fee.
- [ ] **Shops and Establishments registration:** varies by state.
- [ ] **Trademark filing** (ipindia.gov.in): classes 9, 42 and 35 (`brand.md`).
- [ ] **DPDP Act 2023:**
  - a privacy notice;
  - consent before face search (built);
  - deletion on expiry (built);
  - a grievance contact named on the site;
  - a breach-response plan.
  - Check the current DPDP Rules for what a Data Fiduciary must do.
- [ ] **WhatsApp Business verification** (Meta Business Manager) and **SMS DLT** registration (with an operator portal) before any live messages.
- [ ] **Google OAuth app verification** for the `drive.file` scope: brand verification only, with no restricted-scope audit expected.
- [ ] **Terms of service and a refund policy** that match the guarantee wording in `offer.md`.
- [ ] **Insurance:** optional cyber or professional-liability cover. Get a quote.

## Risk register

| # | Risk | How likely | How bad | Plan |
|---:|---|---|---|---|
| 1 | Founder is ill or away in peak season | Medium | High | An auto-reply with an honest status; the routines written here; a trusted backup person with read-only access |
| 2 | Oracle free server lost or capacity reclaimed | Medium | High | Nightly R2 dumps, a practised restore to a fallback host |
| 3 | Drive quota or auth failure on a wedding day | Medium | Medium | Staging stays until Drive confirms; automatic resume; a message to the studio |
| 4 | WhatsApp templates rejected or messaging limited | Medium | Medium | Email/SMS fallback; the studio shares the link itself |
| 5 | Face AI costs more than ₹175 per wedding | Medium | High (margin) | Measure on the first beta; face allowances per plan (`cfo.md`) |
| 6 | Wrong face match shown to a guest | Medium | Medium | Conservative thresholds; search only within one event; a quick "not me" report |
| 7 | Founding guarantee claims above 10% | Low–medium | Medium | First-wedding watch routine; cap of 50 |
| 8 | Camtom or PixaConnect copy quotations and selection | High | Medium | Win on the hero path and care; build switching costs: history, invoice numbering |
| 9 | DPDP complaint or data breach | Low | Very high | Consent first, selfie deleted, opaque errors, audit log, breach plan |
| 10 | Slow month (off-season sign-ups lag) | High | Medium | No paid infra; costs stay at about ₹3,600 a month; push the off-season switch story |

## Second run (29 Nov 2026): new risks found in the code

Add these to the risk register (details in `product-audit.md` and `product-roadmap.md`).

| # | Risk | How likely | How bad | Plan |
|---:|---|---|---|---|
| 11 | Reminders count as sent when WhatsApp is off, so families get none | **Certain until fixed** | High (the guarantee trigger) | Roadmap item 1 |
| 12 | Drive pauses and failures aren't shown to the studio | High | High | Roadmap item 2 |
| 13 | DB row locks held during Drive uploads and face analysis exhaust connections on the single server | Medium | High | Roadmap items 3 and 4 |
| 14 | Originals pile up in R2 staging when a studio never connects Drive | Medium | Medium (cost) | A reminder on day 3 and a cleanup rule |

**The morning check (routine 1) needs the founder ops view** (roadmap item 6). Until it exists, check logs by hand.
