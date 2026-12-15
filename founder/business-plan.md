# Studio Slate · Business plan

**Verdict: Not yet**

- ✓ Each studio-month earns $509.00 before fixed costs (76% contribution).
- ✓ Year 1 operating profit: $94,508.
- ✓ Break-even is 19 studio-months a day against a capacity of 300.
- ✗ 2 of 20 simulated buyers buy (10%, the bar is 25%).

| key number | |
| --- | ---: |
| Price | $667.00 a studio-month |
| Profit margin at plan | 62% per studio-month |
| Break-even | 19 studio-months a day |
| Year 1 operating profit | $94,508 |
| Startup spend | $55,500 |
| Cash needed before it pays for itself | $76,594 |
| Startup money earned back | month 11 |
| Buyer panel | 2 buy · 18 pass |

## The idea

- **What it is:** a web app that runs an Indian wedding photography studio in one place.
  - Bookings with every function of a wedding (dates, venues, contact people, crew, date and crew clash warnings).
  - Quotations and GST invoices.
  - Uploads, with the originals saved to the studio's own Google Drive.
  - A gallery where the family picks the album.
  - AI face search, so wedding guests find their own photos with a selfie.
- **Who it is for:** Indian wedding and event photography studios.
  - Typically owner-led teams with a few photographers and editors plus freelance crew.
  - They run many weddings a season, each with several functions (haldi, mehendi, sangeet, wedding, reception).
  - They do this today across WhatsApp groups, spreadsheets, PDF quotes and Drive links.
  - A small US pilot (South Asian wedding studios) is a later option, not the launch market.
- **What it sells, at what price:**
  - A yearly subscription per studio. The owner's working price is about ₹10,000 a year (2026-11-14).
  - Tiers and limits are not final. A proposal is Starter ₹4,999, Studio ₹9,999 and Pro ₹24,999 a year, plus paid packs of AI face-search events.
  - GST is extra.
  - Prices are kept in the database, not hard-coded.
- **Where and how:**
  - Online, India first. A web app on laptop and phone. Families and guests open links on their phones; no app install.
  - Marketing site with a free trial.
  - Payment is a Razorpay subscription.
  - Originals stay in the studio's Google Drive, so storage costs stay low.
- **Budget and constraints:**
  - The product is built and tested locally but not launched. Beta hosting is planned on a free Oracle Cloud server.
  - Variable cost per wedding is roughly ₹50–70 for selection only, or ₹150–200 with face AI and WhatsApp (internal estimate).
  - Rules already set:
    - No always-on paid infrastructure without asking first.
    - Guest face data follows India's DPDP Act (consent first, selfie deleted after matching).
    - The face model must be licensed for commercial use.
  - Open questions: cash budget, team size and runway have not been stated.

## Summary

**Verdict: Not yet.** The money checks now pass easily, but only 2 of 20 simulated buyers bought (10%), and the
bar is 25%. Run 3 fixed the cost and the price. What is still missing is proof from real studios.

**What it is:** a web app that runs an Indian wedding studio from quotation to album picks in the studio's own
Google Drive, with guest face search ("Find Me") that needs no app. It's for small and solo studios (15–60 weddings a year).

**The three numbers** (Studio plan ₹7,999 a year, lean costs, from `cfo.md`):
- **Contribution:** ₹509 a studio-month (76%), up from ₹177 in run 2, after the infra fixes in `infra.md`.
- **Break-even:** 19 paying studios. With full costs (₹7,000 hosting, ₹10,000 marketing), 38.
- **Year 1:** +₹94,508 operating profit and the ₹55,500 startup spend earned back in month 11. With full costs,
  −₹19,492. Cash needed before it pays for itself: ₹76,594 lean, ₹1,32,192 at full cost.

**What run 3 decided:**
- **Infra (`infra.md`):** stay on Oracle and Cloudflare, not AWS, for now (this needs an owner OK and a new ADR). Make face
  detection about 10× cheaper, add a standby server and monitoring for the season. Cost per wedding falls from
  ₹60–175 to ₹25–60.
- **Pricing (`pricing.md`):**
  - Free;
  - Solo ₹2,999 (below Camtom);
  - **Studio ₹7,999** (recommended);
  - Pro ₹24,999.
  - Find Me add-on: ₹149 an event, or packs of 10 for ₹999 and 30 for ₹2,499.
  - A 30-day trial on Studio, which then drops to Free and never locks out.
- **Offer (`offer.md`):** "First Wedding Free" for 100 founding studios until 31 March 2027:
  - a 2-year price lock;
  - free setup;
  - 10 Find Me events;
  - a selection guarantee.
  - Contribution after the offer is still ₹393 a month.
- **Marketing (`marketing.md`):** photographer WhatsApp groups, founder Reels, outreach to 150 studios in one city,
  and the "Made with Studio Slate" footer. The budget is ₹5,000 a month; launch is 1 March 2027.

**Where the board and the panel agree:** proof on real weddings, and trust in peers, decide this; habit (10 of 18
passes) blocks buyers more than price.

**The biggest risk:** the free and cheap plans fill up with studios that never pay, and a wedding-day failure in
front of a family. Answers: tight Free limits, the 60-day Free → paid number in `marketing.md`, and Stage B infra
before the season.

**This week:**
- Ship the face-detection cost fix and the monitoring (`infra.md`, fixes 1–4).
- Put the plan limits into `/admin`.
- Get 3 studios to run one real wedding each on the beta.

*The panel is simulated buyers, and the numbers are projections. Not financial, legal or tax advice; an
accountant should check the structure and GST before money moves.*

## What the board said

**Vote: 3 fund if, 0 pass.** Average score **4.3 / 10**, down from 5.3 on 28 November.

| Lens | Score (was) | Vote |
|---|---|---|
| Offers | 5 (6) | Fund if |
| Monopoly | 3 (4) | Fund if |
| Product | 5 (6) | Fund if |

Memos: [offers](board/offers.md), [monopoly](board/monopoly.md), [product](board/product.md). The first meeting is in `history/run-2026-11-28/`.

**Why the scores fell:** the research showed that Camtom sells nearly the same bundle at ₹3,499. So features no longer set the business apart, and the ₹177 margin a month at the founding price leaves no room for a price fight. The board still sees one real gap, **how guests and families are treated**, but nothing proves it yet.

### Risks more than one member raised (most dangerous first)

1. **It looks like Camtom at twice the price.**
   - Raised by all three.
   - If the first five minutes feel like Camtom, the cheaper app with 3.2K reviews wins.
2. **The hand-offs fail in front of families.**
   - Raised by all three.
   - Drive, WhatsApp and Razorpay have never run live.
   - The category's top complaints are exactly these failures: links that don't open, forced data, wrong matches.
3. **Thin, unmeasured economics.**
   - Raised by Offers and Monopoly.
   - The ₹175-a-wedding face AI and WhatsApp cost is an estimate. A free first wedding, refunds and hand setup all come out of ₹177 a month.
4. **Habit and trust, not price, stop buyers.**
   - Raised by Product and Monopoly.
   - 13 of 17 simulated passes.
   - There's no channel through photographer groups yet.

**Where the members disagree:**
- **Price.** The Offers lens asks whether ₹9,999 could hold if the guest experience is visibly better. The Monopoly lens sees no room above Camtom without proof.
- **Lock-in.** The Monopoly lens wants switching costs built deliberately: history and invoice numbering. The Product lens wants to cut modules first.

### Product changes the board asked for (merged, most votes first)

| # | Change | Asked by | Type |
|---|---|---|---|
| 1 | **Make the guest path the cleanest in the category**: links open with no OTP wall, browse by function without a selfie where the studio allows it, face search as an optional shortcut | All three | Refine |
| 2 | **Hide tasks, leads, expenses, the account book and VIP people** until a studio asks; the first wedding shows booking → quotation → upload → selection → Drive | All three | Cut / hide |
| 3 | **Measure face AI and WhatsApp cost per wedding** in the app, with caps or packs for heavy use | Offers, Monopoly | Add |
| 4 | **A fallback for every hand-off**: SMS/email if WhatsApp fails, a visible Drive-quota status with the gallery still serving, a re-send link | Product, Offers (health check) | Add |
| 5 | **A family-facing trust page / compliance pack**: what is scanned and deleted, a consent record, a "Forget me" log | Product, Monopoly | Add / refine |
| 6 | **A proof report per wedding**: days to finish selection, picks, guests served, reminders sent | Offers | Add |
| 7 | **Import from a spreadsheet**: bookings, crew and packages in one paste | Offers | Add |
| 8 | **"Not me" / "missing photo" corrections** on face matches, with a confidence note | Product | Add |
| 9 | **A guest-to-studio loop**: a quiet studio credit on galleries and posters | Monopoly | Add |
| 10 | **Onboarding that ends when the family opens the selection link**, timed | Product | Refine |

### Conditions (a checklist for the rest of the pack)

- [ ] **A one-sentence promise about the family and guest experience**, on the pitch and the onboarding screen. *(marketing, product)*
- [ ] **At least one real wedding end to end, live**, with no manual fixes, before taking pre-sale money. **Then 3 or more by 1 February**, each with a proof report. *(launch)*
- [ ] **Measured cost per wedding** that keeps the founding price at ₹300 or more a month of contribution, or a price nearer ₹9,999 that buyers accept. *(cfo, pricing)*
- [ ] **Pre-sale proof:** at least 10 paid ₹999 deposits from 100 asked (Offers). The Monopoly lens asks for 20, from one named beachhead, with the cost of winning each recorded. *(launch, marketing)*
- [ ] **The guest edge measured on beta weddings:** link-open rate, taps to the first photo, match corrections, selection finished by the deadline. *(launch, product)*
- [ ] **Secondary modules hidden before the beta.** *(product)*
- [ ] **A named beachhead** with a studio count. *(marketing)*

