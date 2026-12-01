# Product roadmap from the second founder review (29 Nov 2026)

**Sources:**
- the board (`board.md`);
- the code audit (`product-audit.md`, 35 items with file paths);
- the competitor feature matrix (`competitor-features.md`);
- the 20-buyer panel (`panel/results.md`).

**Rules:** every item respects CLAUDE.md. Anything that reopens rejected scope is marked **(needs owner decision)**. Effort: S = under 1 day, M = 1–3 days, L = a week or more.

## The verdict, in one line

The product doesn't need more features to be feasible. It needs:
- the hand-offs families see (WhatsApp, Drive, links) to never fail silently;
- a first wedding that's quick to set up;
- measured costs.

Competitors win on feature count (live upload, apps, video). Studio Slate can only win on smoothness and trust, so those come first.

## 1. Fix before the beta: bugs and silent failures (P1)

| # | What | Why | Effort | Where |
|---|---|---|---|---|
| 1 | **The reminder counter counts messages that were never sent.** With WhatsApp off, `notifications.send()` returns without sending, but `selection_reminders` still adds 1 to `reminders_sent`. All 5 reminders get used up and none arrive. *Verified in the code.* Count only messages that were really sent, and fall back to email/SMS | The family never gets a reminder, so selection stalls. That's exactly the guarantee's trigger | S | `backend/app/features/maintenance.py:55-76`, `notifications/service.py:41` |
| 2 | **Tell the studio when Drive stops**: quota pause, revoked access, a photo FAILED after 10 tries. Today these are only logged. Add an in-app alert and email, a per-booking "1,240 of 1,300 in Drive" status, and Retry | CLAUDE.md requires the studio to be notified. It's also the board's #2 risk | M | `media/drive.py`, `photos-panel.tsx` |
| 3 | **Don't hold DB row locks during Drive uploads or face analysis** | On the single beta server, the jobs block each other and use up connections | M | `media/drive.py`, `faces/service.py` |
| 4 | **Stream Drive uploads in chunks**: each original, often a 40–80 MB RAW, is loaded fully into memory today | It's a memory risk on a free server | M | `media/drive.py` |
| 5 | **Family picks save instantly on slow phones**: show the mark at once and retry in the background | A failed save is lost after a toast, on low-end Android over 4G | S–M | `features/gallery/client/gallery-app.tsx` |
| 6 | **Founder ops view**: failed jobs, failed messages, stuck photos, last backup | The `ops.md` morning check has nothing to look at | M | `backend/app/features/admin/*` |
| 7 | **Fix the docs**: the portfolio, `/p/[slug]` and referral are listed as Built but were removed on 12 Nov | Wrong docs mislead marketing and future work | S | `docs/FEATURE_MAP.md` row L, `docs/design/PAGE_ARCHITECTURE.md` |

## 2. Refinements that make the first wedding smoother (P1)

| # | What | Why | Effort |
|---|---|---|---|
| 8 | **Hide Tasks, Enquiries, Expenses, the account book and VIP people** behind a "More tools" switch, the way solo mode hides Crew | All three board members asked; the panel's top pass reason is habit | S–M |
| 9 | **A "first quotation in 15 minutes" path**: Get started runs package → booking → send quotation → publish selection → export to Drive. Its done/hidden state is saved on the server | The board's fast-first-win condition; the offer's setup promise | M |
| 10 | **No-sign-in guest search** (consent → selfie → results; sign-in only to send on WhatsApp or download everything). *Approved on 26 Nov, not built yet* | It answers the category's top complaints (forced data, OTP that doesn't arrive) and cuts OTP message spend | M |
| 11 | **Selection progress in reminders**: "38 of 300 picked, closes 5 Dec", plus a studio-side "who hasn't started" list | Reminders that get acted on; the guarantee depends on selection finishing | S |
| 12 | **One WhatsApp share for each hand-off**, with prepared text: quotation link, selection link and PIN, guest QR, crew call sheet | Studios live on WhatsApp; fewer copy-paste mistakes | S–M |
| 13 | **Show "Quotation opened 2 times, last yesterday 9 pm"** (already stored as `open_count`) | Free value from data that already exists | S |
| 14 | **Clear states after selection closes**: "Export to Drive finished / failed", with Open in Drive | The guarantee is about picks landing in Drive | S |
| 15 | **Merge Dashboard and Today**, or make Today the landing page | Fewer pages in the first five minutes | S |
| 16 | **Say when RAW-only uploads get no gallery copy or face search** | Avoids "why are my photos missing" | S |

## 3. Features that add value (P2, before or soon after launch)

