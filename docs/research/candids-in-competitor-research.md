# Competitor research: Candids (candids.in)

Researched 2026-11-12 in the built-in browser. Every URL in the sitemap was read (59 URLs: 24 product/legal pages, 20 blog posts, 15 city pages), plus `llms.txt`, `robots.txt`, `manifest.json`, response headers/CSP, the `faces.candids.in` sub-product, the public demo event, the domain record (RDAP) and their social profiles. No account was created and no forms were submitted, so the signed-in dashboard was not seen.

Their `robots.txt` sets `ai-train=no, use=reference`. This document is reference research only. Per CLAUDE.md, do not copy their name, copy or visual design.

---

## 1. One-line summary

Candids is a **guest-participation** wedding photo app for India. Guests scan a QR code and shoot through a "disposable camera" web app (PWA, no install). Photos are sorted by ceremony (Mehendi/Haldi/Sangeet/Phera/Reception), with a live slideshow, "BeReal" sync moments and AI face search. It sells per event to couples and by subscription to studios, planners and venues. It also has two side products: **Candids Faces** (photographer AI sorting, waitlist only) and a **Studio CRM** (early access, white-labelled Krayin).

Its core is **guest-shot photos**. Ours (Studio Slate) is **studio operations plus pro-photo delivery and selection**. The overlap is face search and gallery delivery; see section 10.

---

## 2. Site map (what exists)

| Area | URLs |
|---|---|
| Product | `/`, `/features`, `/how-it-works`, `/ai`, `/pricing`, `/invitation` (+4 template previews), `/e/demo`, `/instant`, `/create` |
| Segments | `/for-business`, `/photographers`, `/for-planners`, `/for-venues`, `/crm` |
| Company | `/about`, `/faq`, `/blog` (20 posts, 3 pages), `/feed.xml`, `/llms.txt` |
| SEO | `/wedding-photo-sharing` + 15 city pages (Mumbai, Delhi, Bangalore, Hyderabad, Chennai, Kolkata, Jaipur, Udaipur, Goa, Pune, Ahmedabad, Lucknow, Chandigarh, Kochi, Jodhpur) |
| Legal | `/privacy`, `/terms` (both "last updated 18 Aug 2026") |
| App (blocked in robots) | `/admin/*`, `/auth/*`, `/api/*`, `/g/*`, `/e/*/camera`, `/e/*/my-photos`, `/e/*/slideshow`, `/faces/app/*`, `/faces/login` |
| Sub-domain | `faces.candids.in` (Candids Faces landing + `/login`) |
| Nav | Features · Pricing · For Business · Blog · "Create your account"; floating "Questions? Message us on WhatsApp" |

---

## 3. Features (as claimed)

### Guest capture
- **QR → browser camera (PWA)**, no app or account. Guest enters a name (and an email on the demo) and taps "Join Camera".
- **Disposable-camera UI**: shutter sound, front/back camera, flash, film-roll counter.
- **Film modes and overlays**: 8 looks (Portra, Disposable, Polaroid, Classic B&W…) plus branded overlays.
- **Ceremony-aware uploads**: one QR for the whole wedding. Uploads go to whichever ceremony's time window is active.
- **BeReal Moments**: scheduled capture windows that prompt every guest at once. AI pushes "moments" to the top when many guests shoot within 60 s.
- **Offline-first**: uploads queue and resume on bad venue Wi-Fi.
- **Low-light boost**: tone lift on the device.
- **Per-guest cap**: 25 photos per guest by default (paid add-on raises it to 50). The `/instant` mode allows 10 friends × 5 photos for 2/6/12 hours.
- **Guest messages**: a note attached to a photo.
- **Three ways to share**: QR code, link, printable table card. Custom slug `candids.in/e/<slug>`.

### Gallery and output
- Swipe lightbox, **live slideshow** ("<1 s shutter-to-screen", AI "narrative" sequencing in 5-minute loops).
- **Polaroid card**, **4-up photo strip**, **full original download** / bulk ZIP, no watermark on delivery.
- **Reveal control**: show live, after the event, or on a chosen date.
- **Photobook**: templated, print-on-demand, "48-hour delivery" (claimed; no visible ordering flow).
- **Same-day AI highlight reel** (top 30 frames per ceremony).
- **Wedding invitation website** (free with any paid event, "worth ₹999"): 4 templates (Traditional/Kalyana Mandapam, Classic Romance, Royal, South Indian), RSVP with party size and diet, countdown, venue map, music, ceremony schedule with dress codes, deity invocation (Ganesha/Venkateswara/Radha-Krishna), add-to-calendar. No custom domain yet.

