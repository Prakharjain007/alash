# Studio Slate · Business plan

**Verdict: Not yet**

- ✓ Each studio-month earns $177.00 before fixed costs (30% contribution).
- ✓ Year 1 operating profit: $1,581.
- ✓ Break-even is 21 studio-months a day against a capacity of 150.
- ✗ 2 of 20 simulated buyers buy (10%, the bar is 25%).

| key number | |
| --- | ---: |
| Price | $583.00 a studio-month |
| Profit margin at plan | 18% per studio-month |
| Break-even | 21 studio-months a day |
| Year 1 operating profit | $1,581 |
| Startup spend | $55,500 |
| Cash needed before it pays for itself | $67,365 |
| Startup money earned back | not in year 1 |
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

**Verdict: Not yet.** Only 2 of 20 simulated buyers bought (10%), and the bar is 25%. The money checks pass, but only just at the founding price.

**Is it feasible?**
- **The product: yes.** It's built and tested, and it already does four things no competitor shows.
- **The business: not yet proven.**
  - The board voted 3 "fund if", with the average down from 5.3 to 4.3. Camtom sells nearly the same bundle at ₹3,499.
  - Habit (10 of 18) is what stops buyers, not price (3).
  - Better offers stopped moving the panel. Only real weddings and peers vouching will.

**The three numbers** (founding price ₹6,999 a year, from `cfo.md`):
- **Contribution:** ₹177 a studio-month (30%), and an 18% margin at 50 studios.
- **Break-even:** 21 paying studios. At ₹9,999 list it's 9 studios, with a 43% margin.
- **Year 1:** ₹1,581 operating profit. The ₹55,500 startup spend isn't earned back in year 1, and the founder takes no salary in this model.

**What has to change** (`product-roadmap.md`):
1. **Fix the silent failures before any beta.**
   - Reminders count as sent when WhatsApp is off (verified in the code).
   - Drive pauses aren't shown to the studio.
   - Row locks are held during uploads.
2. **Make the first wedding smooth:**
   - hide Tasks, Enquiries and Expenses;
   - a 15-minute first quotation;
   - no-sign-in guest search (approved, not built);
   - progress in reminders.
3. **Measure the cost per wedding.** Face AI plus WhatsApp needs to be about ₹100 a face-search wedding (now an estimated ₹175) to give the ₹300-a-month contribution the board asks for.
4. **Pricing:** never go below ₹6,999 without usage caps. A capped Solo plan at ₹3,999 is the answer to price-first buyers.

**Where the board and the panel agree:** proof on real weddings, and trust (face-scan legality, "nobody in my groups uses it"), decide this.

**Where they disagree:** whether ₹9,999 can hold. The Offers lens says maybe, if the guest experience is visibly better. The Monopoly lens says no, without proof.

**The biggest risk:** looking like Camtom at twice the price, and a hand-off failing in front of a family.

**This week:**
- Fix the reminder bug and Drive alerts (roadmap items 1–2).
- Commit the GST register.
- Choose the business entity with a CA.

*The panel is simulated buyers, and the numbers are projections. Not financial, legal or tax advice.*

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

All amounts are rupees a year per studio, before 18% GST. The price tool prints "$", but every value in `pricing-curve.md` is in rupees.

### What buyers said (simulated: use it to pick what to test, not as proof)

Ten buyers gave price answers. The second wave of 10 didn't run because the usage limit stopped it, so every row here is **thin**.

| Point | ₹ a year | Meaning |
|---|---:|---|
| PMC | 2,109 | Below this, too many think it is too cheap to be good |
| OPP | 2,109 | Least resistance either way |
| IPP | 6,105 | As many call it a bargain as call it expensive |
| PME | 14,134 | Above this, too many won't buy |

- **Acceptable range:** ₹2,109 to ₹14,134.
- **Median answers:** too cheap ₹1,500, bargain ₹4,000, getting expensive ₹9,000, too expensive ₹15,000.
- **Where ₹9,999 sits:** inside the range, but above the "getting expensive" median.
- **Split by studio size:**
  - Established studios (60+ weddings) put "too expensive" at ₹15,000–₹75,000. For them price wasn't the blocker: timing and habit were.
  - Solo and price-first studios put "too expensive" at ₹8,000–₹14,000.

### What competitors charge (from `competitors.md`, checked 28 Nov 2026)

| Tool | ₹ a year | Includes |
|---|---:|---|
| Camtom | 3,499 | "All features": selection, face search, quotations, GST bills, calendar, crew, Drive originals |
| PixaConnect Max | 4,499 | Drive originals, face search, selection, branding. No bookings or GST |
| Studionity | 7,999 | Photos only. Billing is a separate ₹11,988 |
| FotoOwl | ~10,992 | Gallery, face search, selection |
| Kwikpic Essential Lite | 11,990 | Gallery and face search |
| Candids Solo | 49,990 | Delivery and AI tools |

