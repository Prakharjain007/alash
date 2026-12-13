# CFO note: Studio Slate (read this first)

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

# Unit economics: Studio Slate (Studio plan, founding price ₹6,999/yr = ₹583/month; one 'day' = one month, volume = paying studios that month)

Every number below comes from the input file. Nothing is looked up or guessed.

## One studio-month

| line | per studio-month |
| --- | ---: |
| Price | $583.00 |
| Selection-only weddings (1.67/month x ₹60, internal estimate) | -$100.00 |
| Face AI + WhatsApp weddings (1.67/month x ₹175, internal estimate) | -$292.00 |
| Razorpay fee (2% of ₹688 incl. GST) | -$14.00 |
| **Contribution** (what each studio-month leaves to pay the fixed costs) | **$177.00** (30%) |

## The margin that matters

Fixed costs: $3,600 a month (Beta server (Oracle Always Free) $0, R2 storage beyond free tier + backups (estimate) $1,500, Domain, email sending, misc SaaS (estimate) $600, Accountant / GST filing (estimate) $1,500, Founder salary (not stated, left at 0) $0).

- **Break-even: 21 studio-months a day.** Below that you lose money every month.
- **Profit margin at your plan** (50 a day): **18%** of every sale, after every cost.
- Capacity: 150 a day.

## Year 1, month by month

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

## What if

| scenario | margin at plan | break-even a day | year 1 profit |
| --- | ---: | ---: | ---: |
| Base plan | 18% | 21 | $1,581 |
| Price -10% | 9% | 31 | -$13,169 |
| Volume -20% | 15% | 21 | -$7,375 |
| Unit costs +15% | 8% | 32 | -$13,827 |

## Red flags

- The startup spend is not earned back within year 1.

## Second run (29 Nov 2026): what changed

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
