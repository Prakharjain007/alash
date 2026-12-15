# Pricing: Studio Slate, run 3 (13 Dec 2026)

All amounts are rupees per studio before 18% GST. The tools print "$", but every value is rupees. Runs 1–2 are in
`history/run-2026-11-29/pricing.md`. Plan limits and prices live in `/admin` (never hardcoded); no per-seat or
per-GB pricing (rejected scope), so plans differ by weddings, Find Me events and roles, never by GB or by seat.

## What buyers said (simulated: picks what to test, not proof)

`pricing-curve.md`, 20 buyers, unchanged from run 2:

| Point | ₹ a year | Meaning |
|---|---:|---|
| PMC / OPP | 2,102 | Least resistance; below it, "too cheap to be good" |
| IPP | 5,021 | As many call it a bargain as expensive |
| PME | 11,954 | Above it, too many won't buy |

Medians: too cheap ₹1,500, bargain ₹4,000, getting expensive ₹9,000, too expensive ₹15,000. Established studios
put "too expensive" at ₹15,000–75,000; solo and price-first studios at ₹8,000–14,000.

## What competitors charge (like for like)

| Tool | What a 40-wedding studio with 12 face-search events pays a year | Source |
|---|---:|---|
| Camtom | ₹3,499 (All Features) | `competitors.md`, 28 Nov |
| Wedza | about ₹7,000+: Basic ₹2,149 (₹199/30 days, yearly −10%) + Cloud Gallery ₹3,661 (only 5,000 photos) + 12 × ₹99 FaceFind; more gallery space and invoice designs on top | wedza.in/pricing, /facefind-ai, /wedza-gallery (13 Dec) |
| PixaConnect Max | ₹4,499 (no bookings or GST) | `competitors.md` |
| FotoOwl | about ₹11,000 (gallery and face search only) | fotoowl.ai/pricing |
| Kwikpic | ₹11,990 (gallery and face search only) | `competitors.md` |

**The lesson from Wedza:** a free plan and a tiny entry price get studios in. Galleries, face search and branding
are where the money is, sold as add-ons and higher tiers.

## What the business needs (CFO tool, `cfo.md`)

Costs after `infra.md`: ₹25 for a selection-only wedding, about ₹60 for one with Find Me.

| Plan | Price a year | Use assumed | Contribution a month | Break-even if every studio were on it |
|---|---:|---|---:|---:|
| Solo | ₹2,999 | 15 weddings, 3 Find Me | ₹204 (82%) | 48 |
| Solo (test) | ₹3,499 | same | ₹245 (84%) | 40 |
| **Studio** | **₹7,999** | 40 weddings, 20 Find Me | **₹509 (76%)** | 38 full cost, 19 lean |
| Pro | ₹24,999 | 120 weddings, 40 Find Me | ₹1,667 (80%) | 6 |
| Studio at Solo price | ₹4,000 | 40 weddings, 20 Find Me | ₹175 | 110 |

Every plan stays above variable cost. The last row is why the cheap plans are capped.

## The decision: 4 plans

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

## Add-ons (credits never expire, on any plan)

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

## Trial: yes, on a real wedding

- **30 days of Studio, no card**, with **1 Find Me event**, so the studio runs one real wedding end to end.
- At the end it **drops to Free, never locks out**: bookings stay, galleries keep 30 days, nothing is deleted.
- Trials started in the season (Nov–Feb) can be extended 15 days by the studio once, because a wedding's photos
  arrive weeks after the shoot.
- Why: "let me try it on one real wedding" was the panel's most repeated wish. A free fallback removes the fear of
  losing data, which is what keeps studios on WhatsApp and Sheets.

## The opening offer (first 100 paying studios, ends 31 March 2027)

- **Founding price lock:** the price they pay now is kept for 2 years. No discount, no "was ₹X".
- **Free setup and migration** (worth ₹2,999) during March–May.
- **+10 Find Me events** on any paid plan.
- The CFO run shows a bonus (cost about ₹350 for the events) protects the margin better than a ₹1,000 discount
  (which costs ₹83 a month for every founding studio, forever).

## What to test with real buyers

1. **Solo ₹2,999 vs ₹3,499** and **Studio ₹7,999 vs ₹9,999**: two pricing pages, shown to half of 40–60 studios
   from photographer WhatsApp groups each, with a ₹999 refundable deposit to reserve a founding spot.
2. **Find Me single ₹149 vs ₹199**: on the in-app buy screen once 20 studios are paying.
3. **Measure:** deposits and Free → paid conversion within 60 days. Not "sounds good".

## The panel's price objections, word for word (for marketing)

1. "If I ever pay for software, Camtom gives me selection, face search, quotes and GST bills for ₹3,499, so ₹9,999
   plus GST is almost three times that for the same list." (P007)
2. "Ten thousand plus GST to move everything over for booking and quotation features I manage fine on WhatsApp
   and Sheets is not worth the switch." (P002)
3. "Paying ₹10,000 plus GST up front in one go, when my money comes in only during the season, is hard to
   justify." (P005)

Run 3 answers them with: Solo below Camtom, a free plan and done-for-you setup, and half-yearly billing.

*Simulated buyers and estimated costs. Confirm with deposits and the first live weddings before fixing prices.*
