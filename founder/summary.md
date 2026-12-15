# Summary (third run, 13 Dec 2026)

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
