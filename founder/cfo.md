# CFO note: Studio Slate, run 3 (13 Dec 2026). Read this first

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

# Unit economics: Studio Slate (Studio plan ₹7,999/yr = ₹667/month list; one 'day' = one month, volume = paying studios that month). Costs after the infra.md fixes. LEAN: Stage A hosting until 30 studios (avg ₹2,500 yr 1), marketing ₹5,000/month

Every number below comes from the input file. Nothing is looked up or guessed.

## One studio-month

| line | per studio-month |
| --- | ---: |
| Price | $667.00 |
| Selection-only weddings (1.67/month x ₹25, infra.md est.) | -$42.00 |
| Find Me weddings incl. WhatsApp (1.67/month x ₹60, infra.md est.) | -$100.00 |
| Razorpay fee (2% of ₹787 incl. GST) | -$16.00 |
| **Contribution** (what each studio-month leaves to pay the fixed costs) | **$509.00** (76%) |

## The margin that matters

Fixed costs: $9,600 a month (Hosting: Stage A (₹500) to month 6, Stage B after (yr-1 average, est.) $2,500, Domain, email sending, misc SaaS (estimate) $600, Accountant / GST filing (estimate) $1,500, Marketing (founder-led WhatsApp groups + ₹5k ads, estimate) $5,000, Founder salary (not stated, left at 0) $0).

- **Break-even: 19 studio-months a day.** Below that you lose money every month.
- **Profit margin at your plan** (100 a day): **62%** of every sale, after every cost.
- Capacity: 300 a day.

## Year 1, month by month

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

## What if

| scenario | margin at plan | break-even a day | year 1 profit |
| --- | ---: | ---: | ---: |
| Base plan | 62% | 19 | $94,508 |
| Price -10% | 58% | 22 | $67,028 |
| Volume -20% | 58% | 19 | $52,566 |
| Unit costs +15% | 58% | 20 | $84,744 |

No red flags in these numbers. They are only as good as the inputs: check every cost against a real quote.