- **Median:** about ₹7,999 across the Indian tools, about ₹11,500 if the US tools are included.
- **The comparison that matters:** **Camtom at ₹3,499 lists nearly the same bundle.** At ₹9,999 Studio Slate costs about 2.9× Camtom. That price only holds if studios see real differences:
  - multi-function weddings handled properly;
  - quotations the family accepts online;
  - family selection with several selectors, merged;
  - a guest flow with no forced selfie, install, follow or payment.

  These are exactly the complaints in Camtom's and Kwikpic's reviews.

### What the business needs (rough, until `/founder-cfo` builds the real model)

The internal estimate of variable cost per wedding:
- ₹50–70 for selection only;
- ₹150–200 with face AI and WhatsApp.

Card and UPI fees are about 2% of the price including GST. Everything below is a hand calculation, not from the CFO tool.

| Plan | Price | Assumed use | Variable cost | Margin |
|---|---:|---|---:|---:|
| Starter | 4,999 | 15 weddings, 5 with face AI | ~1,600 | ~68% |
| Studio | 9,999 | 40 weddings, 20 with face AI | ~4,900 | ~51% |
| Pro | 24,999 | 80 weddings, 40 with face AI | ~10,000 | ~60% |

A heavy studio running face AI on every wedding can cost more than ₹9,999. That's why every plan needs **an included number of face-search events plus paid packs**. `/founder-cfo` checks this against hosting and support costs.

### The decision

1. **Keep ₹9,999 as the main "Studio" plan, and don't cut it to chase Camtom.**
   - It sits inside the acceptable range, near the median of competitors that do comparable jobs, and gives a healthy margin.
   - Cutting it to ₹3,499 would make it a copy of Camtom with less proof and a thin margin.
   - **Condition:** the pitch must win on the differences listed above, not on features Camtom also lists. If beta studios won't pay it, the fallback is the Starter plan, not a discount on Studio.
2. **The ladder:**
   - **Starter, ₹4,999:** solo and two-person studios. Up to about 25 weddings a year, a small face-search allowance, owner plus one login.
     - *Step up when:* more weddings or more team logins.
   - **Studio, ₹9,999:** small studios with 3–6 people. More weddings, a larger face-search allowance, every role, crew lists.
     - *Step up when:* the whole team works in it, or the studio wants GST billing and quotations at volume.
   - **Pro, ₹24,999:** established studios (60+ weddings). High limits, priority support, and **migration done for them** during the off-season.
     - *Why:* the panel's established studios would pay far more but need hands-on switching help.
   - **Face-search packs:** sold on top of any plan.
3. **The opening offer (ends 31 March 2027):**
   - A **founding-studio price** for the first 50 paying studios: Studio at ₹6,999 for the first year, renewing at the then-current price. It is shown as a founding price, never as "was ₹X".
   - **Free off-season setup:** the studio's packages, crew list and next bookings set up for them during March–May.
   - **A trial on one real wedding** before they pay.
   - Together these answer the panel's most repeated wishes ("let me try it on one real wedding", "set it up for me in the off-season").
4. **A payment option to test:** two half-yearly payments. One price-first buyer said seasonal income makes a single upfront payment hard. It costs a second payment fee, but it keeps the yearly price intact.

### What to test with real buyers

- **Two prices inside the range:**
  - the ₹6,999 founding price against ₹9,999 list;
  - Starter ₹4,999 against Studio ₹9,999.
- **How to test:**
  - two versions of the pricing page with a pre-sale (a ₹999 refundable deposit to reserve a founding spot);
  - direct offers to 20–30 studios in photographer WhatsApp groups, half shown each price.
- **What to measure:** deposits paid, not "sounds good".

### The panel's price objections, word for word (for marketing to answer)

1. "If I ever pay for software, Camtom gives me selection, face search, quotes and GST bills for ₹3,499, so ₹9,999 plus GST is almost three times that for the same list." (P007)
2. "Ten thousand plus GST to move everything over for booking and quotation features I manage fine on WhatsApp and Sheets is not worth the switch." (P002)
3. "Paying ₹10,000 plus GST up front in one go, when my money comes in only during the season, is hard to justify." (P005)

*These are simulated buyers, not customers. Confirm with pre-sales before fixing the price.*

### Second run (29 Nov 2026)

**The panel:**
- **Price answers** (`pricing-curve.md`, 20 buyers, pitch v3): acceptable range ₹2,102–₹11,954, indifference point ₹5,021. This is almost the same as the 28 Nov run (₹2,102–₹11,972, IPP ₹5,042), so the curve is stable.
- **Pass reasons:** price 3 of 18. The asks were "a solo plan around ₹3,000–4,000, or pay per wedding" (P017) and "at or below Camtom" (P007).

**The CFO tool at Studio-plan use** (40 weddings a year, half with face search):

| Price a year | Contribution a month | Break-even | Year 1 |
|---:|---:|---:|---:|
| ₹3,999 | -₹73 | never | -₹61,669 |
| ₹4,999 | ₹11 | 328 studios | -₹40,417 |
| ₹6,999 | ₹177 | 21 | ₹1,581 |
| ₹9,999 | ₹427 | 9 | ₹64,831 |

