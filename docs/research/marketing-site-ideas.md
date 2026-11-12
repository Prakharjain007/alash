# Marketing site: design ideas (proposal, 2026-11-12)

What this is: ideas for Studio Slate's public website, based on what works structurally on candids.in, rebuilt in our own identity (Oxblood Editorial Luxury, `docs/design/`).

**Rule (CLAUDE.md):** we borrow *patterns* (page types, section order, conversion mechanics), never their name, copy, logo, palette, fonts or layout look. Every section below uses our tokens, Cormorant/Inter, our components, and our motion rule: motion only in response to a person's action.

Status: proposal only. Nothing is built. Needs approval, then the `studio-slate-design` + `frontend-design` skills and a `PAGE_ARCHITECTURE.md` entry before code.

---

## 1. Site map

| Page | Purpose | Inspired by (pattern only) |
|---|---|---|
| `/` Home | One promise, a try-it demo, proof, pricing teaser | Their interactive hero + "without / with" section |
| `/features` | Tabbed: Bookings & crew · Quotations & billing · Upload & Drive · Gallery & selection · Face AI | Their tabbed features page |
| `/how-it-works` | Our workflow timeline: Enquiry → Quote → Book → Shoot → Upload → Select → Deliver → Invoice | Their "six steps" page |
| `/face-search` | Guest selfie → photos, liveness, WhatsApp delivery | Their AI deep-dive page |
| `/privacy-by-design` | DPDP: consent first, selfie deleted after matching, Mumbai data | Their privacy section (ours is a stronger claim; lead with it) |
| `/pricing` | Plans from the DB, events-per-month helper, annual saving, FAQ | Their pricing calculator |
| `/demo` | A sample studio gallery anyone can open (selection + face search on licensed sample photos) | Their `/e/demo` |
| `/compare/<name>` | Honest comparison pages | Their "vs" pages |
| `/wedding-photographer-software/<city>` | City landing pages with local, factual content | Their city hub |
| `/guides/*` | Studio playbooks: selection deadlines, GST invoices for photographers, Drive storage | Their blog clusters |
| `/about`, `/faq`, `/contact`, `/terms`, `/privacy` | Trust | – |
| `/llms.txt`, `sitemap.xml`, RSS | Discovery by search and AI tools | Their `llms.txt` |

We sell to **one buyer (studios)**, so there are no couple, planner or venue pages for now. A small "For couples" explainer can be linked from gallery footers later.

---

## 2. Home page, section by section

Follow `PAGE_ARCHITECTURE.md`'s UX sequence: promise → proof → how → price → act.

1. **Top bar:** product name in Cormorant, links to Features · Pricing · Demo · Guides, a "Sign in" ghost button, and **one oxblood primary** "Start free trial". Ivory background, 1 px `line` divider.
2. **Hero (left text, right interactive card).**
   - h1 (`text-hero`), one plain promise, for example: "Run every wedding, from first enquiry to final album." Final copy is ours to write.
   - Interactive card on the right: the visitor types a couple's name and picks two function dates; the card fills in like a booking, shows a **crew clash warning badge**, then a quotation total in ₹.
   - Inspired by their "type on the left, phone fills on the right" demo. **Ours only moves when the visitor types**; no autoplay typing, per our motion rule.
   - CTAs: primary "Start free trial", outline "Open the demo gallery".
3. **"Your season today / with Studio Slate" two-column panel** (their without/with pattern):
   - Today: Excel for bookings, WhatsApp for crew, PDFs for quotes, Drive links for photos, chasing the couple for picks.
   - With Studio Slate: one booking, clash warnings, versioned quotes, GST invoices, a gallery with Selected / Important / Remove, a deadline and reminders.
   - Uses `Panel` cards, `success`/`danger` badges with text (colour is never the only signal).