| # | What | Answers | Effort |
|---|---|---|---|
| 17 | **Cost meter per wedding**: CPU seconds and messages by template, as ₹ per wedding in admin. Turn the plan's face allowance into a real cap | The board's money condition; the CFO's biggest unknown | M |
| 18 | **Consent note in the app**: a PDF plus a link filled with the studio's name, the gallery expiry and a grievance contact. Extend it into a family trust page (what was scanned or deleted, "Forget me" count) | Trust passes in both panels (face-scan legality, P002, P011, P014, P016). It answers the Monopoly lens's "trust as the brand" | S–M |
| 19 | **Proof report per wedding**: days to finish selection, picks, guests served, reminders sent, link opens | The guarantee's evidence, testimonials and renewals (the Offers lens) | M |
| 20 | **Import clients and bookings from a spreadsheet**, with column mapping, preview and clash warnings | Replaces most of the 2-hour setup; habit objection; P008 asked for import | M |
| 21 | **A labelled demo wedding** with placeholder images (never real photos) | Try the family flow without risking a real wedding (timing and trust passes) | M |
| 22 | **Face-match review**: hide a wrong match or merge people before guests see them, plus "Not me" for guests | Competitor complaint #4 (wrong matches); Product lens | M |
| 23 | **Choose which functions get face AI, and skip near-duplicate burst frames** | Cuts the largest variable cost | M |
| 24 | **UPI QR on invoices and receipts** (the studio's own UPI ID, exact amount) | Two competitors have payment collection. Approved as gap-plan item 9 | S–M |
| 25 | **Optional client GSTIN** on invoices and the GST register | The register's GSTIN column is blank today; corporate events need it | S |
| 26 | **Tally (TallyPrime XML) export**, tested with a real CA | Asked for in 3 of 40 panel answers (P003, P012 twice). Don't claim it until it's tested | M–L |
| 27 | **Optional "Review us on Google" card**, never a gate. *Approved on 26 Nov* | Peer proof (habit and trust) | S |
| 28 | **Pre-registration** (guests register a selfie before the event and are told when photos are live). *Approved on 26 Nov* | 3 competitors have it; it brings guests back | M–L |
| 29 | **Gallery speed budget** on slow 4G (LCP, JS size) in CI, and preload the liveness model during consent | Low-end Android is a CLAUDE.md rule; there's no measurement today | S–M |

## 4. Competitor features we don't have: what to do

| Feature | How many competitors | Recommendation |
|---|---|---|
| **Live upload during the event** | 5 of 5 | **Consider for 1.1** as browser upload from a laptop at the venue to a live gallery. Camera tethering or desktop sync is **rejected scope (needs owner decision)**. This is the strongest feature gap |
| **Video delivery** | 4 | **1.1**: links or short clips in the gallery. Full video hosting breaks the cost-first rule |
| **Gallery analytics** | 4 | **Already built** (event insights: views, downloads, guests, picks, most loved). Market it, it's not a gap |
| **Portfolio website / custom domain** | 4 | Removed on 12 Nov. **Needs owner decision** to bring back; a trust page (item 18) covers part of it |
| **Sell photos / paid downloads** | 4 | **Needs owner decision.** Pay-to-unlock is rejected; selling prints or downloads to guests is a different idea, and it conflicts with the "no payment for your own photos" positioning |
| **Desktop app, photographer mobile apps** | 4 / 3 | **Rejected scope for V1** (Windows desktop later; no photographer mobile apps) |
| **Album design / e-flipbook** | 3 | **Later.** A flipbook of selected photos could be a 1.1 add-on |
| **AI culling** | 3 | **Later, but natural.** The sharpness score already exists (best-first ordering), and culling is the repo's original idea. Keep it behind the model licence rule |
| **Personalised guest reels** | 2 | Later |
| **Many languages** | 1 (Camtom, 10) | English only by rule; revisit with buyers |

**What no competitor has**, so keep it in the pitch:
- the GST register export;
- WhatsApp selection reminders;
- merging several family selectors;
- a consent screen with the selfie deleted;
- multi-function weddings with crew clash warnings (FotoOwl flags clashes, but not per function).

## 5. Optimisation: where the margin comes from

Hand calculations from `numbers.json`. The CFO tool ran at ₹583, ₹417 and ₹333.
- **Face AI and WhatsApp are 72% of variable cost.** The board wants ₹300 a month of contribution at ₹6,999. That needs face AI plus WhatsApp at **about ₹100 a face-search wedding or less**, against the ₹175 estimate. Items 10, 17 and 23 are how to get there:
  - no OTP messages;
  - face AI only on chosen functions;
  - burst frames skipped;
  - guest replies as free service messages.
- **A cheaper plan only works with caps.** With Studio-plan use, the CFO tool shows ₹4,999 (₹417 a month) leaves ₹11 a month and ₹3,999 loses money. A capped Solo plan at ₹3,999 (about 10 weddings, 3 with face search) leaves about ₹246 a month (hand calculation). Caps need item 17.

## The order to do it in (before 1 February 2027)

1. Items 1, 2, 3, 5 and 7, the silent failures. **About 1 week.**
2. Items 8, 9, 10, 11 and 14, the first-wedding path. **About 1–1.5 weeks.**
3. Items 17, 18, 19 and 20: cost meter, trust note, proof report, import. **About 1.5 weeks.**
4. Live beta weddings start. Measure cost, link opens and selection completion.
5. After the go/no-go: items 21–29, then live upload (1.1).