**Decision:**
- **Keep ₹6,999 founding and ₹9,999 list.**
- **Never sell below ₹6,999 without usage caps.** At Studio-plan use, the tool shows ₹4,999 barely covers its own costs and ₹3,999 loses money on every studio.
- **Change the ladder:**
  - The Starter plan becomes a **capped Solo plan, ₹3,999**: about 10 weddings and 3 face-search events a year, one login. That leaves about ₹246 a month (hand calculation from the inputs).
  - It answers P017 and P007 without discounting Studio.
  - It needs the cost meter and caps (`product-roadmap.md` item 17) first.
- **Test it in the pre-sale:** Solo ₹3,999 (capped) against Studio ₹6,999 founding. Measure deposits by plan.

## The offer

Built with the Offers lens (a summary of a published offer framework). It isn't anyone's own words.

### The problem list, in the buyer's words

The sources are the panel (`panel/results.md`), the competitors' reviews (`competitors.md`) and the board's conditions.

**Before buying**
1. "Camtom gives me the same list for ₹3,499." (P007)
2. "WhatsApp, Sheets and Drive cost me nothing today." (P005, P007)
3. "Paying ₹10,000 in one go when money only comes in the season." (P005)
4. "I'm not moving my team in the middle of the season." (P006, P001)
5. "Moving my old weddings and Drive links over is work I don't have time for." (P002, P008)
6. "Nobody I know uses it." (P004)
7. "Will Drive upload and WhatsApp actually work on a wedding day?" (board risk 1)
8. "Is scanning guests' faces legal and safe?" (customer.json objection)
9. "My CA wants invoices in a form he can file from." (P001 flip)
10. "Another app my freelancers must learn." (customer.json objection)

**During use**