4. **Workflow strip.** Eight steps as a horizontal **film strip** (we already have `components/film-strip.tsx`). The champagne-highlighted frame is the step the visitor clicks; each frame opens a short caption plus a product screenshot.
5. **Feature cards, 3 × 2.** Bookings & crew · Quotations & GST billing · Upload to your own Drive · Client selection · Face search for guests · Team roles & audit log. Each card uses a `champagne-subtle` icon tile with a `burgundy` icon and a "See how" link. No multi-coloured icon grid.
6. **Selection showcase** (our strongest feature): a phone mockup of the client gallery. The visitor taps Selected / Important / Remove on three sample photos and watches the pick counter and limit update. Built on licensed sample images.
7. **Face search and privacy band.** An oxblood band (the 30% structure colour) with champagne accents: "Guest takes a selfie → blink check → photos on WhatsApp → selfie deleted." Three icon steps and a link to `/privacy-by-design`.
8. **Proof.** Only real, verified quotes from pilot studios, with their permission, studio name and city. Until then, show facts we can stand behind (e.g. "Originals stay in your Google Drive", "Data stored in Mumbai"). No invented numbers, ratings or couples.
9. **Pricing teaser.** Stat cards with plan names and prices pulled from the plans API (CLAUDE.md: never hardcode prices). "See all plans" link.
10. **FAQ.** Six questions in an accordion (opens on click): Drive storage, devices, data, trial, GST, cancellation.
11. **Final CTA panel** plus a mega-footer (Product · Guides · Compare · Cities · Company · Legal).
12. **Floating WhatsApp button** on phones only, for a pre-sales chat (their pattern; useful in India).

---

## 3. Pricing page

- **Plans come from the database** through a public read-only endpoint, so the site, app and `llms.txt` can never disagree. Candids shows three different price sets; avoiding that is a trust win.
- **"How many weddings a season?" helper** (inspired by their guest-count calculator): one slider or chips (5 / 10 / 20 / 40+) that highlights the suggested plan. It's a recommendation only; no fake totals.
- Monthly / annual toggle with the saving shown; INR only at launch (their USD toggle was broken).
- Comparison table: a sticky first column on phones, ✓ plus text labels, and AI credits explained in plain words.
- A billing FAQ next to the table.

## 4. Demo gallery (`/demo`)

- A real gallery in the product, on **licensed sample photos only** (bought or shot for us with model releases; never client photos).
- Opens without a PIN, with a banner saying "This is a demo gallery". Selection works; picks reset nightly.
- Face search demo uses sample faces with consent. A visitor's own selfie is still deleted right after matching, with the consent screen shown first, as in the real flow.

## 5. Comparison and city pages (SEO)

- **Comparison template:** a one-line verdict, "who it's for" for both products, a feature table, "where they're better" (honest), "where we're better", and an FAQ. Facts must be checkable and dated ("checked on <date>").
- **City template:** a short local intro (typical venues, guest sizes, wedding season), the studio workflow for that city, local FAQs and CTAs. Write it for real usefulness, not keyword stuffing.
- Add JSON-LD (`SoftwareApplication`, `FAQPage`, `BreadcrumbList`), OG images in our identity, and `geo.region=IN`.

## 6. What to avoid (lessons from their site)

| Their issue | Our rule |
|---|---|
| Three different price tables, broken USD | One pricing source (DB → API → site) |
| A feature marketed as live but "coming soon" in pricing | Mark features as "Coming in 1.1" honestly, or leave them out |
| Unverifiable ratings, "500+ weddings", templated testimonials | Only verified, permissioned proof |
| Blog posts dated before the domain existed | Real publish dates |
| Autoplay typing animation, auto-scrolling testimonial marquee | Motion only on interaction; static quotes |
| LinkedIn link that 404s | Link only to accounts that exist |

## 7. Implementation notes

- **Where:** a `(marketing)` route group in the existing Next.js app (shared tokens and components), rendered as static server components with ISR for pricing. Only the hero card, selection showcase and pricing helper are client components, loaded with `next/dynamic` so the pages stay light on 4G.
- **Performance budget:** under 100 KB JS (gzip) on `/`; LCP under 2.5 s on a mid-range Android over 4G; AVIF/WebP images with `srcset`.
- **Accessibility:** one h1 per page, labels on every control, contrast of at least 4.5:1, visible burgundy focus rings, `prefers-reduced-motion` honoured.
- **Imagery:** licensed photos only (stock with releases, or a commissioned shoot). No client or wedding-dataset photos, ever. Cormorant stays at 20 px and above.
- **Check** every page at 1366 / 768 / 375 px in the browser before calling it done.

## 8. Suggested build order

1. Home, Pricing (from the DB), Features, Privacy, Terms, FAQ: the minimum to launch.
2. Demo gallery on licensed samples.
3. How it works, Face search page, `llms.txt`, sitemap, JSON-LD.
4. 5 comparison pages, then 5 city pages, then guides (a few per month).
