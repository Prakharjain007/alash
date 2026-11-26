# PixaConnect vs Studio Slate: full feature comparison

Written 2026-11-20.
- **PixaConnect** facts come from its whole public site, read on 2026-11-20 (see `pixaconnect-competitor-research.md`).
- **Studio Slate** facts come from `docs/FEATURE_MAP.md` and the code.

**Important difference in status:**
- PixaConnect is live and taking payments.
- Studio Slate V1 is built and tested locally, but **not launched**. Live Razorpay, Drive, R2, WhatsApp and Google sign-in are unverified until real keys are set, and the face engine needs its final model files.
- PixaConnect's claims are taken from its website. Its own pages contradict each other in places, and its product screenshots are placeholders, so some claims may not match the real product.

**Key:**
- ✓ = has it
- ◐ = partial or limited
- ✗ = doesn't have it
- *1.1* / *Later* = on our roadmap, not built
- **Edge** = who is ahead on that row (PC = PixaConnect, SS = Studio Slate, = when tied)

---

## 1. Bookings and calendar

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Booking / order record (package, amount, advance) | ◐ an accepted proposal "becomes the job" | ✓ | SS |
| Multiple named functions per wedding (date, time, venue) | ◐ "events" inside a project (Mehendi, Sangeet…) | ✓ | SS |
| 1–2 points of contact per wedding, shown on every function | ✗ | ✓ | SS |
| Query (tentative) vs Booked stages, Declined | ✗ | ✓ | SS |
| "Date to be decided" and tentative dates | ✗ | ✓ | SS |
| Date clash warning | ✗ | ✓ | SS |
| Crew clash warning | ✗ | ✓ | SS |
| Calendar | ✗ | ✓ | SS |
| Today view | ✗ | ✓ | SS |
| Order PDF | ✗ | ✓ | SS |
| Order expenses | ✗ | ✓ | SS |
| Crew master list (name, role, phone, rate) | ✗ | ✓ | SS |
| WhatsApp share of a function to crew | ✗ | ✓ | SS |

---

## 2. Quotations and proposals

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Reusable packages | ✓ deliverables, team, days, price | ✓ Settings → Packages: price, what's included per function, deliverables, complimentary items, add-ons | = |
| Quotation built in the app | ✓ assembled from packages | ✓ quotation maker in a large window that autosaves, pre-filled from the booking | = |
| Upload your own quotation (PDF/JPG/PNG) | ✗ | ✓ | SS |
| Numbered versions | ◐ only claimed in the blog | ✓ | SS |
| Sent version frozen; warning when the booking changes later | ✗ | ✓ | SS |
| PDF output | ✗ ("a proposal page, not a PDF") | ✓ rendered by the server | SS |
| Payment policy and T&C from the billing profile | ✗ | ✓ | SS |
| Discount in % or ₹, add-ons, notes, couple's names | ◐ add-ons and custom lines | ✓ | SS |
| Branded proposal web page | ✓ microsite with the studio's work | ◐ share link to the latest version | PC |
| Couple clicks **Accept** online | ✓ tracked | ✗ the studio marks it booked | PC |
| Portfolio quote request answered with a proposal | ✓ | ◐ Enquire creates a lead, then a Query booking | PC |

---

## 3. Invoicing, payments and money

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Invoices | ✓ | ✓ | = |
| GST presets (18/12/5%, inclusive/exclusive/none) | ✗ GST never mentioned | ✓ | SS |
| Custom invoice numbering | ✗ | ✓ | SS |
| Invoice versions | ✗ | ✓ | SS |
| Receipts | ✗ | ✓ | SS |
| Payment records / tracking | ✓ | ✓ | = |
| "Earnings" summary | ✓ | ✓ summary in the expenses view | = |
| Account book per client | ✗ | ✓ | SS |
| General expenses and crew/team payment tracking | ✗ (blog claims "team payouts") | ✓ | SS |
| Multiple business profiles / letterheads | ✗ | ✓ | SS |
| Billing passcode (relocks after 15 minutes idle) | ✗ | ✓ | SS |
| Client pays online through the app | ✓ via pay-to-unlock (Razorpay, with a commission) | ✗ *1.1* (UPI QR and payment links) | PC |
| Pay-to-unlock full-resolution downloads | ✓ | ✗ rejected scope | PC (by design) |

---