### AI (claimed)
- "Seven small vision models": face detection, embedding, **HDBSCAN clustering over 512-d embeddings**, aesthetic scoring (top 5% per person), slideshow sequencing, BeReal moment detection.
- "**InsightFace embeddings fine-tuned on 50k+ Indian wedding frames**", "94–97% precision on a 500-guest event", "<4 s per photo".
- Face search: selfie → own photos. Event-scoped, consent screen, **embeddings purged 30 days after the event**, revocable from the gallery.
- Embeddings stored in **pgvector in Supabase**, namespaced by event ID.
- Hosts can disable selfie matching for children's clusters.

### Operations / admin
- Moderation (auto-approve or moderate first; bulk approve/hide/delete).
- Multi-host admin: co-hosts, planners, photographers with roles (moderator, photographer, guest admin).
- Branding: logo, colours, cover; white-label and CNAME on higher plans.
- Usage/engagement reporting: uploads, downloads, participation, top moments.
- Venue extras: venue-tagged metadata, auto "marketing pack" (top 50 shots) every Monday, Meta Business Suite export, couple opt-in toggle for venue UGC, quarterly ROI report.

### Studio CRM (early access, "co-built with studios")
- Pipeline: Inquiry → Quote → Booked → Shot → Edited → Delivered → Reviewed.
- WhatsApp replies via **personal-WhatsApp deep links** with prefilled templates (Cloud API "on roadmap").
- Planner/vendor/venue rolodex with rates, ratings and commission roll-up.
- INR + GST quotes and invoices (HSN codes, Razorpay payment links), booking calendar linked to events.
- Gallery → lead funnel: a guest who unlocks photos with a selfie becomes a lead. Email forwarding to auto-match threads.
- **Built on Krayin** (open-source Laravel CRM): a separate Krayin database per studio, SSO-embedded at `faces.candids.in/app/crm`. HubSpot/Notion via CSV only.

### Candids Faces (`faces.candids.in`, "Coming soon", waitlist)
- Upload a photographer's gallery (Google Drive / Dropbox / R2 link) → per-person stacks → selfie-unlock link per guest.
- Claims "face vectors stay inside Indian **AWS** infra" and a "dedicated **Step Function** queue". This contradicts the main site's Supabase claim.
- Sign-in: Google or magic link.

---

## 4. Pricing (all INR; captured from the live calculators)

### Couples / hosts: pay per event (`/pricing` calculator)

| Guests | Personal | Business |
|---|---|---|
| 10 | Free | Free |
| 25 | ₹499 | n/a |
| 50 | ₹999 | ₹1,499 |
| 100 | ₹1,499 | ₹2,499 |
| 175 | ₹1,999 | n/a |
| 250 | ₹2,999 | ₹4,999 |
| 500 | n/a | ₹7,999 |
| 750 | n/a | ₹10,999 |
| 300+ / 751+ | Custom (email) | Custom |

- Add-on **+25 photos per guest** (25 → 50) costs half the base price.
- Add-on **AI Photo Gallery (face search) +₹500/event: "Coming soon."** So on the live calculator, face search is **not sold yet**, even though the AI page and blog say it is "live on Grand + Royal".
- Invitation website free with any paid event.
- Retention: paid tiers 6 months (1 year on large tiers), then 1-day archive, then deletion (`/photographers` FAQ says a 30-day archive instead).
- Refunds "contact support"; mid-event upgrades handled by support "during early access".

**Older tier set still in `llms.txt`:** Free (25 guests, 30 days) · Starter ₹1,999 (100) · Classic ₹4,999 (300) · Grand ₹7,999 (500) · Royal ₹12,999 (1,000). Blog posts still refer to Grand/Royal, so pricing has been reworked at least once.

### Photographers / studios (`/photographers`)

| Plan | Monthly | Annual (save 17%) | Events | Guests/event | Key extras |
|---|---|---|---|---|---|
| Solo | ₹4,999 | ₹49,990/yr (₹4,166/mo) | 3/mo | 300 | basic analytics, email support |
| **Studio** (recommended) | ₹12,999 | ₹1,29,990/yr (₹10,833/mo) | 10/mo | 500 | CRM (500 contacts), white-label, 3 seats, video onboarding |
| Agency | ₹29,999 | ₹2,99,990/yr (₹24,999/mo) | 30/mo | 1,000 | CRM + invoicing (5k contacts), custom domain, API 10k req/day, 10 seats |
| Enterprise | Custom | – | unlimited | 9,999 | unlimited, API "1000K req/day", phone support |