### The strongest version the board can see

**The strongest version:** the wedding app families and guests never complain about, sold to one beachhead of mid-size studios.
- **Built around the moment the family picks the album and guests find their photos**, with the studio's own name on every screen.
- **Booking, quotation and GST stay**, but quietly, as the reason the data lives in one place, not as the pitch.
- **What it has to prove:** it wins by being measurably smoother on real weddings (links that open, fewer taps, selection finished on time), not by having more features than Camtom.
- **Lock-in:** it grows each season through invoice numbering, client history and the CA's register.

The board would fund it after **3 real weddings with numbers and 10–20 paid deposits**. Until then it's a well-built product with an unproven edge.

## The competition

Checked 2026-11-28 from public pages only. Full rows with prices and headlines: `competitors.csv`. Reviews are research, not testimonials. Pages that could not be read: Capterra and G2 (bot check or 403), so their ratings come from search snippets only. PixaConnect, Studionity and Candids have no public reviews that I could find.

### 1. Who is there, most direct first

| # | Name | Type | Comparable yearly price | Overlap with Studio Slate |
|---|---|---|---|---|
| 1 | [Camtom](https://camtom.in/) | Direct | ₹3,499 + GST, All Features | Nearly all of it: CRM, quotations, GST bills, calendar, crew per shoot, selection, selfie search, originals in Drive |
| 2 | [PixaConnect](https://www.pixaconnect.com/pricing) | Direct | ₹4,499, Max (Studio ₹2,499) | Drive originals, face scan, selection with limits; light "Studio" tools, no GST billing found |
| 3 | [Studionity](https://studionity.com/pricing) | Direct | ₹7,999 Photos + ₹11,988 Billing, sold separately | Face delivery on WhatsApp; billing is a separate product |
| 4 | [Kwikpic](https://www.kwikpic.in/landing/pricing) | Direct | ₹11,990, Essential Lite | Hosted face galleries, favourites, team login; no bookings or billing |
| 5 | [FotoOwl](https://www.fotoowl.ai/pricing) | Direct | ≈₹10,992 (₹916/mo billed yearly) | Hosted galleries, face search, WhatsApp, selection; separate CRM |
| 6 | [Candids](https://candids.in/photographers) | Direct (guest side) | ₹49,990, Solo | Guest camera and face search; CRM only on ₹1.3 lakh+ tiers |
| 7 | [Fyond](https://fyond.com/studio) | Indirect | ₹3,500, Self-Serve | Generic Indian ERP with a studio module and GST invoices; no gallery |
| 8 | [Studio Ninja](https://www.studioninja.co/pricing/) | Indirect | $27/mo (≈$269/yr ≈ ₹25,200) | CRM, booking, quotes; no gallery, no GST |
| 9 | [Pixieset Suite](https://pixieset.com/pricing-suite/) | Indirect | $336/yr ≈ ₹31,400 | Gallery and Studio Manager; US-style, no GST, no face search found |
| 10 | [HoneyBook](https://www.honeybook.com/pricing) | Indirect | $348/yr ≈ ₹32,500 | CRM, proposals, invoices; no gallery |
| – | [Vyapar](https://vyaparapp.in/pricing) | Substitute | ₹4,799, Gold | GST billing only |
| – | WhatsApp + Sheets + Drive links + Word/Canva quotes | Substitute | ₹0 for WhatsApp and Sheets; Drive and Canva plans not price-checked | Everything, by hand |

Earlier research listed Camtom at ₹1,299 and ₹1,999. Its current page shows five plans from ₹999 to ₹3,499.

### 2. Price range for the comparable plan

$ converted at **₹93.5 = $1**, based on mid-November 2026 reports of about 93.3 to 94.0 ([HDFC Sky, 18 Nov](https://hdfcsky.com/news/rupee-rises-24-paise-to-93-27-against-us-dollar-in-early-trade-november-18-2026)). Prices are per year, before tax, for the 10 direct and indirect tools.

- **Lowest:** ₹3,499 (Camtom All Features)
- **Median:** ≈₹11,500 for all 10 tools; ₹7,999 for the 7 Indian tools only
- **Highest:** ₹49,990 (Candids Solo)

Studio Slate's ₹9,999 sits near the overall median. It costs about **3× Camtom**, which sells nearly the same bundle.

### 3. Positioning map

The across axis runs from **delivery only** (left) to **runs the whole studio** (right). The up axis is **price per year**.

```
 ₹50k | Candids
      |
 ₹30k |                                   HoneyBook  Pixieset
 ₹25k |                                   Studio Ninja
      |
 ₹12k | Kwikpic  FotoOwl
 ₹10k |                                      ★ Studio Slate
  ₹8k | Studionity Photos
  ₹5k |        PixaConnect          Vyapar (billing only)
  ₹3k |                                  Fyond   Camtom
      +------------------------------------------------------
        delivery only            ->          runs the studio
```

The upper right holds US CRMs with no Indian GST, no multi-function weddings and no face search. The lower right is **Camtom** alone, and it already sits where Studio Slate wants to be, at a third of the price. Studio Slate is only clearly "more" than Camtom on three things: multi-function weddings with clash warnings, web-only guest flows with consent first, and multi-selector merge. None of them has public evidence of demand yet.

### 4. Complaints, ranked

Reviews read: Kwikpic guest app, 1-star filter, ~60 reviews ([Play](https://play.google.com/store/apps/details?id=com.kwicpic)). Kwikpic Business, all 29 loaded ([Play](https://play.google.com/store/apps/details?id=com.kwikpicphotographer)). Camtom photographer app, 1 to 4 stars ([Play](https://play.google.com/store/apps/details?id=com.myepick.camtom)). Camtom guest gallery app, 67 loaded ([Play](https://play.google.com/store/apps/details?id=com.myepick.photoselection)). HoneyBook, 1 to 3 stars, 24 reviews ([Trustpilot](https://www.trustpilot.com/review/honeybook.com)). Pixieset, 1 to 3 stars, 15 reviews ([Trustpilot](https://www.trustpilot.com/review/pixieset.com)). Counts are approximate.

1. **Forced selfie and personal data distrust (guests), ~26.** Kwikpic: "why is it mandatory to upload a selfie to use the app?" (1★, 17 Jan 2026). Camtom: "a forced ai model which you can't pass through without submitting your selfie" (1★, 4 May 2026).
2. **Can't open the shared photos (link, OTP or login fails), ~13.** Kwikpic: "Photos still not accessible from the link despite logging in" (1★, 19 Feb 2026). Camtom guest app: "it says login success but nothing appear" (2★, 2 Mar 2024).
3. **Guests forced into an app, an Instagram follow or a payment for their own photos, ~8.** Camtom guest app: "forcing users to follow on Instagram to see our own photos" (1★, 14 Jul 2026). Camtom: "forcing my clients to download their mobile app and pay hidden service charges" (1★, 1 Jun 2026). The Camtom guest app is also marked "Contains ads" on Play.
4. **Face match wrong or failing, ~8.** Camtom guest app: "it take our pic but given other people pic" (1★, 26 Nov 2024). Kwikpic: "Doesn't even recognise faces" (1★, 6 Apr 2024).
5. **US CRMs: bugs (7), price rises (6) and support (6) out of 24 HoneyBook reviews.** "Honeybook went from $200 to over $600" (3★, Sep 2026). Pixieset's top theme is billing and cancellation (6 of 15): "impossible to cancel your plan" (1★, May 2023).
6. **Download quality and no bulk download, 4 (thin).** Kwikpic: "when I download the pics … becomes dull images" (1★, 27 Jan 2026).
7. **Photographer-side mobile upload and sync, 3 (thin).** Camtom: "kindly rectify the issues in uploading photos through mobile" (1★, 16 Jun 2026). A 5★ review asks for folder auto-sync (3 Dec 2025).

Camtom's photographer app is rated 4.6 from 3.22K reviews and is mostly praised for support. Owners like it. The pain lands on **their clients and guests**.

### 5. The gap

On features there is **no real gap**. Camtom already bundles CRM, GST bills, quotations, crew, selection, face search and Drive originals for ₹3,499.

The gap is in **how guests and families are treated**. The most frequent complaints across Indian delivery apps (themes 1 to 4, ~55 reviews) are about apps forcing a selfie, an install, an Instagram follow or a payment, and about links that don't open. That hurts the studio's reputation ("ruining my business reputation", Camtom 1★). Studio Slate's design fits this directly:

- No install
- A consent screen first
- The selfie deleted after matching
- Optional sign-in
- No forced follow or pay-to-unlock

Studio Slate could own **"the studio suite your clients won't complain about"**, with multi-function weddings as a second reason to choose it. This is a positioning gap, not a feature moat, and it does not by itself justify charging 3× Camtom.

### 6. The threat

- **Camtom, fastest.** It has the same bundle, a 4.6 rating from 3.2K reviews, 24×7 WhatsApp support and Drive originals. It already deletes selfies. Adding a web-only guest flow, a consent screen and dropping the forced follow is weeks of work, and it could then undercut Studio Slate at ₹3,499.
- **PixaConnect.** It is web-first with Drive originals at ₹2,499–4,499 and already lists "Studio" tools. Adding GST quotes and invoices would make it a cheaper Studio Slate.
- **Studionity and FotoOwl.** Both already sell billing or CRM as add-ons. Bundling them into one plan is a pricing change, not engineering.

## The buyer panel

**2 buy · 18 pass** (10% buy) out of 20 simulated buyers. Seed 715768, so the same cards can be dealt again.

These are simulated buyers, not customers. Use this to find objections and weak spots, then confirm the big ones with real people before you spend.

### By segment

| group | buyers | buy rate |
| --- | ---: | ---: |
| Solo or two-person studio (10-25 weddings a year) | 8 | 12% |
| Small studio, 3-6 people plus freelancers (25-60 weddings a year) | 8 | 12% |
| Established studio, 7-15 people (60+ weddings a year) | 4 | 0%  (thin) |

### By buying behaviour

| group | buyers | buy rate |
| --- | ---: | ---: |
| Early adopter | 2 | 100%  (thin) |
| Price-first | 3 | 0%  (thin) |
| Already on Camtom or PixaConnect | 4 | 0%  (thin) |
| WhatsApp and Sheets only | 5 | 0%  (thin) |
| Client-experience first | 3 | 0%  (thin) |
| Asks other photographers | 3 | 0%  (thin) |

### By income

| group | buyers | buy rate |
| --- | ---: | ---: |
| under $1,291,000 | 6 | 17%  (thin) |
| $1,291,000 to $3,532,000 | 7 | 14%  (thin) |
| $3,532,000 and up | 7 | 0%  (thin) |

### Why they pass

| reason | buyers | in their words |
| --- | ---: | --- |
| habit | 10 | "My families already pick photos from a Drive link on WhatsApp and nobody complains, so I don't see why I'd pay for a new system and retrain 10 people in the middle of the season. I might run the free trial on one wedding, but I wouldn't pay this month." (P001) · "I already pay a few thousand a year for selection and face search and it mostly works, and at 10-25 weddings I don't need a booking calendar or crew clash warnings, Sheets and WhatsApp are fine for that. Paying double to switch tools mid-season isn't worth the hassle." (P002) |
| price | 3 | "I'd happily run the free wedding, but I'm not paying ₹6,999 plus GST up front when WhatsApp, Sheets and Drive cost me nothing and my money only comes in during the season. I'd decide after I see it work and the season's advances are in." (P005) · "I've never paid for studio software and WhatsApp plus my sheet works fine. If I ever do pay, Camtom already gives selection, face search, quotes and GST bills for ₹3,499, so ₹6,999 plus GST is double for the same things." (P007) |
| timing | 2 | "It's end of November, I have back-to-back weddings till February and my team of fifteen runs fine on our WhatsApp groups and the sheet. The price is nothing for us, but I'm not asking my editors and photographers to learn a new system in December." (P006) · "It's peak season and I barely sleep in December. I'm not putting a new link in front of a bride's family now, because if it breaks they blame my studio, not your app. The free trial on one wedding is fair, so I'd maybe try it on a February or post-season booking, but I'm not paying for anything this month." (P018) |
| trust | 2 | "Nobody in my photographer WhatsApp groups is using this yet, and I'm in the middle of peak season with no time to try new software on a real wedding. My WhatsApp, Sheets and Drive setup works well enough for 15-20 weddings a year." (P014) · "The price is nothing for me, but I'd only run the free trial on one wedding first, and I won't pay until I've seen the family and guests use it without calling me to complain. One bad link experience with a client costs me more than ₹7,000." (P016) |
| quality | 1 | "The price is nothing for a studio my size, but my families are fine with a WhatsApp group and a Drive link, and I've already had clients grumble about apps and links. I'd maybe run the free trial on one wedding, but I'm not paying until I've watched a real family, including the elders, get through selection without calling me." (P010) |

### Why they buy

| reason | buyers | in their words |
| --- | ---: | --- |
| convenience | 2 | "Album selection over WhatsApp photo numbers is my biggest daily mess, and online quotations the family accepts would make us look far more professional. At under ₹7k a year for the whole team, with a free real wedding first and a refund, I'll try it on my next booking and pay if selection works." (P003) · "I like tools that make the studio look sharp to families, and online quotes plus phone selection that lands in my Drive is exactly that. At ₹6,999 with a free trial wedding and a refund, trying it on my next booking costs me almost nothing." (P009) |

### What would flip a no

- The free trial wedding going smoothly, so the family finishes selection without calling us and my CA says the GST register saves him real time each quarter.
- Several photographers in my WhatsApp groups using it for a full season and saying selection is smoother than Camtom, plus a clear written DPDP compliance answer, at close to what I pay now.
- Seeing a studio like mine run a full wedding selection on it without chaos, and trying it free in March when the season is over.
- If the free trial wedding saves me the selection back-and-forth, and I can pay the first half after my season's first advances come in, not up front.
- Let me run the free trial on one small wedding in March after season, and show me another studio my size that has done a full season on it without problems.
- A founding price at or below Camtom's, around ₹3,500 a year, with the free trial wedding first so I can see families actually finish selection on their phones.
- If it imported my existing setup and I could try it on one small off-season wedding next to my current tool, with the selection working at least as smoothly, I would look again after the season.
- Seeing one of my own families finish selection on their phones without complaints on the free trial, and hearing from another big studio whose clients actually liked it.
- Two or three photographers from my groups or association saying they've used it on real weddings with no problems from families, plus a clear legal write-up on the guest face search that I can show a client.
- Direct export into Tally or Vyapar that my CA signs off on, plus a couple of studios in my WhatsApp groups saying it worked on a real wedding.
- Two or three photographers from my WhatsApp group or association using it on real weddings and telling me the family selection actually worked.
- Two or three photographers I know from my group or association using it through a full season and telling me selection and the face search worked without any complaints from families.

Buyers say they would buy **1.0 times** in the first month on average.

20 buyers gave all four price answers. Run founder-pricing's van_westendorp.py on the answers folder.

## Pricing

All amounts are rupees per studio before 18% GST. The tools print "$", but every value is rupees. Runs 1–2 are in
`history/run-2026-11-29/pricing.md`. Plan limits and prices live in `/admin` (never hardcoded); no per-seat or
per-GB pricing (rejected scope), so plans differ by weddings, Find Me events and roles, never by GB or by seat.

### What buyers said (simulated: picks what to test, not proof)

`pricing-curve.md`, 20 buyers, unchanged from run 2:

| Point | ₹ a year | Meaning |
|---|---:|---|
| PMC / OPP | 2,102 | Least resistance; below it, "too cheap to be good" |
| IPP | 5,021 | As many call it a bargain as expensive |
| PME | 11,954 | Above it, too many won't buy |

Medians: too cheap ₹1,500, bargain ₹4,000, getting expensive ₹9,000, too expensive ₹15,000. Established studios
put "too expensive" at ₹15,000–75,000; solo and price-first studios at ₹8,000–14,000.

### What competitors charge (like for like)

| Tool | What a 40-wedding studio with 12 face-search events pays a year | Source |
|---|---:|---|
| Camtom | ₹3,499 (All Features) | `competitors.md`, 28 Nov |
| Wedza | about ₹7,000+: Basic ₹2,149 (₹199/30 days, yearly −10%) + Cloud Gallery ₹3,661 (only 5,000 photos) + 12 × ₹99 FaceFind; more gallery space and invoice designs on top | wedza.in/pricing, /facefind-ai, /wedza-gallery (13 Dec) |
| PixaConnect Max | ₹4,499 (no bookings or GST) | `competitors.md` |
| FotoOwl | about ₹11,000 (gallery and face search only) | fotoowl.ai/pricing |
| Kwikpic | ₹11,990 (gallery and face search only) | `competitors.md` |

**The lesson from Wedza:** a free plan and a tiny entry price get studios in. Galleries, face search and branding
are where the money is, sold as add-ons and higher tiers.

### What the business needs (CFO tool, `cfo.md`)

Costs after `infra.md`: ₹25 for a selection-only wedding, about ₹60 for one with Find Me.

| Plan | Price a year | Use assumed | Contribution a month | Break-even if every studio were on it |
|---|---:|---|---:|---:|
| Solo | ₹2,999 | 15 weddings, 3 Find Me | ₹204 (82%) | 48 |
| Solo (test) | ₹3,499 | same | ₹245 (84%) | 40 |
| **Studio** | **₹7,999** | 40 weddings, 20 Find Me | **₹509 (76%)** | 38 full cost, 19 lean |
| Pro | ₹24,999 | 120 weddings, 40 Find Me | ₹1,667 (80%) | 6 |
| Studio at Solo price | ₹4,000 | 40 weddings, 20 Find Me | ₹175 | 110 |

Every plan stays above variable cost. The last row is why the cheap plans are capped.

### The decision: 4 plans

Monthly billing = yearly ÷ 10 (yearly saves two months). Half-yearly billing is offered on every paid plan for
seasonal cash flow.

| | **Free** | **Solo** | **Studio** (recommended) | **Pro** |
|---|---|---|---|---|
| Price a year | ₹0 | **₹2,999** | **₹7,999** | **₹24,999** |
| Monthly | – | ₹299 | ₹799 | ₹2,499 |
| For | Trying it, part-timers | 1–2 person studios | Studios with a team and crew | Established studios, 60+ weddings |
| Weddings with galleries a year | 2 (1,000 photos each, 30-day validity) | 15 | 50 | 150 (fair use) |
| Find Me events included a year | Buy per event | 3 | 12 | 40 |
| Bookings, calendar, clash warnings, crew list | 5 active bookings | Unlimited | Unlimited | Unlimited |
| Quotations, packages, GST invoices, payment plans, "I've paid" | ✓ | ✓ | ✓ | ✓ |
| Album selection (several selectors, merge, reminders) | ✓ | ✓ | ✓ | ✓ |
| Logins and roles | Owner | Owner + 1 | 6, every role incl. crew and post manager | 15 |
| Automatic WhatsApp messages a month (capped) | 0 (one-tap drafts free) | 50 | 300 | 1,000 |
| Fill with AI credits a month | 20 | 100 | 300 | 1,000 |
| Studio Slate footer on quotes and galleries | Yes | Yes (remove: add-on) | Removed | Removed; own domain when built |
| Deliverables tracker, family tracking page | ✓ | ✓ | ✓ | ✓ |
| Desktop culling app (Windows) | – | – | ✓ | ✓ |
| Gallery validity | 30 days | 1 year | 1 year | 1 year |
| Support | Help pages | Email | Email + WhatsApp | Priority WhatsApp + setup and migration done for you |

**Why each step up:**
- Free → Solo: a second real wedding, or the gallery has to last past 30 days.
- Solo → Studio: more than 15 weddings, a team that needs logins, or the footer off.
- Studio → Pro: more than 50 weddings, or the studio wants the switch done for it in the off-season.

**Why Studio is ₹7,999, not ₹9,999:** it sits below the "getting expensive" median (₹9,000), costs about what
Wedza really charges a 40-wedding studio, and still leaves ₹509 a month (76%). At ₹9,999 the margin is higher
but the gap to Camtom (₹3,499) becomes 2.9×, which the panel's top objection is about.

**Why Solo is ₹2,999:** it is the one plan priced *below* Camtom, so "cheaper than Camtom" is true for anyone
who starts small. It is capped, so it can't swallow Studio. It still leaves ₹204 a month (82%).

### Add-ons (credits never expire, on any plan)

| Add-on | Price | Our cost (est.) | Why |
|---|---:|---:|---|
| **Find Me event, single** | ₹149 | about ₹35 | Includes the gallery, unlike Wedza's ₹99 which needs Cloud Gallery |
| **Find Me 10-pack** | ₹999 (₹100 each) | about ₹350 | Season stock-up |
| **Find Me 30-pack** | ₹2,499 (₹83 each) | about ₹1,050 | Busy studios; cheaper than Wedza per event |
| Extra 10 weddings with galleries a year | ₹999 | about ₹250 | Solo and Studio studios having a big season, without forcing a plan change |
| WhatsApp message pack, 500 automatic messages | ₹299 | about ₹60 | Above the monthly cap; drafts the studio sends itself stay free |
| Fill with AI, 500 credits | ₹149 | about ₹40 (est.) | Above the monthly credits |
| Remove Studio Slate branding (Solo) | ₹999 a year | ₹0 | White label for small studios |
| Setup and migration done for you | ₹2,999 once | founder time | Free on Pro and for founding studios |

Google review card, payment links through the studio's own Razorpay, and the family tracking page stay free on
every plan (never a gate). Own domain is Pro-only, priced when it's built.

### Trial: yes, on a real wedding

- **30 days of Studio, no card**, with **1 Find Me event**, so the studio runs one real wedding end to end.
- At the end it **drops to Free, never locks out**: bookings stay, galleries keep 30 days, nothing is deleted.
- Trials started in the season (Nov–Feb) can be extended 15 days by the studio once, because a wedding's photos
  arrive weeks after the shoot.
- Why: "let me try it on one real wedding" was the panel's most repeated wish. A free fallback removes the fear of
  losing data, which is what keeps studios on WhatsApp and Sheets.

### The opening offer (first 100 paying studios, ends 31 March 2027)

- **Founding price lock:** the price they pay now is kept for 2 years. No discount, no "was ₹X".
- **Free setup and migration** (worth ₹2,999) during March–May.
- **+10 Find Me events** on any paid plan.
- The CFO run shows a bonus (cost about ₹350 for the events) protects the margin better than a ₹1,000 discount
  (which costs ₹83 a month for every founding studio, forever).

### What to test with real buyers

1. **Solo ₹2,999 vs ₹3,499** and **Studio ₹7,999 vs ₹9,999**: two pricing pages, shown to half of 40–60 studios
   from photographer WhatsApp groups each, with a ₹999 refundable deposit to reserve a founding spot.
2. **Find Me single ₹149 vs ₹199**: on the in-app buy screen once 20 studios are paying.
3. **Measure:** deposits and Free → paid conversion within 60 days. Not "sounds good".

### The panel's price objections, word for word (for marketing)

1. "If I ever pay for software, Camtom gives me selection, face search, quotes and GST bills for ₹3,499, so ₹9,999
   plus GST is almost three times that for the same list." (P007)
2. "Ten thousand plus GST to move everything over for booking and quotation features I manage fine on WhatsApp
   and Sheets is not worth the switch." (P002)
3. "Paying ₹10,000 plus GST up front in one go, when my money comes in only during the season, is hard to
   justify." (P005)

Run 3 answers them with: Solo below Camtom, a free plan and done-for-you setup, and half-yearly billing.

*Simulated buyers and estimated costs. Confirm with deposits and the first live weddings before fixing prices.*

## The offer

Built with the Offers lens (a summary of a published offer framework, not anyone's own words). Run 2's offer is in
`history/run-2026-11-29/offer.md`. What changed: a Free plan and a Solo plan below Camtom (`pricing.md`), costs a
third of run 2's (`infra.md`, `cfo.md`), and Wedza's free-plan-plus-add-ons model as the new comparison.

### The problem list, in the buyer's words

Sources: the panel (`panel/results.md`), competitor reviews (`competitors.md`), the board, and run 3's research.

**Before buying**
1. "Camtom gives me the same list for ₹3,499." (P007)
2. "WhatsApp, Sheets and Drive cost me nothing today." (P005, P007)
3. "Paying ₹10,000 in one go when money only comes in the season." (P005)
4. "I'm not moving my team in the middle of the season." (P006, P018)
5. "Moving my old weddings and Drive links over is work I don't have time for." (P002, P008)
6. "Nobody in my WhatsApp groups uses it." (P004, P014): **habit is the top pass reason, 10 of 18**
7. "Will Drive upload and WhatsApp actually work on a wedding day?" (board risk 1)
8. "Is scanning guests' faces legal and safe?" (customer.json)
9. "My CA wants invoices in a form he can file from." (P001)
10. "Another app my freelancers must learn." (customer.json)
11. "Wedza has a free plan. Why pay at all to try?" (run 3, wedza.in/pricing)
12. "Face search is extra everywhere. How much will it really cost me per wedding?" (run 3)

**During use**

13. "Setting up packages, crew and the first quotation takes an evening I don't have."
14. "Families still send photo numbers on WhatsApp instead of using the link."
15. "The family doesn't finish selection, so my team chases them." (P001)
16. "Guest links or OTPs don't open." (competitor complaint #2, ~13 reviews)
17. "Guests are forced to install an app, follow on Instagram or pay." (competitor complaint #3, ~8 reviews)
18. "Wrong face matches embarrass me in front of the client." (competitor complaint #4)
19. "The app is slow or down when 300 guests open the gallery at the reception." (run 3, `infra.md`)

**After**

20. "If it breaks during peak season, who do I call?"
21. "What happens to my data if I stop paying?"
22. "Will the price jump next year?"
23. "Drive fills up, or the daily quota stops uploads."

### Solutions, scored

Value to the buyer 1–5; cost to deliver 1–5 (1 = cheap), costs from `cfo.md` and `pricing.md`.

| # | Solution | Answers | Value | Cost | Keep |
|---|---|---|---:|---:|---|
| A | **Free plan + 30-day Studio trial on one real wedding, no card, then drop to Free** (never lock out) | 2, 6, 7, 11, 21 | 5 | 1 (a 2-wedding free studio costs about ₹50 a year) | ✅ core |
| B | **Solo at ₹2,999**, below Camtom, capped at 15 weddings | 1, 2 | 4 | 1 (₹204 a month contribution) | ✅ core ladder |
| C | **Done-for-you setup**: packages, crew, next 10 bookings within 2 working days | 5, 13 | 5 | 3 (about 2 h founder time) | ✅ bonus (founding + Pro; ₹2,999 otherwise) |
| D | **Start on your next booking**; live weddings stay put; switch window March–May | 4, 5 | 4 | 1 | ✅ in core copy |
| E | **Half-yearly payments** at the same yearly total | 3 | 4 | 1 (one extra Razorpay fee) | ✅ |
| F | **CA-ready GST register** (built) | 9 | 4 | 1 | ✅ in core copy |
| G | **Guest promise**: no app, no follow, no payment, no forced selfie, selfie deleted, one-page DPDP note for families | 8, 16, 17 | 4 | 1 (built) | ✅ in core copy |
| H | **Founder WhatsApp helpline through the first season** | 7, 20 | 4 | 3 (time) | ✅ bonus, founding studios only |
| I | **Selection-finished guarantee** (below) | 7, 15 | 5 | 2 (₹944 expected a studio, below) | ✅ guarantee |
| J | **Your data stays yours**: originals in your Drive, export everything, Free plan keeps bookings | 21 | 4 | 1 (built) | ✅ in core copy |
| K | **Founding price lock for 2 years** | 22 | 3 | 2 (lost upside) | ✅ founding offer |
| L | **+10 Find Me events** for founding studios | 12 | 4 | 2 (about ₹350) | ✅ bonus |
| M | **Studio referral: both studios get 10 Find Me events** | 6 | 4 | 2 (about ₹350 each) | ✅ from studio #10, once there are real users to refer |
| N | **"Season-safe" promise**: 99.9% uptime target, status page, galleries served from the CDN | 19, 20 | 4 | 2 (`infra.md` Stage B) | ✅ in core copy, no SLA refund until Stage B is live |
| O | **Find Me price shown up front** in the plan table: ₹149 an event or ₹83 in packs, gallery included | 12 | 3 | 1 | ✅ |
| P | Price-match Camtom at ₹3,499 for Studio | 1 | 3 | 5 (₹425 → ₹175 contribution, break-even 110) | ❌ cut; Solo answers price-first buyers |
| Q | Free migration of all past galleries | 5 | 3 | 4 (bytes, time) | ❌ cut; D covers it |
| R | Wrong-match review before guests see it | 18 | 3 | 3 | ⏸ product backlog |

### The stack

**Name: "First Wedding Free" founding offer**, for the first 100 paying studios, until 31 March 2027.

- **Core: "Your next wedding, booking to Drive, in one place, and nothing for guests to install."**
  - The quotation the family accepts online, with instalments and "I've paid".
  - Every function and crew member on one calendar with clash warnings.
  - The family picks the album on their phones; picks land sorted in your Google Drive for the designer.
  - Guests find their photos with no app, no follow and no forced selfie.
  - **Start free.** Run one real wedding on Studio for 30 days; after that you keep the Free plan, never locked out.
- **Bonus 1, done-for-you setup in 2 working days** (kills "it's work to switch").
- **Bonus 2, 10 Find Me events** (kills "AI will cost me extra per wedding").
- **Bonus 3, a founder on WhatsApp through your first season**, 9 am–10 pm IST, October–February (kills "who do I
  call on a wedding day").
- **Payment:** Solo ₹2,999, Studio ₹7,999 or Pro ₹24,999 a year + GST, yearly or two halves, and the price is
  **locked for 2 years**. No discount and no "was" price.
- **Guarantee, "Selection finished or your first year back":** if your first paid wedding's family can't finish
  selection on their phones, or the picks don't land in your Drive, and we can't fix it within 48 hours, we refund
  the year. Claim within 60 days of paying.
- **Urgency, all of it true:** 100 founding places, because the founder does the setup and the helpline personally;
  closes 31 March 2027, the start of the off-season when studios switch tools. No countdown timers.

### What it costs (per founding Studio-plan studio, year 1)

| Item | Cost | Source |
|---|---:|---|
| Contribution before the offer | ₹6,108 (₹509 × 12) | `cfo.md` |
| 10 Find Me events | about ₹350 | `infra.md` (₹35 extra a Find Me wedding) |
| Second payment fee if split | about ₹94 (2% of ₹4,720) | Razorpay standard rate |
| Guarantee at a 10% claim rate | about ₹944 (10% × ₹9,439 incl. GST) | assumption: 10% claim rate |
| Setup and helpline | about 5 h founder time | not cash |
| **Contribution after the offer** | **about ₹4,720 a year (₹393 a month, 59%)** | hand calculation from the rows above |

Still above the board's ₹300-a-month bar. For Solo the same stack leaves about ₹1,500 a year, so Solo founding
studios get the Find Me events and setup, but the guarantee covers the price paid (₹3,539 incl. GST), not more.

### Value equation (1–10; for time and effort, higher means less of it)

| Element | Run 2 | Run 3 | What moved it |
|---|---:|---:|---|
| Dream outcome | 8 | 8 | Unchanged: "booking to Drive in one place" |
| Perceived likelihood | 7 | 8 | Free plan after the trial (nothing to lose), season-safe promise, guarantee |
| Time to result | 7 | 7 | Done-for-you setup in 2 days |
| Effort and sacrifice | 7 | 8 | Free plan means no payment to start; Solo below Camtom; half-yearly payments |

### Re-test

**Not run in this pass.** The panel re-test (`/founder-consumer --quick`, seed 715768) launches 20 simulated
buyers. Run 2 already showed better offers stopped moving the panel (15% → 15%); habit and peer proof, not price,
block buyers. Run 3's new answers to habit are the Free plan and the studio referral, which only work with real
studios. **Real test instead:** the deposit test in `pricing.md` and Free → paid conversion within 60 days.

## The numbers

**The tool prints "$", but every figure here is rupees (₹).** Revenue is before 18% GST, which is added on top.
Not financial, tax or legal advice: a CA should check the company structure, GST and founder pay before money moves.

**What changed since 29 Nov:** the infra plan (`infra.md`) cuts the cost of a wedding from about ₹60 to ₹25
(selection only) and from ₹175 to about ₹60 (with Find Me and WhatsApp). Per-studio costs stop being the problem;
**fixed costs and how fast studios arrive decide everything now.**

**The margin** (Studio plan ₹7,999 a year = ₹667 a month):
- Each studio-month leaves **₹509 (76%)** after its own costs. On 29 Nov it was ₹177 (30%) at ₹6,999.
- Lean plan (below): break-even **19 paying studios**, profit margin **62%** at 100 studios.
- Year 1: **₹94,508 operating profit** on ₹2.75 lakh revenue. The ₹55,500 startup is earned back in **month 11**.

**The line to watch: fixed spend before the studios arrive.**
- With Stage B hosting (₹7,000) and ₹10,000 a month of ads from month 1 (`numbers-full-cost.json`):
  break-even **38 studios**, year 1 **-₹19,492**, cash needed **₹1.32 lakh**.
- With Stage A hosting until about 30 studios and ₹5,000 a month of ads (this file):
  break-even **19**, year 1 **+₹94,508**, cash needed **₹76,594**.
- Same product and price; the only difference is when you spend. **Move to Stage B only when 30 studios pay**,
  and grow ad spend only when an ad channel shows a cost per paying studio under ₹2,000.

**Price sensitivity** (full-cost file, tool what-ifs):
| Studio price a year | Contribution a month | Break-even |
|---:|---:|---:|
| ₹7,999 (₹667) | ₹509 | 38 |
| ₹6,999 (₹583) | ₹425 | 45 |
| ₹6,000 (₹500) | ₹342 | 56 |
| ₹4,000 (₹333) at Studio-level use | ₹175 | 110 |
A cheap plan only works with caps: at Studio-level use, ₹4,000 a year needs 110 studios to break even.

**Cash:** about **₹77,000** before it pays for itself on the lean plan, with **no founder salary** (none was stated,
so every profit figure is optimistic).

**Three ways to improve the margin (tool runs):**
1. **Delay fixed spend** (above): year 1 from -₹19,492 to +₹94,508, break-even 38 → 19.
2. **Hold the Studio price at ₹7,999, not ₹6,999:** contribution ₹425 → ₹509 a month (+20%), break-even 45 → 38
   (full-cost file). Use a founding *bonus* (free setup, extra Find Me events) instead of a founding discount.
3. **Find Me packs and add-ons above the allowance:** each extra Find Me event sold at ₹100–149 costs about ₹35–60,
   so every 10 events sold a month adds about ₹650–900 contribution (hand calculation from `infra.md` costs).
   Add-on revenue is not in the tool run, so the year 1 figure is conservative on that side.

**Board conditions** (`board.md`): the ₹300-a-month contribution the board asked for is now met (₹509), *if* the
infra fixes land and the first live wedding confirms the cost. The proof-on-real-weddings condition is not met yet.

---

## Unit economics: Studio Slate (Studio plan ₹7,999/yr = ₹667/month list; one 'day' = one month, volume = paying studios that month). Costs after the infra.md fixes. LEAN: Stage A hosting until 30 studios (avg ₹2,500 yr 1), marketing ₹5,000/month

Every number below comes from the input file. Nothing is looked up or guessed.

### One studio-month

| line | per studio-month |
| --- | ---: |
| Price | $667.00 |
| Selection-only weddings (1.67/month x ₹25, infra.md est.) | -$42.00 |
| Find Me weddings incl. WhatsApp (1.67/month x ₹60, infra.md est.) | -$100.00 |
| Razorpay fee (2% of ₹787 incl. GST) | -$16.00 |
| **Contribution** (what each studio-month leaves to pay the fixed costs) | **$509.00** (76%) |

### The margin that matters

Fixed costs: $9,600 a month (Hosting: Stage A (₹500) to month 6, Stage B after (yr-1 average, est.) $2,500, Domain, email sending, misc SaaS (estimate) $600, Accountant / GST filing (estimate) $1,500, Marketing (founder-led WhatsApp groups + ₹5k ads, estimate) $5,000, Founder salary (not stated, left at 0) $0).

- **Break-even: 19 studio-months a day.** Below that you lose money every month.
- **Profit margin at your plan** (100 a day): **62%** of every sale, after every cost.
- Capacity: 300 a day.

### Year 1, month by month

| month | studio-months a day | revenue | profit | cumulative (after $55,500 startup) |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 3 | $2,001 | -$8,073 | -$63,573 |
| 2 | 6 | $4,002 | -$6,546 | -$70,119 |
| 3 | 10 | $6,670 | -$4,510 | -$74,629 |
| 4 | 15 | $10,005 | -$1,965 | -$76,594 |
| 5 | 20 | $13,340 | $580 | -$76,014 |
| 6 | 26 | $17,342 | $3,634 | -$72,380 |
| 7 | 32 | $21,344 | $6,688 | -$65,692 |
| 8 | 40 | $26,680 | $10,760 | -$54,932 |
| 9 | 50 | $33,350 | $15,850 | -$39,082 |
| 10 | 60 | $40,020 | $20,940 | -$18,142 |
| 11 | 70 | $46,690 | $26,030 | $7,888 |
| 12 | 80 | $53,360 | $31,120 | $39,008 |

- **Year 1 operating profit: $94,508** on $274,804 of revenue.
- After the $55,500 startup spend: $39,008.
- Startup money earned back: month 11.
- Cash you need before it pays for itself: **$76,594**.

### What if

| scenario | margin at plan | break-even a day | year 1 profit |
| --- | ---: | ---: | ---: |
| Base plan | 62% | 19 | $94,508 |
| Price -10% | 58% | 22 | $67,028 |
| Volume -20% | 58% | 19 | $52,566 |
| Unit costs +15% | 58% | 20 | $84,744 |

No red flags in these numbers. They are only as good as the inputs: check every cost against a real quote.

## Marketing

Sources: `panel/results.md` (20 simulated buyers), `competitors.md`, `offer.md`, `pricing.md`, `cfo.md`,
`infra.md`. All amounts in ₹ before GST. Run 2's plan is in `history/run-2026-11-29/marketing.md`.

**What changed in run 3:** there is now a Free plan and a Solo plan below Camtom, so the job is no longer "convince
someone to pay ₹7k". It is two jobs: **get studios onto Free or a trial at almost no cost**, then **turn one real
wedding into a paid plan**. Ad money goes to the second job only, once it is working.

**Launch day (L): Monday 1 March 2027**, the end of peak season, when studios plan their off-season switch. The
founding offer closes 31 March 2027 (L+30). Free sign-ups open earlier, in January, for studios that want to try
it on a late-season wedding.

### Who first

Panel buy rates are thin (2–3 buyers), so treat this as a starting guess:
- **early adopters**, 2 of 2 bought;
- **solo, two-person and small studios**, 12% each, who buy for "selection chaos" and "looking professional"
  (P003, P009);
- established studios, 0 of 4: blocked by timing and habit, not price. They come later, through Pro with setup
  done for them, after peers vouch.

**First audience:** small and solo studios (15–60 weddings a year) whose owner wants to look professional to
families and is tired of WhatsApp photo-number selection. Habit was the top pass reason (10 of 18), so **peers**
are the channel and **a free real wedding** is the message.

### Positioning

**A (recommended).** For small wedding studios who say "families picking photo numbers on WhatsApp is chaos
every season", Studio Slate is the studio app that takes a wedding from the accepted quotation to the family's
picks sorted in your own Google Drive, free to start, unlike gallery apps that make your guests install, follow
or pay.
- *Evidence:* both run-2 buyers named selection chaos and looking professional (P003, P009); the competitor
  review gap (forced apps, follows, payments, ~55 reviews).

**B.** For studios paying Wedza or Camtom piece by piece, Studio Slate is the whole studio (bookings, GST, album
selection, guest face search) in one plan, with face search priced up front.
- *Weakness:* it invites a price comparison head-on. Use it only in the comparison carousel (hook 8).

**C.** For studios whose families complain about links and apps, Studio Slate is the album app your clients
won't complain about.
- *Weakness:* sells the guest side; the payer is the owner. Use as proof, not as the headline.

Use A.

### Channels (pick three)

| Channel | Why it fits | Cost | Worked if |
|---|---|---|---|
| **1. Photographer WhatsApp groups and city associations** | Studios share tools there; habit and "nobody I know uses it" are the top blocks | ₹0 + founder time | ≥ 30 Free or trial sign-ups from 10 groups in 2 weeks |
| **2. Founder's Instagram Reels**: 20–30 s screen recordings of a real flow on demo data | Studios live on Instagram; showing beats claiming | ₹0 organic; small boosts | ≥ 2% profile-link clicks; ≥ 10 sign-ups per ₹1,000 boosted |
| **3. Direct outreach to 150 studios in one city cluster** (one tier-2 city + its metro), each offered done-for-you setup | Personal offer beats ads at this size; builds the first local peer group | ₹0 + time | ≥ 15% reply, ≥ 5% start a trial |
| **Built-in loop: "Made with Studio Slate" on Free and Solo galleries and quotes** | Every family and guest of a Free studio sees it; other studios shoot the same weddings | ₹0 | Track sign-ups from the footer link |
| **Referral from studio #10**: both studios get 10 Find Me events (cost about ₹350 each) | Turns early users into the peer proof the panel asked for | about ₹700 a referral | ≥ 1 referral per 5 paying studios |

**Not doing:**
- **Google Ads:** studios don't search for "studio software"; clicks would eat the whole budget.
- **Paid influencers:** no proof yet; must be disclosed; costs more than a studio is worth in year 1.
- **Wedding expos:** expensive and held in season.
- **Couple marketplaces (WedMeGood etc.):** they reach couples, not studios.

### The most we can pay to win a studio

- **Studio plan:** contribution after the founding offer is about ₹4,720 in year 1 (`offer.md`). Each studio buys
  one plan (panel average 1.0 purchase). Keep half as margin → **cap ₹2,000 paid spend per Studio-plan studio.**
- **Solo plan:** ₹204 a month × 12 = ₹2,448 in year 1, about ₹1,500 after the founding bonus → **cap ₹700.**
- **Free sign-up:** worth only its chance of paying. At 15% Free → paid and a Solo/Studio mix, a Free sign-up is
  worth about ₹300 → **cap ₹150 per sign-up**, which is why paid ads target trials, not Free.
- Add-on buys (Find Me packs at ₹999–2,499) raise these once real usage data exists.

### Budget: ₹5,000 a month (lean, `numbers.json`); ₹10,000 in the full-cost case

| Item | Launch month ₹ | Why |
|---|---:|---|
| Boost the 2–3 best Reels (from L-3, Instagram, photographers in the city cluster) | 3,000 | Only Reels already working organically |
| Demo content: staged demo data, or a real family and studio with written consent (never guest photos without consent) | 1,000 | The Reels need a real-looking flow |
| Association or group sponsorship, if a group allows posts only that way (disclosed) | 1,000 | Access to channel 1 |

Year 1 on the lean case is ₹60,000 of marketing. Spend more only when the weekly numbers below say a channel works.

### Ten hooks

1. **Reel opening line:** "Your family just sent 'photo 214, 389, 1042' on WhatsApp. Again." *(Buyer reason: selection chaos)*
2. **Ad headline:** "The album picks land in your Google Drive, sorted. Your designer starts the same day." *(P003)*
3. **Reel:** "Don't switch mid-season. Start free on your next booking." *(Timing, P006, P018)*
4. **Group post:** "We'll set up your packages and next 10 bookings for you. Send the sheet." *(Switching effort, P002/P008)*
5. **Ad headline:** "Run one real wedding free for 30 days. After that, keep the Free plan. Nothing is locked." *(Free tools, P005/P007; Wedza's free plan)*
6. **Reel:** "Quotation sent at 9 pm. Accepted by the family at 9:20. No PDF on WhatsApp." *(Looking professional, P009)*
7. **Ad headline:** "Guests find their photos without installing an app, following anyone or paying." *(Competitor complaints #1, #3)*
8. **Carousel:** "Camtom, Wedza or Studio Slate: what a 40-wedding studio pays for bookings, GST, selection and face search."
   Facts only, linked, checked on the day; Solo ₹2,999 is shown honestly as the plan cheaper than Camtom. *(P007)*
9. **Group post:** "Pay in two halves. Solo from ₹2,999 a year, for the studio, not per person." *(Seasonal cash, P005)*
10. **Reel:** "Your CA wants the GST register? One button, every quarter." *(The CA objection, P001)*

All demo footage uses staged demo data. Panel quotes are research and never appear as customer quotes. Claims stay
to what is built and tested; "season-safe" is said only once `infra.md` Stage B is live.

### 30-day calendar (L-14 to L+16)

| Date | Channel | What goes out |
|---|---|---|
| Mon 15 Feb (L-14) | Outreach | Build the 150-studio list for one city cluster (Instagram handles, group members) |
| Tue 16 Feb | Instagram | Reel: hook 1 (selection chaos) |
| Wed 17 Feb | Groups | Intro post in 3 groups: who the founder is, what was built, "looking for 10 studios to try one real wedding free" |
| Thu 18 Feb | Instagram | Reel: hook 6 (quotation accepted at 9:20) |
| Fri 19 Feb | Outreach | First 25 personal messages offering setup (hook 4) |
| Sat 20 Feb | Instagram | Behind the scenes: how the family picks on a phone (demo data) |
| Mon 22 Feb (L-7) | Groups | Post in 4 more groups: hook 3 |
| Tue 23 Feb | Instagram | Reel: hook 2 (picks land in Drive) |
| Wed 24 Feb | Outreach | Next 25 messages; follow up the first 25 |
| Thu 25 Feb | Instagram | Carousel: hook 8 (comparison, facts checked that day) |
| Fri 26 Feb (L-3) | Instagram | Boost the best Reel so far (₹1,000) |
| Sat 27 Feb | Groups | Post: hook 7 (guest promise) with the one-page DPDP note for families |
| **Mon 1 Mar (L)** | All | **Launch:** plans and founding offer live (100 places, ends 31 March). Reel: hook 5. Group posts in all 10 groups. |
| Tue 2 Mar | Outreach | Next 50 messages: founding offer + setup |
| Wed 3 Mar | Instagram | Reel: hook 10 (GST register) |
| Thu 4 Mar | Groups | Reply thread: answer every question in the groups personally |
| Fri 5 Mar (L+4) | Instagram | Boost the second-best Reel (₹1,000) |
| Sat 6 Mar | Instagram | Behind the scenes: setting up a studio's packages from its sheet (with consent) |
| Mon 8 Mar (L+7) | All | Week 1 numbers review (below); cut what isn't working |
| Tue 9 Mar | Groups | Hook 9 (two halves, Solo price) |
| Wed 10 Mar | Instagram | Reel: hook 3 again, new footage |
| Thu 11 Mar | Outreach | Last 50 messages; follow ups |
| Fri 12 Mar | Instagram | Founder story: why Drive originals and no guest app |
| Mon 15 Mar (L+14) | All | Week 2 review. Real count of founding places left, posted only if true |
| Tue 16 Mar (L+15) | Instagram | Boost the best launch Reel (₹1,000); a first studio's story only with its written OK |
| Wed 17 Mar (L+16) | Groups | "Two weeks left for the founding offer" (true: it ends 31 March) |

**When there is nothing new:** behind the scenes of a setup, a 20-second "how to" on one feature, the founder
answering a group question on camera, a family's selection finishing (consented or demo).

### Three numbers to watch weekly

| Number | Target | Change something if |
|---|---|---|
| Free + trial sign-ups a week | ≥ 15 | Below 8 for 2 weeks: change the hook and the groups |
| Trials that finish one wedding's selection | ≥ 50% | Below 30%: it's onboarding, not marketing; the founder does more setups |
| Trial or Free → paid within 60 days | ≥ 15% | Below 8%: re-test Solo ₹2,999 vs ₹3,499 and the trial's Find Me allowance |

*Simulated buyers and estimated costs. Not legal advice: check ad and guarantee wording against Indian
consumer-protection rules before the launch.*

## Brand

**Already decided:**
- The name **Studio Slate** (final, 12 Nov 2026).
- The app identity **Oxblood Editorial Luxury** (`docs/design/DESIGN_SYSTEM.md`).
- The marketing tagline **"Book. Capture. Deliver."**

This file checks those choices against the positioning in `marketing.md` and doesn't reopen them. Name candidates are listed only as a fallback in case the trademark or domain checks fail.

**The brief:**
- *Positioning (marketing, option A):* the studio app that takes a wedding from the accepted quotation to the family's picks sorted in your own Google Drive.
- *Audience:* small and solo studios whose owners like looking professional to families.
- *Why the panel's buyers bought:* "makes us look far more professional", "look a lot bigger than it is", and the end of WhatsApp selection chaos.

### Run 3 (13 Dec 2026): naming the plans and add-ons

The name, look and tagline are unchanged. Run 3 adds a price ladder (`pricing.md`), so the brand needs words for it:

- **Plan names: Free, Solo, Studio, Pro.** These are plain words for the size of the studio, never jewellery or
  metal tiers (Gold, Platinum), which sound like upsells. "Studio" is the recommended plan, and its name matches
  the brand.
- **The guest face search is "Find Me" everywhere** (on the pricing page, in packs and in the app). Packs are "Find Me
  10" and "Find Me 30", never "AI credits".
- **Footer on the Free and Solo plans:** "Made with Studio Slate". It is small, oxblood on ivory, and links to the
  sign-up page. It never covers a photo and never appears on a family's Drive folder.
- **The founding offer's name:** "First Wedding Free". No "Diwali sale" or "limited time" language.
- **Pricing page voice:** calm and specific. Write "₹7,999 a year + GST, for the whole studio", not "Only ₹22 a
  day!!". Show the price, the limits and what extra Find Me costs on one screen. No "was" prices and no countdowns.
- **Reliability is part of the promise** ("Season-safe", `infra.md`). Say it only once Stage B is live, and
  show a public status page instead of claiming "99.9%".

### The name

**Keep Studio Slate.**
- It's descriptive: a studio's slate is its schedule of shoots, and the clapperboard slate is what camera crews know.
- It's easy to say in Hindi and English, and it's two plain words on a QR poster.
- None of the 10 competitors in `competitors.md` uses a similar name: Camtom, PixaConnect, Studionity, FotoOwl, Kwikpic, Candids, Fyond, Studio Ninja, Pixieset, HoneyBook.
- **Risk:** "Studio" is generic, and two-word "Studio X" names are crowded (Studio Ninja is a direct competitor). "Slate" is a common word in software. So the trademark is likely to be a combined mark (the word plus the logo), not a strong word mark.

**Fallback candidates** (use only if the checks below fail):

| Name | Style | Says | Risk |
|---|---|---|---|
| Studio Slate | Descriptive | The studio's schedule, with film-set cues | Generic "studio"; "Slate" used widely |
| Mandap | Place / cultural | The wedding venue | Widely used by wedding vendors |
| Pheras | Cultural | The seven rounds | Too ritual-specific; a regional fit |
| Albumly | Invented | Albums, easily | Sounds like a gallery app (the board's trap) |
| Shaadi Desk | Descriptive | A desk for weddings | "Shaadi" brand confusion (Shaadi.com) |
| Kalash | Evocative | Auspicious start | Common in jewellery and other brands |
| Picklist | Descriptive | The album pick | Generic |
| Varmala | Cultural | The garland exchange | Hard for non-Hindi speakers to spell |
| Reelbook | Invented | Reels plus a booking book | Reel = Instagram confusion |
| Ninefold | Evocative | Many functions folded into one | Says little about photography |

**Checks the founder must finish** (public searches only; a trademark attorney confirms; nothing is protected until it's filed):
- **Trademark (India):** search the IP India public register (ipindiaonline.gov.in/eregister, then "Trade Mark" and "Public Search"), wordmark "STUDIO SLATE" and "SLATE".
  - **Classes:** **9** (downloadable software), **42** (SaaS and software as a service) and **35** (business management services).
  - Filing as an individual or startup costs ₹4,500 per class (in `cfo.md` for one class; budget ₹13,500 for three).
  - **Later, if the US pilot goes ahead:** USPTO search (tmsearch.uspto.gov), the same classes 9 and 42.
- **Domain:** check `studioslate.com`, `studioslate.in` and `studioslate.app` at any registrar's search box. If the .com is taken, prefer `.in` for an India-first business, or `getstudioslate.com`.
- **Handles:** Instagram, YouTube and X for `@studioslate`, `@studioslate.in` and `@studioslateapp`. Instagram matters most (marketing channel 2).
- **Confusion:** nothing close among the competitors. Also search "Slate" in class 42 for existing software brands before filing.

### Promise and voice

**The promise:** *"Every wedding, from accepted quote to sorted picks in your Drive, without a single WhatsApp photo number."*

**Tagline options:**
1. **Book. Capture. Deliver.** *(current; keep it for the website)*
2. From quote to album, in one place.
3. The family picks. Your Drive sorts.

**Voice:**

| Adjective | Do | Don't |
|---|---|---|
| **Calm** | "The picks are in your Drive." | "🔥 Supercharge your workflow!!" |
| **Exact** | "Up to 5 reminders over 3 weeks." | "Smart automated follow-ups" |
| **Respectful** (of families, guests and the studio's craft) | "Guests see a consent screen first." | "Grab every guest's face data" |

**Before and after (a line from `pitch-v1.md`):**
- *Before:* "Upload once: the originals are saved to your own Google Drive. The family picks the album on their phones (Selected, Important or Remove, within your pick limit, with a few WhatsApp reminders), and their picks land in Drive folders for the album designer."
- *After:* "Upload once. The family picks on their phones, and the picks are in your Drive, sorted for your designer."

### The look (already built; this is the brief it meets)

| Colour | Hex | Job | Contrast |
|---|---|---|---|
| Oxblood | #351019 | Structure: sidebar, primary buttons, marketing bands | Ivory text on it ≈ 15:1 ✅ |
| Warm ivory | #f7f4ee | Pages and workspace | Espresso #292421 text on it 14:1 ✅ |
| Champagne | #b69a70 | Accent on oxblood only | 6.3:1 on oxblood ✅. **Never text on ivory** (2.4:1 ❌); use #7a6238 there (5.3:1 ✅) |

- **Type:**
  - **Cormorant Garamond** for titles, at 20px and up.
  - **Inter** for everything operational.
  - Both are SIL Open Font License, free from Google Fonts.
- **Logo brief:**
  - **What it must say:** a studio's working tool, calm and premium. A slate or clapperboard cue is allowed. No camera-lens clichés and no wedding-ring clichés.
  - **Where it must work:**
    - a 32px favicon and app icon (a single letterform or mark, oxblood on ivory or ivory on oxblood);
    - the QR poster at a venue, printed A4 and read from 2 m;
    - the watermark on gallery photos, small and one colour.
  - **Avoid:** gradients, multi-colour marks, anything resembling a competitor's mark.
  - If wanted, I can draft SVG concepts. They'd be concepts, not a finished logo, and a designer should finish the mark.
- **The first five touchpoints:**
  1. **Homepage:** the hero says the promise, and the founding offer (until 31 March 2027) sits right under it.
  2. **First quotation the family sees:** the studio's name and logo first, with Studio Slate only as a small footer. The studio is the hero to its clients.
  3. **The confirmation after paying:** "You're founding studio #N. Send your package sheet on WhatsApp to <number> and we'll set it up within 2 working days."
  4. **First Instagram post:** hook 1 from `marketing.md`, on staged demo data.
  5. **The reply to the first complaint:** the same day, in the same calm voice. Say what went wrong, what was fixed, and whether the guarantee applies. No apologising in circles, no blame on the family.

Not legal advice on trademarks.

### Second run (29 Nov 2026)

**No change to the name or the look.**
- The promise is now sharper (`marketing.md`): the families-and-guests line. Use it in place of the earlier promise.
- **Tagline:** keep "Book. Capture. Deliver." on the site. Option 3, "The family picks. Your Drive sorts.", fits the new promise best in ads.

## Operations

This assumes a solo founder, with no team stated, running the beta on one Oracle Always Free server (ADR 0014). It covers the founding batch of up to 50 studios. 👁 marks a step a customer (studio, family or guest) sees.

### The daily cycle (wedding season)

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

### Suppliers (every input in `numbers.json`)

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

### People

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

### Routines (SOPs)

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

### Tools

| Job | Tool | Price |
|---|---|---|
| Payments | Razorpay Subscriptions | about 2% a transaction |
| Bookkeeping and GST invoices *(of Studio Slate's own sales)* | Studio Slate's own invoices, or Zoho Books Free / Vyapar | Free tier, or see the vendor's page |
| Helpline | WhatsApp Business app (founder's phone) | ₹0 |
| Uptime alert | UptimeRobot free tier | ₹0 |
| Tracking numbers | One Google Sheet | ₹0 |

**Product decision (board condition):** hide **Tasks, Leads and Expenses** in the navigation for founding studios until one of them asks. That keeps the first 15 minutes on booking → quotation → selection → Drive. It's a UI flag, not a deletion, and needs the owner's go-ahead to change the app.

### Licences, registrations and compliance (India)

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

### Risk register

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

### Second run (29 Nov 2026): new risks found in the code

Add these to the risk register (details in `product-audit.md` and `product-roadmap.md`).

| # | Risk | How likely | How bad | Plan |
|---:|---|---|---|---|
| 11 | Reminders count as sent when WhatsApp is off, so families get none | **Certain until fixed** | High (the guarantee trigger) | Roadmap item 1 |
| 12 | Drive pauses and failures aren't shown to the studio | High | High | Roadmap item 2 |
| 13 | DB row locks held during Drive uploads and face analysis exhaust connections on the single server | Medium | High | Roadmap items 3 and 4 |
| 14 | Originals pile up in R2 staging when a studio never connects Drive | Medium | Medium (cost) | A reminder on day 3 and a cleanup rule |

**The morning check (routine 1) needs the founder ops view** (roadmap item 6). Until it exists, check logs by hand.

## Launch plan

- **Today:** Saturday 28 November 2026.
- **Proposed public launch:** **Monday 1 March 2027**, at the end of peak season, at the start of the off-season switching window.
- **The founding offer closes 31 March 2027.**
- Owner abbreviations: **F** = founder, **CA** = chartered accountant, **L** = lawyer.

### Step 1: test before spending

The business is a subscription, so the test is a **founding-studio pre-sale plus a live beta**. It runs before the ₹55,500 startup spend in `numbers.json`: only the registration and the trademark are spent first.

**Test A: live beta.**
- 3–10 studios run **one real wedding each** on the beta server, free, with live Drive, WhatsApp, face search and Razorpay in test mode.
- It runs **7 December 2026 to 31 January 2027**.
- **Success line:** at least **3 studios** finish a family selection exported to Drive with **no manual fixes by the founder**. Record the days to finish selection, the time saved, and the measured face AI cost per wedding.

**Test B: pre-sale.**
- A ₹999 refundable deposit reserves a founding place (₹6,999 a year, set up for you, first-wedding guarantee).
- It's offered by DM to 100 studios in the beachhead cities (`marketing.md`).
- It runs **4 January to 31 January 2027**.
- **Success line:** **10 deposits from 100 studios contacted (10%)**.
  - That's half the panel's 20% buy rate, because the panel is an upper bound.
  - **If deposits come in below 5**, trust the real buyers, and go back to `/founder-offer` or `/founder-pricing` before launch.
  - Never keep a deposit someone asks back.

### Step 2: the countdown

★ = critical path (the launch date moves if it slips).

| Week of | Legal and money | Build and ops | Brand and marketing | Owner, deadline |
|---|---|---|---|---|
| 30 Nov | ★ Choose an entity with a CA; start the registration | ★ Provision Oracle server; deploy beta; restore-test a backup | Check the name: trademark, domain, handles (`brand.md`) | F, CA, by 4 Dec |
| 7 Dec | Udyam registration; open a business bank account | ★ Live Google OAuth (`drive.file`) verification submitted; WhatsApp Business verification; MSG91 DLT | Recruit 3–10 beta studios from your network and groups | F, by 11 Dec |
| 14 Dec | ★ Apply for GST registration | Beta studio 1 goes live; first-wedding watch (ops routine 3) | File the trademark in classes 9, 42 and 35 | F, CA, by 18 Dec |
| 21 Dec | | Fix what beta studio 1 hit; studios 2–3 go live | Record staged demo footage | F, by 24 Dec |
| 28 Dec | ★ Razorpay KYC with the entity and bank account | ★ Measure face AI cost per wedding; update `numbers.json` and re-run CFO | | F, by 31 Dec |
| 4 Jan | Privacy notice, terms and refund policy drafted (DPDP, guarantee wording) | Hide Tasks, Leads and Expenses for founding studios (owner decision) | ★ Pre-sale DMs start (Test B) | F, L, by 8 Jan |
| 11 Jan | Lawyer reviews terms and privacy | CA-ready GST register export built (offer bonus 2) | Instagram account set up; 2 behind-the-scenes posts | F, L, by 15 Jan |
| 18 Jan | | More beta studios; error log reviewed weekly | Pre-sale follow-ups | F, by 22 Jan |
| 25 Jan | | ★ Beta results read against Test A's success line | ★ Pre-sale results read against Test B's success line | F, by 31 Jan |
| 1 Feb | ★ **Go / no-go decision** (both tests) | Razorpay live subscriptions; renewal grace flow tested | Write the launch post and 10 hooks into the queue | F, by 5 Feb |
| 8 Feb | GST live on our own invoices | Fallback-host restore practised (risk 2) | Group list confirmed; founder intro posts | F, by 12 Feb |
| 15 Feb | | **Soft open:** deposit holders convert to paid and get set up first | Marketing calendar starts (L-14, `marketing.md`) | F, by 19 Feb |
| 22 Feb | | Load-check with all beta and deposit studios active | L-7 to L-1 posts | F, by 26 Feb |
| **1 Mar** | | | **Public launch** | F |

**Critical path:** entity → bank → GST → Razorpay KYC → live payments. Alongside it, Google OAuth verification and the beta → go/no-go. Razorpay KYC and Google verification can each take 1–3 weeks, so start them first.

### Step 3: launch day run sheet (Monday 1 March 2027)

| Time (IST) | What | Where |
|---|---|---|
| 07:30 | Morning check (ops routine 1): server, jobs, backup, Razorpay live | Server, dashboard |
| 08:30 | Clear the helpline inbox | WhatsApp |
| 09:00 | Publish the launch post: the founding offer (₹6,999, setup, guarantee, closes 31 March) | Website, Instagram |
| 09:30 | Post in the photographer groups that allow it, personal and short | WhatsApp groups |
| 10:00–13:00 | Reply to every comment and DM within 30 minutes; take setups | Instagram, WhatsApp |
| 13:00 | Check: sign-ups, payments, errors | Sheet, logs |
| 14:00 | Reel: hook 5 (the guarantee) | Instagram |
| 15:00–19:00 | Setups for today's payers; send personal thanks | WhatsApp |
| 20:00 | Count the day: trials, paid, refunds, errors | Sheet |
| 22:00 | Backup confirmed; tomorrow's posts queued | Server |

**If something breaks:** follow the risk register in `ops.md`.
- **Payments down:** take the studio's details and send a payment link when it's back.
- **Server down:** post an honest status, then restore from the R2 dump.
- **A bug in front of a studio:** acknowledge it within 30 minutes, and fix it or give a date.

### Step 4: the first 30 days

| Number every week | From | Change something if |
|---|---|---|
| Paying studios vs break-even (21 at the founding price, `cfo.md`) | CFO | Below the ramp (10 by month 4) |
| Trials started a week | Marketing | < 10 in week 1 |
| Trial → paid after the first wedding | Marketing | < 20% |
| Paid spend per paying studio | Marketing | > ₹1,000 |
| Guarantee claims | Offer | > 10% of studios |
| Helpline hours a week | Ops | > 15 h (plan the part-time hire) |

**Reviews:**
- **Day 7 (8 March):**
  - Which channel brought the trials?
  - Did any setup miss the 2-day promise?
  - What was asked most on the helpline?
- **Day 14 (15 March):**
  - Is trial → paid on track?
  - Which objection still comes up (price, habit, timing)?
  - Swap the weakest hook.
- **Day 30 (31 March, the founding close):**
  - Count founding studios against 50.
  - Is the measured face AI cost within ₹175?
  - Go to list price ₹9,999 from 1 April?
  - Re-run `/founder-cfo` with real numbers and `/founder-plan`.

### Second run (29 Nov 2026): the countdown changes

The beta can't start until the silent failures are fixed. Insert these before beta studio 1 (the 14 December row):

| Week of | Build | Owner, deadline |
|---|---|---|
| 30 Nov | ★ Roadmap items 1, 2, 3, 5, 7: the reminder bug, Drive alerts, row locks, instant picks, doc fixes | F, by 6 Dec |
| 7 Dec | ★ Items 8, 9, 10, 11, 14: hide modules, the 15-minute first quotation, no-sign-in guest search, progress reminders, export states | F, by 16 Dec |
| 14 Dec | Items 17, 18, 19, 20: cost meter, trust page, proof report, import. **Beta studio 1 moves to 21 Dec** | F, by 23 Dec |

**Board conditions added to the go/no-go on 1 February:**
- 3 or more real weddings, each with a proof report;
- the measured face AI and WhatsApp cost at about ₹100 a face-search wedding or less;
- link-open rate and taps to the guest's first photo, measured;
- 10 or more paid deposits (the Monopoly lens asks for 20 from one named beachhead).

_The panel is simulated buyers and the numbers are projections from your inputs. Confirm demand with real customers and costs with real quotes before you spend. Not financial, legal or tax advice._
