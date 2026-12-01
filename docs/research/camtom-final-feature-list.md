# CAMTOM review: final list of what we add, change and skip

Written 2026-11-29 after reviewing 40 CAMTOM screenshots and checking each field against our code.
Details and sizes: `camtom-screens-gap-plan.md`. Nothing here is built yet.

Rule for every row: we take the idea only. The flow and look are ours (one-page forms, prefilled from the booking, Oxblood design).

## 1. New features we add

| # | Feature | Why | When |
|---|---|---|---|
| 1 | Gallery defaults in Settings | Set watermark, downloads, deadline, expiry and more once, not for every wedding | V1 |
| 2 | Selection button modes (Selected only / + Remove / + Important / all three) | Simple albums don't need three marks | V1 |
| 3 | Watermark designer (logo, position, size, opacity, preview) | Studios care how their brand looks; ours is text only | V1 |
| 4 | Editable message templates with tags and preview | Studio's own tone for reminders and sharing | V1 |
| 5 | Signature image on quotation, invoice, receipt and order PDFs | Looks official in India (not an e-sign) | V1 |
| 6 | Booking number (prefix + running number) | A reference for calls, receipts and the order PDF; we have none | V1 |
| 7 | Bride and groom names on the booking | Fill the quotation, gallery title and guest search once | V1 |
| 8 | Client source (Instagram, referral, walk-in…) | Shows where bookings come from | V1 |
| 9 | Business client: company name + GSTIN on invoices | GST invoices to companies need the buyer's GSTIN | V1 |
| 10 | Venue map link on each function | Crew get directions in the WhatsApp share | V1 |
| 11 | Crew fee and brief per assignment | What each person earns and does at that function | V1 |
| 12 | Terms library, picked per quotation | Different terms for different clients | V1 |
| 13 | Function notes printed on quotation and order PDF | "Bride ready by 4 pm" reaches the family | V1 |
| 14 | Default quotation validity (days) | Stop typing the date every time | V1 |
| 15 | Calendar layers: payments due, tasks, selection deadlines, expiries | One place to see everything due | V1 |
| 16 | Search across the app | Find a client or invoice fast while on the phone | V1 |
| 17 | Drive storage meter with warning | Avoid "Drive full" in the middle of an upload | V1 |
| 18 | Galleries page with status tabs | Today a gallery is only found inside its booking | V1 |
| 19 | Reports page (date range, totals, Excel) | One place for the CA | 1.1 |
| 20 | More business figures (quotation conversion, overdue, new vs repeat) | "How is my business doing" | 1.1 |
| 21 | Show or hide Today page sections | Each owner sees what they use | 1.1 |
| 22 | Reusable fixed-amount UPI QR codes | Share for advances (India only) | 1.1 |
| 23 | WhatsApp switches and monthly usage | Studio controls message cost | 1.1 |
| 24 | "What's new" panel and help links | Trust and self-help | 1.1 |
| 25 | E-album flipbook with spread splitting | Their top-plan feature (studio's own music only) | Later, as planned |

### Added by the owner on 2026-11-29 (were on the "not doing" list)

Each is built our way: **off by default**, switched on per gallery (or in Gallery defaults), and after the consent screen.

| # | Feature | How we build it (not CAMTOM's way) | When |
|---|---|---|---|
| 26 | **Instagram follow step** | Per gallery, off by default. After consent, the guest sees "Follow @studio on Instagram" (opens Instagram) and **Continue**. Shown once per guest device, never to the couple. We **can't verify** a follow (Instagram has no API for that), so we don't claim to; CAMTOM's "verifies instantly" isn't something we can honestly copy. | V1 |
| 27 | **Guest details form** | Per gallery: ask for nothing (default), or name / mobile / email, each optional or required. Asked after consent, before search. A required mobile is checked by WhatsApp OTP. Shown to the studio with the "may contact me" tick; deleted when the event expires. Guest search without sign-in stays the default (D1 stays true unless the studio turns this on). | V1 |
| 28 | **Download quality per gallery** | Upload always keeps the original (Drive). The studio picks the **largest size guests may download**: Social 1080 px / High 2048 px / Original from Drive. The couple can be given a different limit. Named "Download quality", because upload quality isn't something the studio should have to think about. | V1 |
| 29 | **Client status** | Automatic, not a pipeline: **Lead** (no booking yet), **Booked** (a Query or Booked booking ahead), **Past client** (all functions done), plus a manual **Lost** with a reason. Filter chips on Clients. Leads from Enquire stay on the Leads page; converting one creates a client with status Lead. | V1 |
| 30 | **Public studio profile** `/p/<slug>` | Cover, about, studio-entered figures (years, weddings shot), portfolio collections built from galleries (only photos the studio marks public, after the couple's OK), YouTube films, team the studio chooses to show, testimonials the studio adds with the couple's OK, Google rating link, social links, optional "packages from" prices, Enquire with event date. Profile completeness bar. Linked from the studio QR page, gallery end card and quotation PDF. SEO meta and share image. | V1 |

### White-label features that promote the studio

Everything a couple or guest sees shows the **studio**, so every gallery and share works as an advert for the studio.

| # | Feature | What it does | When |
|---|---|---|---|
| 31 | **Studio brand everywhere a client or guest looks** | Logo, name and brand colour on the gallery, guest page, quotation link, QR posters and emails. Studio Slate shows only as a small "Powered by" footer, which paid plans can remove (a plan limit set in config, no hardcoded price). | V1 |
| 32 | **Studio web address** | `aanganstudio.studioslate.in` for the profile and galleries (free, one wildcard certificate). The studio's own domain stays Wave 2 #13 (needs a cost OK). | V1 |
| 33 | **Emails and messages sent as the studio** | Email "from" name = studio, reply-to = studio's email; WhatsApp texts signed with the studio name and phone. | V1 |
| 34 | **Share previews with the studio's brand** | When a guest shares a gallery or photo link on WhatsApp, the preview card shows the studio's name and logo. | V1 |
| 35 | **"Share to story" frame** | A guest's chosen photo comes as a 1080×1920 story image with a small "Photos by @studio" credit (made on the fly, not stored). | V1 |
| 36 | **Studio card at the end of every gallery** | Photos by …, Instagram, WhatsApp, Enquire, Review on Google, Visit profile. Extends today's Enquire and review cards. | V1 |
| 37 | **Studio app icon on the phone** | "Add to home screen" on a gallery uses the studio's logo and name, not ours. | V1 |
| 38 | **Branded print kit** | QR poster, table tent and visiting-card QR with the studio's logo, colours and Instagram handle; PDF ready to print. | V1 |
| 39 | **Studio credit on downloads** | Optional small logo on guest downloads (uses the watermark designer, #3); the couple's originals stay clean. | V1 |

## 1b. Gallery section: cleaner layout (owner request, 2026-11-29)

**Why ours feels cluttered** (from `studio-gallery-panel.tsx`, 1,041 lines): the booking's Gallery tab is four open-in-place steps, but step 1 alone holds five cards and about 12 controls (access, what people see, downloads, protection, guests), step 2 has long explanation paragraphs, and step 3 stacks progress, rules and the selectors list. Settings you change once sit next to work you do every day.

**Why CAMTOM looks cleaner:** settings live on their own screen, each as a row with a title, one line of text and a switch on the right; choices are picture cards; galleries have their own list page. **Where ours is better:** every switch saves at once (they need "Save All Settings"), and our steps show where the studio is in the job.

**Hybrid we build:**

| # | Change | Pattern |
|---|---|---|
| U1 | Settings leave the main flow. Step 1 becomes one line: "Using your defaults: PIN set, watermarked, downloads off · **Gallery settings**". | Summary line + button |
| U2 | **Gallery settings** opens a side panel (sheet; full screen on phones) with collapsible groups: How clients get in · What people see · Downloads · Protection · Guests · Selection rules · Watermark. One group open at a time. | Sheet + accordion |
| U3 | Every setting is one row: title, one line, switch or choice on the right. Longer help moves behind a small "?" or "More". | Setting row |
| U4 | Main tab keeps only the daily work: a status strip (Shared · 1,240 photos · 2 of 3 submitted · expires 12 Mar) with **one** primary button that changes with the state (Share gallery → Copy link → Remind choosers → Copy to Drive), then Selection and Picks. | Status strip + steps |
| U5 | One-off tasks open as dialogs: Share (link, QR, WhatsApp), Add a chooser, Watermark designer (large dialog), Reports (a menu). | Dialog / menu |
| U6 | Selectors list: one row each with progress; Copy link, WhatsApp and Reopen move into a row menu. | Table + row menu |
| U7 | Keep autosave on every switch (no Save button); never put an accordion inside an accordion. | Rule |

Size: about 4 days, frontend only (no API change). Accessible names stay the same where Playwright uses them; any that change get their spec updated.

## 2. Changes to what we already have

| # | Change | Why |
|---|---|---|
| 1 | Number prefixes for quotations and bookings too (invoices and receipts have them) | Studios keep their own series |
| 2 | Booking page: "missing details" hints that never block | Catches gaps without stopping tentative bookings |
| 3 | Booking page on phones: section jump bar and sticky total | Long form is hard to move around on a phone |
| 4 | Bookings list: crew filter and totals strip | "What is Rahul shooting this month?" |
| 5 | Booking name filled in from the couple's names | One less thing to type |
| 6 | New client inside the booking: name and phone first, "More details" for the rest | Keeps booking fast, still captures source/GSTIN |
| 7 | New gallery shows "Using your defaults: …  Change" | Defaults are visible, not hidden |
| 8 | Studio QR: 3-step explainer and print-ready poster | Explains itself at the venue |
| 9 | Get-started checklist adds UPI and address, numbered steps | Details reach quotes and bills |
| 10 | Notes field labelled "Private: only your team sees this" | Clear who sees it |
| 11 | Quotation maker: sticky total on phones | Total always in view |

## 3. Things we are not doing, and why

| CAMTOM feature | Why not |
|---|---|
| 6-step booking form and 4-step quotation form | Our one page and prefilled maker are faster for regular use |
| Review step that blocks saving | Tentative and undecided dates are normal; we warn, never block |
| Profit per booking | Rejected scope |
| "Set a total and spread it over items" | Our one package price already works this way |
| Paid downloads and payouts | Couples hate it; needs KYC and payouts |
| Extra contact persons on the client | 1–2 POCs per wedding already cover it |
| Function duration in hours | Start and end time is clearer |
| Task effort, observer, custom statuses, templates | That is the rejected production tracker |
| Community (gear rental, freelancers, tips) | A marketplace is a different product |
| Freelancer mode, crew logins | Rejected: crew are never users |
| Dark theme, other languages | One design identity, English only |
| Music library for flipbooks | Copyright risk |
| App lock | Billing passcode already protects money screens |
| Walk-in daily billing | Not how wedding studios work |
| Dashboard grid that repeats the sidebar | Clutter; our grouped sidebar is clearer |

## 4. Decisions (all approved by the owner on 2026-11-29)

| # | Question | Decision |
|---|---|---|
| O1 | Studio-level profit (revenue minus expenses) | Yes, studio level only; per-wedding profit stays out |
| O2 | Hard-disk tracker | Yes, in 1.1 |
| O3 | Birthday and anniversary wishes | Later; anniversary reminder from the wedding date only |
| O4 | WhatsApp credit packs | Decide with pricing; show usage first |
| O5 | Task priority and several assignees | Yes, nothing more |

Also reversed on 2026-11-29: Instagram follow step, guest details form, download quality, client status and the public profile are now **in** (items 26–30), each off by default where it touches guests.

## 5. Proposal: when a Google Drive fills up (owner question, 2026-11-29)

**Today:**
- A studio can connect several Google accounts. One is the default; a booking or a folder can pick another (Photos panel).
- Uploads always finish: photos go browser → our staging storage. Web copies, face search and selection
  work from there straight away, so a full Drive never blocks the gallery.
- Forwarding the original to Drive is what waits. On "storage full" (or the 750 GB daily limit) the photo
  is marked waiting and retried later. The original stays in staging until Drive confirms (no loss).
- Weak spots: no switch to another account, no up-front space check, and the studio only sees "N waiting"
  with no reason and no alert. Staging keeps growing (our storage cost) while it waits.
- Drive export of selected originals already handles a booking split across accounts (one export per account).

**Recommended (hybrid):**
1. **Before upload:** the Photos panel says where originals go and how much room is left
   ("Originals go to studio@gmail.com, 3.3 GB free, about 1,100 photos"), with **Change**. If the chosen files are
   bigger than the free space, warn then and there: pick another account for this booking, connect a new
   one, or upload anyway (the overflow waits).
2. **During upload, Drive full:** move the rest of that booking to the next connected account with room
   (automatically, only when the studio turned "Use my other Drives when one is full" on; on by default
   when more than one is connected), tell the studio which folder continues where, and remember it on the
   folder so later uploads go there too. Face search, selection and export keep working: each photo
   records its own account.
3. **No account has room:** keep the photos safe in staging, show a banner on Today and the booking,
   notify the owner (in-app, email), and say exactly what to do: free space, buy more Google storage,
   or connect another account. Cap staging at a set number of days (from config) with reminders.
4. **Daily 750 GB limit** is not "full": wait and resume the next day, never switch accounts for it.
5. **One wedding bigger than one free Drive (15 GB):** possible only by spilling over (point 2) or a
   bigger Google plan; the up-front check (point 1) says so before the upload starts.

Size: about 4 days (space check via Drive `about.storageQuota`, spill-over, alerts, Photos panel line).

## 6. More design and branding options for studios (owner request, 2026-11-29)

Everything a couple or guest sees should advertise the studio. Adds to items 31–39 above. All of these follow one
rule: the studio chooses from a curated set that always looks good, so no gallery can look broken.

| # | Feature | What the studio controls | Size |
|---|---|---|---|
| P1 | **Brand kit** (Settings) | Logo for light and dark backgrounds, brand colour, a font pair from 6 curated pairs, tagline. Used by galleries, guest pages, quotation PDF, QR posters and emails. | 3 days |
| P2 | **Gallery cover designs** | 5 cover layouts (full-bleed photo, split, framed, centred title, film strip), couple names and date in the brand fonts, cover photo and focal point. | 4 days |
| P3 | **Welcome note** | A short thank-you from the studio at the top of the gallery, with the photographer's name and signature image. | 1 day |
| P4 | **Gallery layout choices** | Grid, masonry or full-width story; photo spacing; light or dark page. | 3 days |
| P5 | **Studio card and "Book us"** | End-of-gallery card: logo, Instagram, WhatsApp, Google rating, optional "packages from" and an enquiry button. | 1.5 days |
| P6 | **Promo banner (optional)** | One line the studio writes, e.g. "Pre-wedding shoots: 10% off for wedding guests", with a button to Enquire. Off by default; never a gate. | 1 day |
| P7 | **Highlights film** | A YouTube or Vimeo film at the top of the gallery. | 0.5 day |
| P8 | **Branded share previews and story frame** | Items 34 and 35, using the brand kit. | (in 34–35) |
| P9 | **Studio web address and short gallery links** | `aanganstudio.studioslate.in/priya-arjun` (item 32) with a studio-chosen slug. | 2 days |
| P10 | **Branded print kit** | Item 38, in the brand fonts and colours, A4 and table-tent sizes. | (in 38) |
| P11 | **Public profile** | Item 30, built from the brand kit, with collections picked from galleries. | (in 30) |

Order: P1 first (everything else reads from it), then P2, P3, P5, P7, P6, P4, P9.