11. "Setting up packages, crew and the first quotation takes an evening I don't have."
12. "Families still send photo numbers on WhatsApp instead of using the link."
13. "The family doesn't finish selection, so my team chases them." (P001 flip)
14. "Guest links or OTPs don't open." (competitor complaint #2, ~13 reviews)
15. "Guests are forced to install an app, follow on Instagram or pay." (competitor complaint #3, ~8 reviews)
16. "Wrong face matches embarrass me in front of the client." (competitor complaint #4, ~8 reviews)
17. "My album designer can't find the picks." (P003 buy reason, reversed)

**After**

18. "If it breaks during peak season, who do I call?"
19. "What happens to my data if I stop paying?"
20. "Will the price jump next year?"
21. "Drive fills up, or the daily quota stops uploads." (ops risk)

### Solutions, scored

Value = to the buyer, 1–5. Cost = to deliver, 1–5, where 1 is cheap. Costs are rough, because `numbers.json` isn't built until `/founder-cfo`.

| # | Solution | Answers | Value | Cost | Keep |
|---|---|---|---:|---:|---|
| A | **Try it on one real wedding free**: the full flow, live, before paying | 4, 6, 7, 13 | 5 | 2 | ✅ core |
| B | **Done-for-you setup**: we enter your packages, crew list and the next 10 bookings from your sheet | 5, 11 | 5 | 3 (founder time, ~2 h a studio) | ✅ bonus |
| C | **Off-season switch plan**: start on new bookings only, live weddings stay where they are | 4, 5 | 4 | 1 | ✅ in core copy |
| D | **Two half-yearly payments** at the same yearly total | 3 | 4 | 1 (one extra Razorpay fee) | ✅ |
| E | **CA-ready GST export** (invoice register as Excel/CSV for one quarter) | 9 | 4 | 2 (build it if missing) | ✅ bonus |
| F | **Guest promise**: no app, no follow, no payment, no forced selfie (browse by name or function), selfie deleted | 8, 14, 15 | 4 | 1 (already built) | ✅ in core copy |
| G | **WhatsApp helpline with the founder** during the first season | 7, 18 | 4 | 3 (time) | ✅ bonus, capped to founding studios |
| H | **Selection-finished guarantee** (below) | 7, 13 | 5 | 2 | ✅ guarantee |
| I | **Your data stays yours**: originals already in your Drive; export everything any time | 19 | 3 | 1 (built) | ✅ in core copy |
| J | **Founding price held for 2 renewals** | 20 | 3 | 2 (lost upside) | ✅ in founding offer |
| K | Price-match Camtom at ₹3,499 | 1 | 3 | 5 (margin) | ❌ cut. Answer with the differences instead |
| L | Free migration of all past galleries | 5 | 3 | 4 (bytes, time) | ❌ cut. C covers it more cheaply |
| M | Peer referral credit (one month free for both) | 6 | 3 | 2 | ⏸ after the first 10 studios, so it isn't built on zero proof |
| N | Face-match quality review: the studio can hide a wrong match before guests see it | 16 | 3 | 3 | ⏸ product backlog |

### The stack

**Name: "The First Wedding Free" founding offer**, for the first 50 studios, until 31 March 2027.

- **Core: "Your next wedding, booking to Drive, in one place."**
  - The quotation the family accepts online.
  - Every function and crew member on one calendar with clash warnings.
  - The family picks the album on their phones, and the picks land sorted in your own Google Drive for the designer.
  - Guests find their photos with no app and no forced selfie.
  - **Start on your next booking.** Live weddings stay where they are.
- **Bonus 1, Done-for-you setup** (kills "it's work to switch").
  - Send us your package sheet and next bookings.
  - We set them up within 2 working days, so your first quotation goes out the same day.
- **Bonus 2, CA-ready GST register** (kills "my CA wants it in his format"): one export per quarter of every invoice with GSTIN, HSN/SAC, taxable value and tax.
- **Bonus 3, A founder on WhatsApp through your first season** (kills "who do I call on a wedding day"). Replies 9am–10pm IST, October–February.
- **Payment:**
  - Founding price ₹6,999 a year + GST (list ₹9,999), held for the first two renewals.
  - Pay yearly, or in two halves.
- **Guarantee, "Selection finished or your first year back":**
  - Run your first wedding's family selection in Studio Slate.
  - If the family can't finish selection on their phones, or the picks don't land in your Drive, and we can't fix it within 48 hours, we refund the year in full.
  - You can claim it within 60 days of paying.
- **Urgency, all of it true:**
  - Founding places are capped at 50, because the founder personally does the setup and the helpline.
  - The offer closes 31 March 2027, the start of the off-season, when studios plan their switch.
  - No countdown timers, and no "only 3 left" unless that's the real count.

### What it costs (rough, to be checked by `/founder-cfo`)

| Item | Per founding studio |
|---|---:|
| Setup (~2 h founder time) | time, no cash |
| WhatsApp helpline (est. 3 h a season) | time, no cash |
| CA export | one-time build, ~1 day |
| Second payment fee (2% of ₹4,130) | ~₹83 if split |
| Guarantee at a 10% claim rate × ₹8,259 incl. GST | ~₹826 expected |

- **Founding revenue:** ₹6,999 a studio.
- **Variable cost from `pricing.md`:** ~₹4,900 at Studio-plan use, plus ~₹830 expected guarantee cost.
- **Margin:** about 18%, thin but positive.
- **Caveat:** the founder's time is the real cost, which is why the offer is capped at 50 studios. At list price the margin goes back to about 45%.
- `/founder-cfo` should check this with the real hosting costs.

### Value equation (1–10, higher is better; for effort and time, higher means less of it)

| Element | Before | After | What moved it |
|---|---:|---:|---|
| Dream outcome | 6 | 8 | The core is described as "booking to Drive in one place", not a feature list |
| Perceived likelihood | 3 | 7 | Free real-wedding trial, the selection guarantee, a founder on WhatsApp |
| Time to result | 4 | 7 | Done-for-you setup: the first quotation goes out on day one |
| Effort and sacrifice | 3 | 7 | Start on new bookings only, setup done for them, two payments, CA export |

### Re-test result (28 Nov 2026, same seed 715768, 20 buyers)

**Before** (old pitch, `panel-v1/`): 2 buy · 8 pass, 20%. Only 10 buyers answered.
**After** (this offer, `panel/`): **3 buy · 17 pass, 15%**. All 20 answered.

**Like for like** (the same 10 cards, P001–P010): **2/10 → 3/10**.

- **Who flipped:** P001, an established 60+ wedding studio. It bought on the founding price plus the free trial wedding: "less than one second shooter for a day".
- **Who still buys:** P003 and P009, for convenience and for looking professional.

**What moved:**

| Pass reason | Before (10 buyers) | After (same 10) |
|---|---:|---:|
| Habit | 5 | 4 |
| Price | 2 | 1 |
| Timing | 1 | 1 |
| Trust | 0 | 1 |

- Habit and price each dropped by one.
- The Camtom comparison still comes up (P007), but less sharply.

**What the new buyers P011–P020 add:**
- 0 of 10 bought.
- **Trust** is a new top reason: 4 of them say "nobody in my WhatsApp groups uses it yet", and P011, P014 and P016 worry about face-scan legality.
- Many ask for **peer proof** and for the **trial after February**.

**Price** (`pricing-curve-v2.md`, 20 buyers):
- Acceptable range ₹2,102–₹11,972.
- IPP ₹5,042.
- ₹6,999 is inside the range.
- The PME fell from ₹14,134, so ₹9,999 list is now close to the top of the range.

**Reading it:** the offer helped a little, but **the remaining blocker is proof from peers, not the offer.** Habit (8) and trust (5) make up 13 of the 17 passes. No bonus fixes "nobody I know uses it", but real beta studios can. That's the beta and the pre-sale in `launch.md`.

**Two cheap additions the panel asked for:**
1. **A one-page written note on consent and face data** the studio can show a family: what is stored, for how long, and when it's deleted (P002, P011, P014, P016).
2. **Say "Tally-importable" only if it's true.**
   - P003 and P012 want invoices that import into Tally or Vyapar, not just a CSV.
   - Check the export format, or drop the claim.

### Checks after the re-test (28 Nov 2026)

**Consent note:** written in `consent-note.md`, from what the app actually does:
- the consent screen comes first;
- selfies are kept in memory only;
- faceprints and guest details are deleted when the gallery expires (at most 1 year);
- guests can tap "Forget me".

**The Tally / CA export is not built.**
- The app exports only clients, selections and gallery activity, as `.xlsx` (`backend/app/features/exports/service.py`). There's no invoice or GST register export at all.
- So bonus 2 can't be promised yet. I've removed the line from `pitch.md`.
- **Options:**
  1. **A GST sales register `.xlsx`:** one row per invoice with date, number, client, GSTIN, place of supply, HSN/SAC, taxable value, CGST/SGST/IGST and total. This is what most CAs ask for, and it's a small build on the existing exports.
  2. **True Tally import:** TallyPrime XML vouchers. That's a bigger build, and it should be tested with a real CA.
- Don't claim "imports into Tally" until option 2 exists and has been tested.

### Second run (29 Nov 2026)

**Panel result** (pitch v3, the same offer plus the GST register and consent note): **2 buy · 18 pass (10%)**, against 3/20 on 28 Nov.
- The one change: P001, an established studio, went from buy back to no. Its new pass reason is "one more yearly bill for work the team does free".
- With 20 simulated buyers, one buyer is noise. **The offer has stopped moving the result.**
- **Pass reasons:** habit 10, price 3, timing 2, trust 2, quality 1.
- The GST register and the consent note were noticed, but they didn't flip anyone:
  - P003 and P012 still want a direct Tally or Vyapar import.
  - P014 wants the note to say who is responsible if something goes wrong.

**What to add to the stack** (from the board; costs are founder time or build time, and none add per-studio cash cost):
- **A proof report after the first wedding**: days to finish selection, picks, guests, reminders. It turns the guarantee into evidence (`product-roadmap.md` item 19).
- **A pre-wedding health check**: Drive connected, quota OK, test link opened on a phone. Without it, the 48-hour fix promise is a hope (items 2 and 6).
- **Spreadsheet import** in place of hand setup (item 20), so setup scales past a few studios.
- **A family trust page** built from the consent note, naming the studio as responsible for the data and Studio Slate as the processor (item 18, answers P014).

**What doesn't help:** more bonuses or a lower founding price. The blockers are habit and peers. The fix is 3 real weddings, and then those studios talking in their WhatsApp groups.

## The numbers

**The tool prints "$", but every figure in this file is rupees (₹).** Revenue is before 18% GST, which is added on top. Not financial, tax or legal advice: an accountant should check the company structure, GST registration and founder pay before money moves.

**How the model works:**
- One unit is one paying studio for one month.
- The tool's "a day" means "a month" (days_per_month = 1). So "50 a day" means 50 paying studios.
- Price: the founding Studio plan, ₹6,999 a year = ₹583 a month.
- **Year 1 ramp:** 2 paying studios in month 1, rising to 45 in month 12. It stays under the 50-studio founding cap.
- **Where the ramp comes from:** I set it well below the panel's 20% buy rate, because simulated buyers are an upper bound and there's no channel yet.

**The margin:**
- At the founding price, each studio-month leaves **₹177 (30%)** after its own costs.
- Profit margin at 50 studios: **18%**.
- Break-even: **21 paying studios**.
- At the ₹9,999 list price (₹833 a month): contribution **₹427 (51%)**, break-even **9 studios**, margin at 50 studios **43%**.

**The line to watch:**
- The cost of face AI and WhatsApp per wedding, ₹175. It is **72%** of the variable cost, and it's an internal estimate that hasn't been measured on a live event.
- What-if, unit costs +15%: the margin falls 18% → **8%**, break-even rises 21 → **32**, and year 1 swings to **-₹13,827**.
- Price -10% does almost the same damage: margin 9%, year 1 **-₹13,169**.

**Cash:**
- **About ₹67,000** is needed before it pays for itself: ₹55,500 startup (mostly estimates) plus the losses in months 1–6.
- **This assumes the founder takes no salary**, because none was stated.
- Year 1 operating profit is ₹1,581 on ₹1.47 lakh revenue. The startup spend isn't earned back within year 1.
- Volume -50% (only 25 studios by plan): year 1 is **-₹20,810** and the cash need is ₹76,692.

**Three ways to improve the margin:**
1. **Sell the list price after the founding 50.**
   - It raises contribution from ₹177 to **₹427 a month**.
   - It lowers break-even from 21 to **9** studios.
   - Year 1 profit becomes ₹64,831 if every studio paid list (tool run `--price 833`).
   - This is why the founding cap must stay real.
2. **Cut face AI and WhatsApp to ₹100 a wedding.**
   - How: CPU spot workers that scale to zero, plus guest-first WhatsApp replies, which are free service messages.
   - Hand calculation from the inputs: the variable cost falls by ₹125 a month, contribution rises ₹177 → **₹302**, and break-even falls to **12** studios.
   - Measure the real cost on the first beta wedding before believing either number.
3. **Put a face-search allowance in each plan, and sell packs above it.**
   - If the Studio plan includes face AI on 1 wedding a month instead of 1.67, the variable cost falls by about ₹117 and contribution rises to about **₹294** (hand calculation).
   - Packs above the allowance are pure upside.

**The board's money conditions (`board.md`):**
- *"Studios will pay at the price":* **not met yet.** It needs real pre-sales (see `pricing.md`).
- *"A guarantee the numbers can afford":*
  - **Met at list price, tight at the founding price.**
  - Expected guarantee cost: about ₹69 a studio-month at a 10% claim rate.
  - That would take the founding contribution from ₹177 to about ₹108. It stays positive, but only just.
  - Cap the founding batch at 50 and watch the claim rate.
- *"The cost of winning each studio measured":* **open.** No acquisition cost is in this model yet. Every rupee of marketing spend per studio has to come out of the ₹177 or ₹427.

---

## Unit economics: Studio Slate (Studio plan, founding price ₹6,999/yr = ₹583/month; one 'day' = one month, volume = paying studios that month)

Every number below comes from the input file. Nothing is looked up or guessed.

### One studio-month

| line | per studio-month |
| --- | ---: |
| Price | $583.00 |
| Selection-only weddings (1.67/month x ₹60, internal estimate) | -$100.00 |
| Face AI + WhatsApp weddings (1.67/month x ₹175, internal estimate) | -$292.00 |
| Razorpay fee (2% of ₹688 incl. GST) | -$14.00 |
| **Contribution** (what each studio-month leaves to pay the fixed costs) | **$177.00** (30%) |

### The margin that matters

Fixed costs: $3,600 a month (Beta server (Oracle Always Free) $0, R2 storage beyond free tier + backups (estimate) $1,500, Domain, email sending, misc SaaS (estimate) $600, Accountant / GST filing (estimate) $1,500, Founder salary (not stated, left at 0) $0).

- **Break-even: 21 studio-months a day.** Below that you lose money every month.
- **Profit margin at your plan** (50 a day): **18%** of every sale, after every cost.
- Capacity: 150 a day.

### Year 1, month by month

| month | studio-months a day | revenue | profit | cumulative (after $55,500 startup) |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 2 | $1,166 | -$3,246 | -$58,746 |
| 2 | 4 | $2,332 | -$2,892 | -$61,638 |
| 3 | 7 | $4,081 | -$2,361 | -$63,999 |
| 4 | 10 | $5,830 | -$1,830 | -$65,829 |
| 5 | 14 | $8,162 | -$1,122 | -$66,951 |
| 6 | 18 | $10,494 | -$414 | -$67,365 |
| 7 | 22 | $12,826 | $294 | -$67,071 |
| 8 | 26 | $15,158 | $1,002 | -$66,069 |
| 9 | 30 | $17,490 | $1,710 | -$64,359 |
| 10 | 35 | $20,405 | $2,595 | -$61,764 |
| 11 | 40 | $23,320 | $3,480 | -$58,284 |
| 12 | 45 | $26,235 | $4,365 | -$53,919 |

- **Year 1 operating profit: $1,581** on $147,499 of revenue.
- After the $55,500 startup spend: -$53,919.
- Startup money earned back: not within year 1.
- Cash you need before it pays for itself: **$67,365**.

### What if

| scenario | margin at plan | break-even a day | year 1 profit |
| --- | ---: | ---: | ---: |
| Base plan | 18% | 21 | $1,581 |
| Price -10% | 9% | 31 | -$13,169 |
| Volume -20% | 15% | 21 | -$7,375 |
| Unit costs +15% | 8% | 32 | -$13,827 |

### Red flags

- The startup spend is not earned back within year 1.

### Second run (29 Nov 2026): what changed

**No inputs changed**, so every figure above stands.

**The board's new money condition:** at least ₹300 a month of contribution at the founding price.
- At ₹583 a month that needs variable cost of ₹283 or less, against ₹406 today.
- Selection-only weddings (₹100) and the Razorpay fee (₹14) stay. So face AI plus WhatsApp must fall from ₹292 to about ₹169 a month: **about ₹100 per face-search wedding**, against the ₹175 estimate.
- This is a hand calculation from `numbers.json`.

**Candidate prices, run with the tool at Studio-plan use:**

| Price | Contribution a month | Year 1 |
|---|---:|---:|
| ₹417 a month (₹4,999 a year) | ₹11 | -₹40,417 |
| ₹333 a month (₹3,999 a year) | -₹73 | -₹61,669 |

So lower prices only work with usage caps (see `pricing.md`).

**Two items found in the code audit that change costs** (`product-audit.md`):
- The face cost in the app is a fixed constant (`COST_FACE_CPU_PAISE_PER_1000`), not a measurement.
- Originals stay in R2 staging indefinitely when Drive is never connected. That is unbounded storage cost.

Both are on the roadmap (items 17 and O11).

## Marketing

Sources: panel (10 simulated buyers, thin), `competitors.md`, `offer.md`, `pricing.md` and `cfo.md`. All amounts are in ₹.

**Proposed launch day (L): Monday 1 March 2027.** It's the end of peak season, when studios plan their switch for the off-season. The founding offer closes 31 March 2027, so that is L+30. `/founder-launch` confirms the date after the beta.

### Who first

The panel's highest buy rates (thin):
- **early adopters**, 2/2;
- **solo and two-person studios**, 1/2;
- **small studios of 3–6 people**, 1/5.

Established studios bought 0/3. Their blocker was timing and habit, not price, so they come later, through the Pro plan with migration done for them.

**First audience:** small and solo studios with an owner who likes looking professional to families, who shoot 15–60 multi-function weddings a year and are tired of WhatsApp photo-number selection.

### Positioning

**Option A (recommended).** For small wedding studios who say "families picking photo numbers on WhatsApp is chaos every season", Studio Slate is the studio app that takes a wedding from the accepted quotation to the family's picks sorted in your own Google Drive, unlike gallery apps that only deliver photos and make your guests install, follow or pay.
- *Evidence:* both buyers named selection chaos and looking professional (P003, P009).
- It uses the gap in `competitors.md`: guest complaints about forced selfies, installs and follows.
- It's also the board's "one hero path".

**Option B.** For studios already paying for a gallery tool, Studio Slate is the whole studio (bookings, quotes, GST, selection) for about the price of a gallery plus a billing app.
- *Weakness:* it invites the "Camtom is ₹3,499" comparison head-on (P007, P002).

**Option C.** For studios whose families complain about links and apps, Studio Slate is the wedding album app your clients won't complain about.
- *Evidence:* the competitors' top complaint themes.
- *Weakness:* it sells the guest side, while the payer is the studio owner.

Use A. Use C's line as supporting proof, not as the headline.

### Channels

| Channel | Why it fits | Cost | Worked if |
|---|---|---|---|
| **1. Photographer WhatsApp groups and associations** (city photo clubs, regional wedding-photographer groups) | Habits: "you are in two or three photographer WhatsApp groups where people share tools". 15% of buyers only buy what peers use. | ₹0 plus founder time | ≥ 20 trial sign-ups from 10 groups in 2 weeks |
| **2. Instagram Reels from the founder's account**: 30-second screen recordings of a real flow (quotation accepted, a family picking on a phone, picks landing in Drive) | Studios live on Instagram; it shows the product rather than claiming it | ₹0 organic; ₹15,000 boost | ≥ 2% of viewers visit the profile link; ≥ 10 trials per ₹5,000 boosted |
| **3. Direct outreach** to 100 studios on Instagram and WhatsApp (named list in one city cluster, e.g. one tier-2 city plus its metro) | The board's beachhead condition; a personal offer of done-for-you setup | ₹0 plus time | ≥ 15% reply, ≥ 5% start a trial |

**What we're not doing:**
- **Google Ads:** studios don't search for "studio software", and cost per click would eat the ₹1,000 limit.
- **Paid influencers:** no proof yet, and they'd have to be disclosed.
- **Wedding expos:** expensive, and they happen in season.
- **Marketplaces like WedMeGood:** they target couples, not studios.

### The most we can pay to win a studio

- **At the founding price:**
  - Contribution is ₹177 a month × 12 = ₹2,124 in the first year (`cfo.md`).
  - Minus about ₹830 expected guarantee cost (`offer.md`), that leaves ≈ **₹1,290**.
  - Each studio buys one plan (the panel averaged 1.0 purchases in the first month).
  - **Cap paid spend at ₹1,000 per founding studio.**
- **At list price:** ₹427 × 12 = ₹5,124 a year, so up to about ₹3,000 once renewals are proven.

### Budget for the 30 days: ₹20,000 (the CFO's launch-ads line)

| Item | ₹ |
|---|---:|
| Instagram Reel boosts (3 best Reels, from L-3) | 15,000 |
| Demo content: a willing family and studio's consent, or staged demo data, never real guest photos without consent | 3,000 |
| Group admin or association sponsorship, if a group allows posts only that way (disclosed) | 2,000 |

### Ten hooks

1. **Video:** "Your family just sent 'photo 214, 389, 1042' on WhatsApp. Again." *(Buyer reason: selection chaos)*
2. **Ad headline:** "The album picks land in your Google Drive, sorted. Your designer starts the same day." *(P003 reason)*
3. **Video:** "Don't switch mid-season. Start on your next booking." *(Timing, P006)*
4. **Group post:** "We'll set up your packages and next 10 bookings for you, free. Send the sheet." *(Habit and switching effort, P002/P008)*
5. **Ad headline:** "Try it on one real wedding. If the family can't finish selection, your first year is refunded." *(Will it work on a wedding day)*
6. **Video:** "Quotation sent at 9pm, accepted by the family at 9:20. No PDF on WhatsApp." *(Looking professional, P009)*
7. **Ad headline:** "Your guests find their photos without installing an app or following anyone." *(Competitor complaints #1 and #3)*
8. **Carousel:** "Camtom, PixaConnect or Studio Slate: what each one does for a 5-function wedding."
   - *Answers:* the Camtom price objection, P007.
   - Facts only, linked, checked on the day, no attacks.
9. **Group post:** "Paid in two halves, for the whole studio, team included." *(Seasonal cash, P005)*
10. **Video:** "Your CA wants the GST register? One button, every quarter." *(The CA objection)*

All demo footage uses staged demo data. Panel quotes are never shown as customer quotes. Claims stay to what is built and tested.

### The 30-day calendar

| Date | Day | Channel | What goes out |
|---|---|---|---|
| 15 Feb | L-14 | Direct | Build the list of 100 studios in the beachhead cities; ask 3 beta studios for permission to describe their results |
| 16 Feb | L-13 | Instagram | First Reel: hook 1 (the WhatsApp photo-number chaos) |
| 17 Feb | L-12 | Groups | Intro post in 3 groups: who you are and what you're building; ask "how do your families pick the album?" (research, no selling) |
| 18 Feb | L-11 | Instagram | Behind the scenes: why originals stay in the studio's own Drive |
| 19 Feb | L-10 | Direct | First 25 DMs: personal note plus the done-for-you setup offer for the founding batch |
| 20 Feb | L-9 | Instagram | Reel: hook 6 (quotation accepted in 20 minutes) |
| 22 Feb | L-7 | Groups | Post the beta numbers (days to finish selection, time saved), only if the beta produced them |
| 23 Feb | L-6 | Direct | DMs 26–50 |
| 24 Feb | L-5 | Instagram | Reel: hook 2 (picks land sorted in Drive) |
| 25 Feb | L-4 | Groups | Q&A thread: "Ask me anything about guest face search and DPDP consent" |
| 26 Feb | L-3 | Instagram | Start boosting the best 2 Reels (₹5,000) |
| 27 Feb | L-2 | Direct | DMs 51–75 |
| 28 Feb | L-1 | All | "Founding places open tomorrow: 50 studios, until 31 March" |
| **1 Mar** | **L** | All | Launch post: the full founding offer (₹6,999, setup done for you, first-wedding guarantee, closes 31 March). Pin it in groups that allow it |
| 2 Mar | L+1 | Instagram | Reel: hook 5 (the guarantee) |
| 3 Mar | L+2 | Direct | DMs 76–100 |
| 4 Mar | L+3 | Groups | Hook 4 (send your sheet, we set it up) |
| 5 Mar | L+4 | Instagram | Carousel: hook 8 (comparison, facts linked) |
| 6 Mar | L+5 | Direct | Follow up with everyone who replied but didn't start |
| 8 Mar | L+7 | All | Week 1 numbers to the team; change the weakest channel |
| 9 Mar | L+8 | Instagram | Reel: hook 3 (start on your next booking) |
| 10 Mar | L+9 | Groups | Hook 9 (two halves) |
| 11 Mar | L+10 | Instagram | Behind the scenes: a setup done for a founding studio (with permission) |
| 12 Mar | L+11 | Instagram | Reel: hook 7 (no app for guests); boost (₹5,000) |
| 13 Mar | L+12 | Direct | A second wave of 50 studios in the next city |
| 15 Mar | L+14 | All | Honest count: "N of 50 founding places taken" (the real number) |
| 16 Mar | L+15 | Instagram | Reel: hook 10 (CA export) |
| 17 Mar | L+16 | Groups | Ask founding studios whether they'd share a line, and post it **only** if they say yes and it's their own words |
| 17–31 Mar | | All | Remind about the 31 March close once a week. No fake countdown |

**When there's nothing new to say:**
- the making-of (how a feature was built for a studio's request);
- a 5-function wedding set up in 3 minutes, on demo data;
- "what families asked us this week";
- DPDP and privacy explainers.

### Three numbers to watch every week

| Number | Change something if |
|---|---|
| Trials started a week | < 10 in week 1 |
| Trial → paid (or deposit) | < 20% after the first wedding |
| Paid spend per paying studio | > ₹1,000 |

### Second run (29 Nov 2026)

**The one-sentence promise** (board condition):
> *"The wedding app your families and guests never complain about: the family picks the album on their phones, guests find their photos without an app, and everything lands sorted in your Drive."*

Put it on the pitch, the homepage hero and the onboarding screen.

**Changes:**
- **Lead with the guest and family experience.** The four things no competitor shows (GST register, WhatsApp selection reminders, multi-selector merge, consent screen) go second.
- **Market event insights** (views, downloads, most-loved photos). Four competitors sell gallery analytics, and we already have it.
- **Name a beachhead** before the pre-sale. The Monopoly lens asks for a studio count. *Founder decision:* one city cluster where you know photographers, for example a tier-2 city plus its metro, with an estimated number of studios.
- **Hooks to add:**
  - "Who is responsible for guests' face data? You, and here's the page that proves you handled it." (trust: P011, P014, P016)
  - "Your crew gets every function's call sheet on WhatsApp, with no login." (P015's flip)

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