All plans include 25 photos per guest. The "One-time pack" toggle shows the same numbers with "credits never expire". USD toggle: Solo $18 / Studio $47 / Agency $108 a month. That is roughly 3× cheaper than INR at market rates, and the USD one-time pack shows "$4999" (an unconverted INR figure). These are bugs or placeholders.

### Planners (`/for-planners`): event credits

| Plan | Monthly | Annual | Credits |
|---|---|---|---|
| Team | ₹13,999 | ₹1,39,990/yr | 5 events |
| Operations | ₹34,999 | ₹3,49,990/yr | 15 |
| Agency | ₹52,499 | ₹5,24,990/yr | 30 |

Credits roll over while subscribed. Effective price is ₹1,750–2,800 per event.

### Venues
Free. Venues act as referral partners; the couple, planner or photographer pays.

### Candids Faces (preview, "final plans locked at launch", waitlist 50% off for 3 months)
- Add-on to a Candids event: **₹1,499**, up to 2,500 photos, 24-hour turnaround.
- Standalone photographer: **₹4,999/mo**, 10 events × 5,000 photos, white-label subdomain, API + webhook.
- Studio & destination: **₹14,999/mo**, unlimited events × 20,000 photos, priority queue, "DPA + signed BAA".

---

## 5. Integrations and implementation (observed)

From response headers, CSP, network calls and page metadata:

| Layer | Evidence |
|---|---|
| Web app | **Next.js** App Router with **Turbopack** build (`_next/static/immutable`, RSC `vary` headers). The marketing site, guest app, admin and `faces` all run from **one Next app** (`x-matched-path: /faces`). |
| Hosting | **Vercel** (`x-vercel-id: sin1`/`bom1`), Vercel Analytics + Speed Insights |
| Edge | **Cloudflare** in front of candids.in (proxy, NEL, Insights, managed robots/AI-bot blocking); DNS on Cloudflare; `faces.` served straight from Vercel |
| DB / auth / realtime | **Supabase** (`*.supabase.co` + `wss://`): Postgres + pgvector, Supabase Auth (Google + email/password; magic link on Faces), Realtime for the live slideshow |
| Media | **Cloudflare R2** (`*.r2.dev`, `r2.cloudflarestorage.com`), **Workers** (`*.workers.dev`, `wss://img.candids.in`, probably image transforms and a socket for the live wall), `photos.candids.in`, `img.candids.in` |
| Payments | **Razorpay Checkout** (scripts + lumberjack; Razorpay device IDs set even on public pages) |
| Email | **Resend** (from the privacy sub-processor list) |
| Errors | **Sentry** (`sentry-trace` meta, production env) |
| Embeds | YouTube, Vimeo, Google Drive frames and images (Drive is probably for importing pro photos) |
| PWA | `manifest.json` (standalone, portrait), `add-to-homescreen` library, service worker (`worker-src blob:`) |
| Face AI | Claimed InsightFace fine-tune + HDBSCAN. Faces page mentions AWS Step Functions. The blog says lower tiers skip face search because "GPU + biometric cost doesn't pencil". |
| CRM | Krayin (Laravel, open source), per-studio DB, SSO embed |
| Messaging | WhatsApp support line (wa.me); CRM uses wa.me deep links, not the Cloud API |
| Guest session API | `GET /api/e/{slug}/session` → `{eventId (UUID), participantCount, eventFull, stale, handoff, guest}`. Demo event has 93 participants. |
| Security headers | Strict CSP with nonces and `strict-dynamic`, HSTS, `frame-ancestors 'none'`, `camera=(self)` |
| Sign-up | `/admin/login?mode=signup`: Google, or email + WhatsApp number + password |
| SEO | `llms.txt`, per-page OG/Twitter cards, `geo.region=IN`, 15 city landing pages, 12 "vs/alternative" pages, RSS |

**Licence red flag.** They say they use **InsightFace** embeddings. InsightFace's pretrained weights are non-commercial unless licensed. This is the same issue CLAUDE.md flags for us. A fine-tune doesn't clear it unless they bought a licence.

---

## 6. Business model

