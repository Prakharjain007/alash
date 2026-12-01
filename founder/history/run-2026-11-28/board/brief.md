# Board brief: Studio Slate

You can't see the conversation this came from. Everything you need is here.

## The idea (from founder/idea.md)

**Studio Slate** is a web app that runs an Indian wedding photography studio in one place.
- **What it covers:**
  - bookings
  - quotations and GST invoices
  - uploads, with the originals saved to the studio's own Google Drive
  - the family's album selection
  - AI face search for wedding guests
- **Customer:** Indian wedding and event photography studios. Typically owner-led teams with a few photographers and editors plus freelance crew, running many multi-function weddings a season. Today they work across WhatsApp groups, spreadsheets, PDF quotes and Drive links.
- **Price:**
  - A yearly subscription per studio. The owner's working price is about ₹10,000 a year, plus GST.
  - Tiers are not final. One proposal: Starter ₹4,999, Studio ₹9,999, Pro ₹24,999 a year, plus paid packs of AI face-search events.
- **Channel:** online, India first. A marketing website with a free trial, and payment by Razorpay subscription. Families and guests use links on their phones.
- **Status:** built and tested on the developer's machine, not launched, no customers yet.
  - Beta hosting is planned on a free Oracle Cloud server.
  - Internal estimate of variable cost per wedding: about ₹50–70 for selection only, or ₹150–200 with face AI and WhatsApp messages.
- **Not stated yet:** cash budget, team size, runway.

## What is built (all tested locally; Drive, WhatsApp and payments not yet tried with live credentials)

- **Bookings:**
  - Many custom-named functions per wedding (date, time, venue each).
  - 1–2 family contact people per wedding.
  - Query (tentative) and Booked stages.
  - Date and crew clash warnings.
  - A calendar and a today view.
  - A crew list with day rates; freelance crew never need a login.
- **Billing:**
  - A quotation maker with versions and premade packages.
  - The family accepts or asks for changes on the quotation link.
  - GST invoices with the studio's own numbering, receipts, an account book per client, expenses, and a billing passcode.
- **Photos:**
  - Browser uploads; originals forwarded to the studio's Google Drive.
  - Light copies power a fast, watermarked gallery that works on low-end Android phones.
  - The family marks photos Selected, Important or Remove, within a pick limit and before a deadline. Several family selectors, merged.
  - Up to 5 WhatsApp reminders.
  - The chosen originals are copied into Drive folders.
- **Guests:**
  - AI face search: consent screen, two selfies with a blink check, matching only inside that wedding.
  - The selfie is deleted after matching.
  - Found photos are sent on WhatsApp.
  - A QR poster for the venue and one QR code for the whole studio.
- **Other:**
  - Team roles: owner, manager, photographer, editor.
  - Tasks, leads, notifications, an audit log, and data export and deletion.

## What the founder's own research found about other tools (verify before relying on it)

These are prices and claims the founder collected from public websites in November 2026. The board should treat them as unverified.
- **PixaConnect:** gallery, face search, album design and growth tools.
  - About ₹499, ₹2,499 or ₹4,499 a year on plans that store originals in the studio's Drive; more for hosted storage.
  - Live and taking payments. No bookings, quotations or GST invoices.
- **Camtom:** about ₹1,299–₹1,999 a year (face AI and Drive storage).
- **FotoOwl:** about $16–31 a month.
- **Candids:** Solo plan about ₹4,999 a month.
- Generic CRMs and spreadsheets cover parts of the booking and billing work. Guest photo-sharing apps cover delivery.

## The question for the board

Should this business be built and launched as described, at the price described? Score it, name what would kill it, and vote.