## 4. Clients, leads and CRM

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Client records | ◐ the client attached to a project | ✓ | SS |
| Tasks with due reminders | ✗ (the blog claims follow-up reminders) | ✓ | SS |
| Enquiry / lead inbox | ✓ portfolio quote form | ✓ leads from gallery, guest page and portfolio | = |
| Turn a lead into a booking | ✓ lead → proposal | ✓ "Turn into booking" creates a Query | = |
| Leads from guests with an upcoming celebration | ✓ asked once after face-scan (Max) | ◐ Enquire card on the guest page | PC |
| Capture every guest's phone/name before the gallery opens | ✓ Grow Audience (WhatsApp OTP or Instagram follow) | ◐ guests sign in with WhatsApp/Google for selfie search | PC |
| Excel export (clients, selections, views) | ◐ CSV of gallery guests | ✓ | SS |

---

## 5. Team and crew

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Staff logins | ✓ invited by email | ✓ | = |
| Roles | ◐ edit or view-only per gallery | ✓ owner, manager, photographer, editor, checked by capabilities | SS |
| Assign to an event or function | ✓ project- or event-level | ✓ assigned to functions | = |
| Team uploads land in one gallery | ✓ | ✓ | = |
| Uploads lock once delivered | ✓ | ✗ | PC |
| Crew without logins (freelancers) | ✗ | ✓ crew master list | SS |
| One person in several studios | ✗ | ✓ studio switcher | SS |
| Audit log of studio actions | ✗ | ✓ | SS |

---