- **Customer types:** (1) couples/hosts, one-off per event; (2) studios, subscription, white-label resale ("we offer it as a premium add-on and it sells itself"); (3) planners, subscription credits, pitched as "₹5,000–25,000 of photo-share value per wedding" to put in proposals; (4) venues, free, as a referral and distribution channel in exchange for UGC; (5) corporate/social events via the Business calculator.
- **Upsells:** more photos per guest (+50%), AI face search (+₹500, not live), photobook print-on-demand, Faces add-on (₹1,499), invitation site (bundled as perceived value).
- **Cost levers:** 25-photo-per-guest cap and guest-count tiers bound storage. Retention windows (6–12 months, then delete). 30-day embedding purge. R2 has no egress fees. Face AI is withheld from cheap tiers.
- **Go-to-market:** heavy SEO (city pages, comparison pages naming Kwikpic, Kamero, Samaro, Pixaconnect, Memzo, POV.camera, Kululu), `llms.txt` for AI search, WhatsApp-first support, demo/"try instants" funnel, venue referral links.

## 7. Revenue and traction: what can and can't be said

No public revenue, funding, founder or company-registration data was found (searches across the web, LinkedIn and Instagram). The signals point to a **very early-stage, probably solo or small-team project**:

| Signal | Value |
|---|---|
| Domain registered | **5 Mar 2026** (GoDaddy, registrant state **Telangana**); terms set Bengaluru courts |
| Blog dates | Earliest posts dated **Feb 2026**, before the domain existed (backdated) |
| Instagram @candids.in | **1 follower, 6 posts** |
| LinkedIn `/company/candids-in` (linked in footer) | **404** |
| Demo event | 93 participants |
| Claims on site | "4.8 on Google", "500+ weddings" (per search snippet), 14 named couple testimonials. None can be verified, and the testimonial set looks templated. |
| Product state | Face search "coming soon" on the calculator; CRM "early access"; Faces "waitlist"; mid-event upgrades "manual during early access"; USD pricing bugs |

**Rough unit view, for sizing only (not their numbers):** a typical paid couple event is ₹1,500–3,000. Studio plans are ₹50k–3 lakh a year. Reaching ₹1 crore ARR would take, for example, ~60 Studio annual plans plus ~1,500 couple events a year. Given the signals above, current revenue is most likely small (pre-revenue to low lakhs).

## 8. Inconsistencies spotted (useful for positioning)

1. Face search is "live on Grand + Royal" in the blog, "ships with every business plan" on `/for-business`, and "coming soon, +₹500" in the pricing calculator.
2. Two pricing tables coexist: Starter/Classic/Grand/Royal (`llms.txt`, blog) and the guest-count calculator.
3. Free tier is 10 guests (calculator, `/photographers`) vs 25 guests (`llms.txt`, blog).
4. Retention after expiry is "1 day" (pricing FAQ) vs "30-day archive" (photographers FAQ).
5. USD prices about 3× cheaper than INR; "$4999 /mo" one-time pack; planner "one-time pack" labelled "/mo".
6. Infra claim is Supabase (main site) vs "Indian AWS infra, Step Functions" (Faces).
7. Planner FAQ promises "unlimited guests" while plans cap at 25 photos per guest.
8. Blog says "no nostalgic film filter yet" while features list 8 film modes.

## 9. Their competitive set (from their own comparison pages)

Kwikpic (pro delivery + face match, INR), Kamero (photographer-first, 50k+ events), Samaro (face match across weddings, marathons and corporate), Pixaconnect (photographer client galleries, AI culling, pay-to-unlock), Memzo (per-photo ~$0.03, USD), POV.camera (iOS App Clip disposable cam), Kululu (US guest uploads), and WhatsApp groups. Their stated rule of thumb: "most large Indian weddings use both" a pro-delivery tool and Candids.

## 10. Implications for Studio Slate

- **Different core job.** Candids is about guests shooting. Studio Slate is studio booking, billing, pro-photo upload, client selection and face-matched delivery. Few features compete head-on, apart from face search and white-label galleries.
- **Their CRM is the overlap to watch.** Its pipeline, GST quotes and invoices, vendor rolodex and booking calendar target the same studio buyer. Ours is native (quotation maker, versions, packages, crew clash checks, billing passcode). Theirs is a bolted-on Krayin embed in early access that uses wa.me links.
- **Ideas that fit our scope without copying:**
  - The **guest → studio lead** loop: a guest who finds their photos becomes a lead for the studio.
  - **Venue referral** as a free distribution channel.
  - Planner **event-credit packs** that roll over.
  - **Same-night highlights** as a selling point.
  - Guest-upload or live slideshow features would be scope additions; they are not in our V1 PRD, so ask first.
