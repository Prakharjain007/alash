# Offer: Studio Slate

Built with the Offers lens (a summary of a published offer framework). It isn't anyone's own words.

## The problem list, in the buyer's words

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

## Solutions, scored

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

## The stack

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

## What it costs (rough, to be checked by `/founder-cfo`)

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

## Value equation (1–10, higher is better; for effort and time, higher means less of it)

| Element | Before | After | What moved it |
|---|---:|---:|---|
| Dream outcome | 6 | 8 | The core is described as "booking to Drive in one place", not a feature list |
| Perceived likelihood | 3 | 7 | Free real-wedding trial, the selection guarantee, a founder on WhatsApp |
| Time to result | 4 | 7 | Done-for-you setup: the first quotation goes out on day one |
| Effort and sacrifice | 3 | 7 | Start on new bookings only, setup done for them, two payments, CA export |

## Re-test result (28 Nov 2026, same seed 715768, 20 buyers)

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

## Checks after the re-test (28 Nov 2026)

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

## Second run (29 Nov 2026)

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
