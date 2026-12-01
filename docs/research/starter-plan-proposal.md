# A lower starting plan to answer CAMTOM's price (proposal)

Written 2026-11-29. Pricing is the owner's call (CLAUDE.md). These are proposals, and they go in the plans table, never in code.

## Why

CAMTOM charges ₹999–3,499 a year, and our Studio plan is about ₹9,999. A small studio comparing feature lists will pick CAMTOM. A cheap entry plan gets these studios in the door. They then upgrade once their couples love the gallery.

## The ladder

| | **Lite** (new) | **Starter** | **Studio** (recommended) | **Pro** |
|---|---|---|---|---|
| Price a year (before GST) | **₹1,999** | ₹4,999 | ₹9,999 | ₹24,999 |
| For | Solo photographer, a few weddings | Small studio | Busy studio with a team | Large studio |
| Live galleries at once | 3 | 15 | 60 | Unlimited |
| AI face-search events a year | 1 (to try it) | 10 | 40 | 120 |
| Team logins | Owner only | 2 | 10 | 30 |
| Client selection (marks, family, reminders) | ✓ | ✓ | ✓ | ✓ |
| No app, no ads for clients, Download all | ✓ | ✓ | ✓ | ✓ |
| Bookings, quotations, GST invoices | ✓ | ✓ | ✓ | ✓ |
| UPI QR on invoices | ✓ | ✓ | ✓ | ✓ |
| WhatsApp reminders and nudges | Manual share only | ✓ | ✓ | ✓ |
| Google review card | ✓ | ✓ | ✓ | ✓ |
| "Powered by Studio Slate" line on galleries | Shown | Shown | Hidden | Hidden |
| Gallery themes | 2 | All | All | All |
| Custom domain | ✗ | ✗ | ✓ | ✓ |
| Export picks to Drive by function | ✗ | ✓ | ✓ | ✓ |
| Priority WhatsApp support | ✗ | ✗ | ✓ | ✓ |

## The idea behind it

- **Lite is cheaper than CAMTOM's "Selection + Face AI" plan (₹2,499).**
  - It keeps what CAMTOM's clients complain about missing: no app, no ads and Download all, even on the cheapest plan.
  - The comparison becomes "cheaper, and your couples won't hate it".
- **It limits what costs us money or what busy studios need:** live galleries, AI events, team logins, WhatsApp template messages, and the "Powered by" line.
- **It's priced to cover our costs.** Selection alone costs us about ₹50–70 a wedding. One AI event costs about ₹150–200, and Lite allows only one.
- **It pushes studios up the ladder.** Lite → Starter happens at the 4th live gallery or the 2nd AI event. Starter → Studio happens when the studio wants its own brand (no "Powered by", custom domain) and a team.

## Marketing line

"Start at ₹1,999 a year. No app, no ads and no paid downloads for your clients, on every plan."

## What's needed to sell it

1. Add a Lite row to the plans table, with its limits. Limits for live galleries and AI events are already enforced, but team logins aren't (seats aren't built).
2. Gate "Powered by", themes and Drive export by plan (not built yet).
3. Owner approval of every price and limit above.