- **Pricing benchmarks for our open pricing decision:** a studio tier at ~₹5k / ₹13k / ₹30k a month (10–30 events), face search as a ~₹500–1,500 per-event add-on, and 17% annual discount. Their AI cost note ("doesn't pencil at low tiers") supports our CPU-first plan.
- **Trust and positioning:** their public inconsistencies and unverifiable claims leave room for an accurate, studio-grade product with clear, consistent pricing and DPDP handling (selfie deleted right after matching beats their 30-day embedding retention for selfies).
- **Licence:** if they use InsightFace commercially without a licence, that is their risk. Our AuraFace/YuNet path avoids it.

## Sources
- candids.in pages listed in section 2 (read 2026-11-12), `https://candids.in/llms.txt`, `https://candids.in/sitemap.xml`, `https://faces.candids.in/`
- Domain RDAP: https://rdap.nixiregistry.in/rdap/domain/candids.in
- Social: https://www.instagram.com/candids.in/ , https://www.linkedin.com/company/candids-in (404)
- Web searches (no third-party coverage of Candids found); unrelated QR-photo apps that came up: [KnotPix (The Wire)](https://m.thewire.in/article/ptiprnews/indias-weddings-go-digital-how-knotpix-is-helping-couples-collect-every-memory), [Photomall](https://photomall.in/en/wedding-events-ai-powered-photo-sharing-with-qr-code), [Kamero blog](https://kamero.ai/post/wedding-guest-photo-sharing-using-qr-codes-and-face-recognition-for-instant-event-galleries), [Guestlense (Product Hunt)](https://www.producthunt.com/products/guestlense/makers)

---

## 11. Detailed comparison: Candids vs Studio Slate (2026-11-12)

Studio Slate status comes from `docs/FEATURE_MAP.md`: S1–S6 are built and tested locally, but several integrations need live credentials and the app is **not launched**. Candids status is what its public site shows; its dashboard was not seen.

Legend: ✅ has it · 🟡 partial / early / needs credentials · ❌ doesn't have it

### 11.1 Positioning

| | Candids | Studio Slate |
|---|---|---|
| Core job | Guests shoot photos at the event (UGC) | Studio runs the business and delivers **pro** photos |
| Primary buyer | Couple (per event); studios, planners, venues second | Studio owner (subscription) |
| Daily users | Host or couple, guests | Studio team (owner, manager, photographer, editor), client selectors, guests |
| Photo source | Guest phones (25 per guest) | Studio cameras: originals and RAW, thousands per wedding |
| Where originals live | Candids' R2 storage, deleted after the retention window | **Studio's own Google Drive**, permanent; R2 holds web copies only |
| Stage | Live, early; key features "coming soon" | Built locally, pre-launch; live provider paths unverified |

### 11.2 Feature by feature

| Area | Feature | Candids | Studio Slate |
|---|---|---|---|
| Studio ops | Bookings with custom functions, POCs | ❌ (event with ceremonies only) | ✅ |
| | Query → Booked stages, tentative/TBD dates | ❌ | ✅ |
| | Date + crew clash warnings | ❌ | ✅ |
| | Crew master list, assign to functions | ❌ | ✅ |
| | Calendar | 🟡 CRM (early access) | ✅ |
| | Team logins with roles | ✅ co-host roles; 3–10 seats by plan | ✅ owner/manager/photographer/editor |
| | Tasks, reminders | 🟡 CRM (early access) | ✅ |
| | Leads → booking | 🟡 Krayin pipeline | ✅ Enquire leads → Query |
| | Vendor/planner rolodex | 🟡 CRM | ❌ (not in PRD) |
| Money | Quotation maker, versions, packages | 🟡 "GST-ready quotes" (early access) | ✅ |
| | GST invoices, numbering, revisions | 🟡 Agency tier, early access | ✅ |
| | Receipts, payments, account book, expenses | ❌ | ✅ |
| | Billing passcode | ❌ | ✅ |
| Upload | Pro bulk upload | ❌ main app; 🟡 Faces (waitlist) | ✅ presigned R2, web copies |
| | Originals to studio Drive, quota handling | ❌ | 🟡 needs credentials |
| | Folders per function | ✅ ceremony albums | ✅ |
| | Offline upload queue | ✅ guest PWA | ❌ |
| Gallery | Branded gallery / custom domain | ✅ white-label Studio+, CNAME Agency | ✅ themes; ❌ custom domain |
| | Access control | private modes, reveal date | ✅ PIN or album ID + date, private/face-only |
| | Watermark | ❌ | ✅ on the fly |
| | Downloads: single / ZIP / to Drive | ✅ / ✅ / ❌ | ✅ / ✅ / 🟡 |
| | Live slideshow at venue | ✅ | ❌ |
| | Film filters, polaroid, photo strip | ✅ | ❌ |
| | Invitation website + RSVP | ✅ | ❌ (not in PRD) |
| Selection | Selected / Important / Remove | ❌ | ✅ |
| | Pick limit, timer, multiple selectors, merge | ❌ | ✅ |
| | Comments, report, Excel, Drive export | ❌ | ✅ |
| | WhatsApp reminders | ❌ | 🟡 needs credentials |
| Face AI | Selfie → my photos | 🟡 "coming soon" in calculator | ✅ built; 🟡 model licence pending |
| | Runs on pro photos | 🟡 Faces (waitlist) | ✅ core flow |
| | Liveness | ❌ not mentioned | ✅ blink/turn, two selfies |
| | People clustering | ✅ claimed | ✅ people view |
| | Aesthetic curation | ✅ claimed | ❌ |
| | Selfie retention | embedding up to 30 days | **deleted right after matching** |
| | Model licence | InsightFace (risk) | swappable; AuraFace/YuNet/SFace candidates |
| | WhatsApp delivery of matches | ❌ | 🟡 needs credentials |
| Guest capture | QR guest camera, no app | ✅ core | ❌ (not in V1) |
| | Timed group-capture moments | ✅ | ❌ |
| Growth | Portfolio page + QR | ❌ | ✅ |
| | Referral | ✅ venue referrals | ✅ |
| | Insights | ✅ | ✅ |
| | Public API | 🟡 Agency+ (claimed) | ❌ |
| Platform | Notifications | 🟡 email | ✅ centre; 🟡 providers need credentials |
| | Data export / deletion | 🟡 email request | ✅ export, deletion, Forget me |
| | Super-admin | unknown | ✅ |

### 11.3 Pricing approach

| | Candids | Studio Slate |
|---|---|---|
| Model | Per event (couples) + subs (studios, planners) | Studio subscription + AI credits/packs (prices unset) |
| Studio entry / mid | ₹4,999 / ₹12,999 a month | TBD |
| Face AI | +₹500/event (coming soon); Faces ₹1,499/event | AI credits/packs (TBD) |
| Storage cost exposure | They hold all photos until expiry | Low: originals on studio Drive |

A studio running 10 weddings a month would pay Candids ₹13k for guest UGC alone. Studio Slate covers far more, which supports a comparable or higher price.

### 11.4 Architecture

| | Candids | Studio Slate |
|---|---|---|
| App | Next.js on Vercel, single app | Next.js 16 + FastAPI modular monolith |
| DB | Supabase Postgres + pgvector | RDS Mumbai Postgres + pgvector |
| Auth | Supabase Auth | Own (Argon2id, OTP, Google PKCE, CSRF) |
| Jobs | not visible | Procrastinate worker |
| Media | R2 + Workers | R2 web copies + signed `/img` behind CDN; originals on Drive |
| Face AI | InsightFace fine-tune (GPU implied) | ONNX CPU workers, swappable |
| CRM | Embedded Krayin, separate DB | Native |
| Data residency | Mumbai claimed; sub-processors in EU/US | Mumbai |

### 11.5 Scorecard

| Area | Candids | Studio Slate |
|---|---|---|
| Concept and India fit | 8 | 8.5 |
| Studio workflow depth | 3 | 9 |
| Guest experience | 7 | 6.5 |
| Face AI (shipping) | 4 | 6 (model and licence pending) |
| Gallery and selection | 5 | 9 |
| Privacy / DPDP | 7 | 8.5 |
| Tech foundation | 6.5 | 8 |
| Go-to-market | 7 | 2 |
| Live in market | 5 | 0 |

### 11.6 Takeaways

- **Studio Slate is ahead on:** the studio back office, client selection, originals in Drive and selfie privacy.
- **Candids is ahead on:** being live and marketed (SEO, city and comparison pages), the guest-shot fun features, and planner and venue channels.
- **Risk:** if Candids ships Faces and a working CRM, it overlaps with our delivery and face-match value.
- **Options (each needs owner approval):**
  - Phase 1.1: a guest upload QR feeding the event gallery.
  - Later: a live slideshow.
  - Before launch: a marketing site using the same SEO playbook.
