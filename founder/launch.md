# Launch plan: Studio Slate

- **Today:** Saturday 28 November 2026.
- **Proposed public launch:** **Monday 1 March 2027**, at the end of peak season, at the start of the off-season switching window.
- **The founding offer closes 31 March 2027.**
- Owner abbreviations: **F** = founder, **CA** = chartered accountant, **L** = lawyer.

## Step 1: test before spending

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

## Step 2: the countdown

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

## Step 3: launch day run sheet (Monday 1 March 2027)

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

## Step 4: the first 30 days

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

## Second run (29 Nov 2026): the countdown changes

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
