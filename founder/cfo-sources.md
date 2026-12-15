# CFO sources: where each number in numbers.json comes from

| Input | Value | Source |
|---|---:|---|
| Price | ₹583 a month | Founding Studio price, ₹6,999 a year (`pricing.md`, `offer.md`). List price ₹833 = ₹9,999 a year |
| Selection-only weddings | ₹100 a month | **Estimate.** Studio plan of 40 weddings a year, half without face AI (1.67 a month), × ₹60 (midpoint of the internal ₹50–70 a wedding estimate in `idea.md`) |
| Face AI + WhatsApp weddings | ₹292 a month | **Estimate.** 1.67 a month × ₹175 (midpoint of the internal ₹150–200 estimate). Not measured on a live event |
| Razorpay fee | ₹14 a month | Razorpay's published standard rate is about 2% on domestic cards and UPI (razorpay.com/pricing). Applied to the price including 18% GST |
| Beta server | ₹0 | Oracle Cloud Always Free ARM (ADR 0014) |
| R2 storage and backups | ₹1,500 a month | **Estimate.** Cloudflare R2 charges about $0.015 per GB a month above 10 GB free, with no egress fee. Sized for web copies of about 50 studios |
| Domain, email, misc | ₹600 a month | **Estimate.** Resend and others start on free tiers |
| Accountant / GST filing | ₹1,500 a month | **Estimate.** Typical small-business GST filing fees vary; ask a CA for a quote |
| Founder salary | ₹0 | **Not stated by the founder.** This makes every profit figure optimistic |
| Company + GST registration | ₹15,000 | **Estimate.** Depends on the structure (sole proprietor vs LLP vs Pvt Ltd); ask a CA |
| Trademark, 1 class | ₹4,500 | IP India's e-filing fee for individuals, startups and small enterprises (ipindia.gov.in fee schedule) |
| Privacy policy, terms, DPDP review | ₹15,000 | **Estimate.** Lawyer quote needed |
| Launch ads and demo content | ₹20,000 | **Estimate**, founder's choice |
| Domain | ₹1,000 | **Estimate** |
| Ramp, 2 → 45 studios | | **Estimate.** Kept under the 50-studio founding cap and well below the panel's 20% buy rate (an upper bound) |
| Capacity | 150 studios | **Estimate.** What one founder can support on WhatsApp in a season |

Before relying on any of these, get real quotes for the CA, legal and registration costs, and measure the face AI cost per wedding on the first beta event.

## Run 3 (13 Dec 2026): changed inputs

| Input | Value | Source |
|---|---:|---|
| Price | ₹667 a month | Proposed Studio list price ₹7,999 a year (`pricing.md`, run 3) |
| Selection-only wedding | ₹25 | **Estimate**, `infra.md` §6: 5,000 photos × about 0.3 MB of web copies × R2 about ₹1.3 per GB-month × 12, after dropping the stored 2048 px copy |
| Find Me wedding incl. WhatsApp | ₹60 | **Estimate**, `infra.md` §6: ₹25 storage + ₹5–15 face compute after fix 1 + about ₹15–20 WhatsApp. Not measured on a live wedding |
| Hosting | ₹2,500 a month (yr-1 average) | **Estimate**, `infra.md` §2: Stage A about ₹500 for months 1–6, Stage B about ₹7,000 after 30 studios. Full-cost run uses ₹7,000 from month 1 (`numbers-full-cost.json`) |
| Marketing | ₹5,000 a month | **Estimate**, founder's choice; full-cost run uses ₹10,000 |
| Ramp, 3 → 80 studios | | **Estimate**, slower than the panel's buy rate; a free plan should feed it but no conversion is measured yet |
| Competitor prices | | Wedza: wedza.in/pricing, wedza.in/facefind-ai, wedza.in/wedza-gallery (read 13 Dec 2026). Camtom ₹3,499: `competitors.md` (28 Nov 2026) |