## 6. Upload and storage

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Browser upload, resumable | ✓ | ✓ | = |
| Originals stored in the studio's Google Drive | ✓ Drive plans | ✓ `drive.file` scope only, with quota pause and resume | = |
| Originals hosted by the platform | ✓ cloud plans, 200 GB–1 TB | ✗ *1.1 add-on* | PC |
| Import from Google Drive | ✓ (couples' Select tool reads a Drive link) | ✓ Picker | = |
| Live camera Wi-Fi/FTP relay | ✓ | ✗ *1.1* | PC |
| Mobile upload app | ✓ (not public yet) | ✗ *Later* | PC |
| Laptop folder sync | ✓ | ✗ *Later* (Windows app) | PC |
| Folders mapped to functions | ✓ events in a project | ✓ | = |
| Web copies (thumbnail + display) | ✓ | ✓ 400 px + 2048 px WebP | = |
| Face AI reads the full original | ? not stated | ✓ catches small back-row faces | SS |
| Delete copies of rejected photos after selection | ✗ | ✓ | SS |
| Video delivery | ✓ | ✗ *Later* | PC |

---

## 7. Branded client gallery

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Studio logo and colours | ✓ (Studio plan and up) | ✓ | = |
| Themes | ✓ curated (editorial, minimal, cinematic) + accent; edits saved per studio | ✓ themes picked per event | PC |
| Custom fonts, loading screen, favicon, tab title | ✓ | ◐ | PC |
| No "Powered by" on the gallery | ✓ (Studio and up) | ✓ | = |
| Own gallery address / custom domain | ✓ studio subdomain; custom domain "ask us" | ✗ *1.1* | PC |
| Access: PIN | ✓ | ✓ | = |
| Access: album ID + shoot date | ✗ | ✓ | SS |
| Access: phone OTP or Google/Apple | ✓ | ✓ WhatsApp OTP / Google | = |
| Private vs face-only visibility | ◐ guests only ever see their own photos | ✓ | = |
| Watermark applied on the fly | ✓ (Studio and up) | ✓ | = |
| Highlights strip, curated-first ordering | ✓ | ✗ *1.1* | PC |
| Ordering by quality | ✓ | ✗ | PC |
| Signed, short-lived image URLs | ✓ | ✓ | = |
| Built for low-end Android on 4G | ✓ claimed | ✓ design rule, phone-size full view | = |

---

## 8. Client selection

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Shortlist / pick in the gallery | ✓ | ✓ | = |
| Mark types | ◐ separate album / editing / print picks | ✓ Selected / Important / Remove | = (different models) |
| Pick limit | ✓ per category and per event, live counters | ✓ per package | PC (finer-grained) |
| Comments / requests on a photo | ✓ | ✓ | = |
| Several selectors with a merge view | ✗ | ✓ | SS |
| Seeing other selectors' marks | ✗ | ✓ | SS |
| Deadline timer | ✗ | ✓ | SS |
| WhatsApp reminders (at most 5, tapering) | ✗ (only a "stalled selection" nudge to the studio) | ✓ | SS |
| Submit once, reopen | ✓ submit | ✓ submit and reopen | SS |
| Selection report + Excel | ✓ exportable list | ✓ report + Excel | = |
| Export picked **originals** into Drive (Selected / Important / With comments / function, plus Comments.txt; re-export follows changes) | ✗ | ✓ | SS |
| Swipe, double-tap and full-screen picking | ? | ✓ | SS |
| 1-year validity | ? | ✓ | — |
| Free selection tool for couples given a bare Drive folder | ✓ "PixaConnect Select" | ✗ | PC |

---

## 9. Face AI and guest delivery

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Selfie finds a guest's photos | ✓ one selfie | ✓ two selfies (front + slight turn) | = |
| Liveness check (blink/turn) | ✗ | ✓ | SS |
| Matching against whole-person clusters | ✓ | ◐ "This is me" adds confirmed faces to the search | PC |
| "Your photos" / "Maybe you" result tiers | ✗ | ✓ | SS |
| No sign-in needed to search | ✓ (PIN/phone gate optional) | ✗ WhatsApp/Google sign-in first | PC (less friction) |
| Explicit consent screen | ✗ (consent implied by uploading) | ✓ DPDP | SS |
| Selfie deleted right after matching | ✗ image "may be stored… for re-matching" | ✓ | SS |
| Faceprints auto-deleted when the event expires | ✓ deleted with the project | ✓ and on expiry, plus "Forget me" | SS |
| Search limited to one event | ✓ | ✓ | = |
| QR poster / standee | ✓ (up to poster size) | ✓ printable poster + six-digit code | = |
| One universal QR for the whole studio | ✓ (Studio and up) | ✗ | PC |
| WhatsApp delivery of the guest's photos | ✓ (pre-registration) | ✓ guest-first, so replies are free | = |
| Selfie by Instagram DM | ✓ | ✗ | PC |
| Live, during the event | ✓ via FTP relay | ◐ as fast as browser uploads arrive | PC |
| Named face groups, VIP flag | ✓ | ◐ people view, no VIP | PC |
| Pre-registration (selfie before the event, WhatsApp after) | ✓ (Starter and up) | ✗ *1.1* | PC |
| Per-person share pages | ✓ People (Max) | ✗ *1.1* (personalised guest links) | PC |
| Download all (zipped on the phone) | ? | ✓ | SS |
| Commercially licensed face model | ✗ InsightFace/ArcFace | ✓ AuraFace path, model behind an interface | SS |

---

## 10. Downloads

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Single download | ✓ | ✓ | = |
| ZIP per folder / download all | ? | ✓ | SS |
| Choice of download quality | ✓ social / medium / high / original | ◐ 2048 px for guests, full size for the couple | PC |
| Guest downloads on/off | ✓ | ✓ | = |
| Paid downloads | ✓ pay-to-unlock | ✗ *1.1* (paid downloads + wallet) | PC |
| Print / album ordering with labs | ✗ "coming soon" | ✗ *Later* | = |

---

## 11. AI production tools

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| AI culling (blur, noise, duplicate bursts, EXIF) | ✓ Culling Studio (Max or separate) | ✗ *Later* | PC |
| AI editing / colour grading | ✗ now ("we don't edit"); claimed in old blog posts | ✗ | = |
| AI photo tagging | ✓ (Max, not described anywhere) | ✗ | PC |
| Teaser reels | ✓ 1–250 a year | ✗ *Later* | PC |
| Album designer (spreads, text, lay-flat/booklet) | ✓ (Studio and up) | ✗ | PC |
| Album proofing link with approval | ✓ | ✗ (e-album flipbook *1.1*) | PC |
| PDF / layered PSD export for the lab | ✓ | ✗ | PC |
| Offline album designer | ✓ | ✗ | PC |

---

## 12. Growth and marketing

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Google review prompt / required review before download | ✓ | ✗ rejected scope | PC |
| Instagram follow prompt | ✓ closing page | ✓ "Follow on Instagram" prompt | = |
| Instagram follow gate | ✓ | ✗ | PC |
| Portfolio site | ✓ 9 looks, collections from galleries | ✓ portfolio page `/p/[slug]` + QR | PC |
| Enquiry form on the portfolio | ✓ | ✓ Enquire | = |
| Custom domain for the portfolio | ◐ rolling out | ✗ *1.1* | PC |
| Referral programme | ✗ | ✓ | SS |
| Enquiry card on the guest page | ◐ celebration-leads question | ✓ | = |
| Marketing website + SEO content | ✓ 26 blog posts, 10 city pages | ✓ marketing site (features, pricing, FAQ, why) | PC |

---

## 13. Insights and analytics

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Views, downloads per gallery | ✓ | ✓ | = |
| Who viewed each gallery | ✓ (Max) | ✓ | SS (no top plan needed) |
| "Love score" ranking of photos | ✓ | ✗ | PC |
| Love score feeds album / reel / portfolio | ✓ | ✗ | PC |
| Nudge when a selection has stalled | ✓ | ✓ selector reminders + live progress | = |
| Guest opt-out notice for tracking | ✓ | ◐ consent screen covers guests | = |
| Studio dashboard (bookings, money, trends) | ✗ | ✓ | SS |

---

## 14. Notifications

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| WhatsApp messages | ✓ OTP + pre-registration | ✓ OTP, reminders, delivery; switch-offs to save fees | SS |
| Email | ◐ account mail | ✓ | SS |
| SMS | ✓ OTP | ✓ | = |
| In-app notification centre | ✗ | ✓ | SS |

---

## 15. Privacy, security and compliance

| Feature | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Consent before any face processing | ✗ implied by the upload | ✓ consent screen first | SS |
| Selfie kept | ◐ "may be stored" | ✗ deleted after matching | SS |
| Guest data auto-deleted | ◐ with the project | ✓ on expiry, plus "Forget me" | SS |
| Children's face data | made automatically; parents must ask for deletion | made automatically, deleted on event expiry | SS |
| Studio data export / account deletion | ◐ 90-day export window | ✓ self-serve | SS |
| Audit log | ✗ | ✓ | SS |
| Rate limits, CSRF, signed URLs | ◐ signed URLs, WAF | ✓ | = |
| Admin MFA | ? | ✓ | SS |
| Face model safe for commercial use | ✗ InsightFace weights | ✓ planned clean model | SS |

---

## 16. Platform, pricing and maturity

| Item | PixaConnect | Studio Slate | Edge |
|---|---|---|---|
| Free plan | ✓ 1,000 photos | ◐ Free tier in the plan model; prices undecided | PC |
| Paid price | ₹499 / ₹2,499 / ₹4,499 a year (Drive); ₹4,999–14,999 (cloud) | ₹10k a year planned | PC |
| Charges taken from studios' clients | ✓ pay-to-unlock commission | ✗ | — |
| Auto-renewal, UPI AutoPay, GST invoice per renewal | ◐ auto-renew; prices + GST | ✓ prorated upgrades, failed-payment grace | SS |
| Super-admin console | ? | ✓ | — |
| Live with customers | ✓ | ✗ beta planned | PC |
| Mobile app | ◐ announced, not public | ✗ *Later* | PC |
| Windows desktop app | ✗ (old posts claim one) | ✗ *Later* | = |
| Hosting | Azure AKS (India), Cloudflare, R2 | Oracle free tier for beta → AWS Mumbai, Cloudflare, R2 | = |

---

## Pros and cons

### PixaConnect

**Pros**
- Very cheap: ₹499 a year gets a Drive-backed plan, and the free plan includes face search.
- Strong **delivery and growth loop**:
  - selfie search with no sign-in
  - required Google review before download
  - Instagram follow nudge and follow gate
  - Grow Audience captures guest contacts
  - celebration leads
  - universal QR
- **Live delivery at the venue** via camera FTP relay.
- **Production tools** we don't have: Culling Studio, album designer with PSD export and an offline mode, teaser reels.
- Pre-registration with a WhatsApp push, and per-person share pages.
- Love-score insights that feed albums, reels and the portfolio.
- Pay-to-unlock gets the studio's balance paid and earns PixaConnect a commission.
- Heavy SEO: 26 posts and 10 city pages.

**Cons**
- **No studio business layer:** no bookings, functions, POCs, calendar, clash checks or crew list.
- **Billing is thin:** no GST, numbering, receipts, account book, versions or PDF.
- **Selection is basic:** no multiple selectors, merge view, timer, reminders or export of originals into Drive.
- **Privacy and legal risk:**
  - consent is implied by uploading a selfie
  - selfie images may be stored
  - face data is made for children
  - the InsightFace model isn't licensed for commercial use
- **Trust gaps:**
  - placeholder screenshots on every feature page
  - 404 images on four pages
  - contradictory plan claims
  - old blog posts promise AI editing, 3D albums and a desktop app that the site now denies
  - a placeholder registered office address in its terms
- Most of the good features sit in the ₹2,499 or ₹4,499 plans, so the ₹499 headline is mostly bait.

### Studio Slate

**Pros**
- **Runs the whole studio:**
  - bookings with functions, POCs, Query/Booked stages
  - date and crew clash checks, calendar, Today view
  - crew master list
- **Deep India-ready billing:**
  - quotation maker with versions, PDF and a frozen sent version
  - packages
  - GST invoices with numbering and receipts
  - account book, expenses, billing passcode
- **Best-in-class selection:**
  - three marks, multiple selectors with merge
  - timer and tapering reminders
  - report and Excel
  - one-click export of picked originals into Drive by function
- **Privacy as a selling point:**
  - consent screen and liveness check
  - selfie deleted after matching, auto-delete, "Forget me"
  - audit log and a commercially clean model path
- Face AI reads originals (catches small faces), with "Maybe you" tiers and "This is me".
- One place for the team: roles, function assignment, notifications centre, studio dashboard.

**Cons**
- **Not launched.** Live payments, Drive, WhatsApp and the face engine are unproven.
- **More friction for guests:** sign-in before selfie search.
- **No live venue delivery yet:** FTP relay and pre-registration are 1.1.
- **No production tools:** culling, album designer and reels are all Later or not planned.
- **Weaker growth loop:**
  - no review prompt (rejected scope)
  - no follow gate, no Grow Audience, no love score
  - portfolio is simpler
- **No online client payments yet** (1.1). Pay-to-unlock was rejected.
- **Price:** ₹10k a year is 2–20× PixaConnect's Drive plans. The extra business features must justify it.

---

## Ratings (out of 10)

| Area | PixaConnect | Studio Slate |
|---|---|---|
| Bookings and calendar | 2 | 9 |
| Quotations and proposals | 6 | 8 |
| Invoicing and money | 5 | 8 |
| Clients and CRM | 6 | 7 |
| Team and crew | 7 | 8 |
| Upload and storage | 8 | 6 |
| Branded gallery | 8 | 7 |
| Client selection | 6 | 9 |
| Face AI and guest delivery | 8 | 8 |
| Pre-registration | 7 | 0 (1.1) |
| People pages | 7 | 6 |
| Downloads | 7 | 8 |
| AI culling | 6 | 0 (Later) |
| Album design | 8 | 0 |
| Reviews and social growth | 9 | 5 |
| Portfolio | 7 | 5 |
| Insights | 8 | 6 |
| Notifications | 5 | 8 |
| Privacy and compliance | 5 | 9 |
| Price / value | 9 | 5 |
| Maturity (live, proven) | 7 | 4 |
| **Average of all 21 areas** | **6.7** | **6.0** |

**Averages by group:**

| Group | PixaConnect | Studio Slate |
|---|---|---|
| Running the studio (bookings, quotes, billing, CRM, team) | 5.2 | **8.0** |
| Delivering photos (upload, gallery, selection, face AI, pre-reg, people, downloads) | **7.3** | 6.3 |
| Production (culling, albums) | **7.0** | 0 |
| Growth (reviews, portfolio, insights, notifications) | **7.3** | 6.0 |
| Trust and commercial (privacy, price, maturity) | **7.0** | 6.0 |

**Verdict:**
- **PixaConnect** is the better *gallery and growth tool*, and very cheap.
- **Studio Slate** is the better *studio operating system*: bookings, money and selection, with much safer handling of face data.
- On the overall average, PixaConnect leads (6.7 vs 6.0), mainly because it is live and has production tools we don't plan for V1.
- For a studio owner who runs 30+ weddings a year with crew and GST invoices, Studio Slate does the daily work PixaConnect can't.

## What would close the gap fastest

These are in order of impact for effort, and all are already on our 1.1 list except where noted.

1. **Guest search without sign-in, or a lighter gate.** Their biggest delivery advantage over us. A product decision weighed against the DPDP consent we show today.
2. **Pre-registration with a WhatsApp push** (1.1). Needs a template message and selfie handling that matches at registration, so the selfie can still be deleted.
3. **Camera FTP relay** (1.1) for live delivery at the venue.
4. **Online payment links / UPI QR on invoices** (1.1).
5. **Highlights, quality ordering and a love score** in the gallery. Cheap to build: technical sharpness scores and view counts.
6. **A custom gallery domain and a richer portfolio** (1.1).
7. **Decide on review prompts.** They are rejected scope today. PixaConnect makes reviews a headline feature, so it's worth asking the owner again.
8. **Lead with what they can't match:** GST billing, bookings and clash checks, multi-selector selection with Drive export, and privacy (selfie deleted, consent, licensed model).
