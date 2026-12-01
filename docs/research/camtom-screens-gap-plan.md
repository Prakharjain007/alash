# Plan: what to take from CAMTOM's app screens

Written 2026-11-29 from 20 screenshots of CAMTOM's studio app (Dashboard, Calendar, Overview, Community, Settings, Gallery Settings, Watermark, Drive, WhatsApp credits, Payout, Message templates, Public profile, Payment QR, Hard-disk storage, Reports), checked against our code on the same day.
It complements `camtom-usp-strategy.md` (positioning and build order) and doesn't repeat its items.

**Status:** a proposal. Nothing below is built. Sizes are rough developer-days for one person, including tests.
**Rule:** we take ideas, never their name, wording, icons or blue multi-coloured look. Everything is redone in Oxblood Editorial Luxury.

## The short version

CAMTOM's biggest lesson isn't a feature. It's **customisation with studio-wide defaults**: one Gallery Settings page sets watermark, downloads, deadlines, expiry and selection buttons for every new gallery, and each gallery can still override them. We have most of these switches, but only inside each gallery, so a studio sets them again for every wedding.

Second lesson: **small conveniences around money and messages**: editable message templates with `{name}`/`{balance}` tags, a printed signature on documents, reusable UPI QR codes, and a reports hub with date ranges.

- **Wave A (about 6 weeks with the second batch):** gallery defaults, a real watermark designer, selection button modes, message templates, signature and numbering, calendar layers, global search, Drive storage meter; then (section 5) a terms library, function notes on documents, crew fee and brief per assignment, a galleries list, client source, and booking page polish.
- **Wave B (1.1, about 2.5 weeks):** reports hub, more Overview figures, dashboard layout, reusable payment QRs, messaging switches and usage, "What's new".
- **Needs your decision:** studio-level profit, hard-disk tracker, client birthday/anniversary wishes, WhatsApp credit packs, task priority and templates (O5).
- **Skip:** community marketplace, freelancer mode, dark theme, languages, public profile, paid downloads and payouts, walk-in billing.

---

## 1. Screen by screen: what they have and where we stand

| Their screen / feature | What's good about it | Us today | Verdict |
|---|---|---|---|
| **Gallery Settings (defaults for new galleries)** | One place; clear note that existing galleries keep their own settings | Per-gallery toggles only (`gallery.watermark`, `guest_downloads`, `screenshot_protection`…) | **Build (A1)** |
| **Selection buttons**: Select+Favourite+Reject / Select+Reject / Select+Favourite / Only select | Simple albums don't need three marks | Always Selected / Important / Remove | **Build (A2)** |
| **Default selection deadline** (days) and **album deletion** (days) | Set once | Deadline set per gallery; validity fixed at 1 year / plan limit | **In A1**, capped by plan limits |
| **Watermark designer**: logo upload, size, offset, opacity, 9-position grid, landscape vs portrait, preview on your own photo | Studios care a lot about how their brand looks | On/off, studio name as text | **Build (A3)**, still applied on the fly (no stored copies) |
| **Gallery branding**: app banner (landscape) + square icon | Branding on the guest app | Gallery themes, studio logo | Add a banner image to themes **in A1** (small) |
| **Download permission**: off / free / paid | Clear 3-way choice | Off / on per audience, download sizes (Wave 1) | Keep; **paid stays out** (their most-hated client feature) |
| **Guest registration fields** (name, mobile, email) | Studio picks what to collect | Owner decided D1: lighter gate + opt-in contact tick box | **Skip**, conflicts with D1/D4 |
| **Strict Instagram follow** gate | Growth for the studio | Optional follow prompt, no gate (D4) | **Skip the gate** |
| **Default upload quality** (HD/2K/4K/Max/Original) | Needed because they serve from Drive | Fixed 400/2048 web copies + original from Drive; 1080/2048/original download sizes | **Skip**; ours is automatic, say so in marketing |
| **Drive storage meter**: used of total, "photos you can still upload", % full, change-Drive warning | Stops the "Drive full" surprise mid-upload | Drive connection status only | **Build (A8)** |
| **Message templates**: types (payment reminder, payment received, bill, gallery sharing, booking to client, booking to team, team payment, client message), several variants each, tag chips, live preview | Studios want their own tone; saves typing | Fixed message texts in code | **Build (A4)** |
| **Business document signature** on invoices, quotations, receipts, order forms | Looks official in India | None | **Build (A5)**; an image printed on the PDF, not an e-sign |
| **Document numbering & prefixes** for bills, quotations, orders, receipts | Studios keep their old series | Invoice and receipt prefixes + next number exist | **Extend in A5** to quotations and orders |
| **Calendar layers**: Events, Orders, Payments, Birthdays, Schedules, Freelancer, Deliveries, Tasks, Reminders; Hybrid / List / Counts views; upcoming list beside it; full screen | One place to see everything due | Bookings and functions only | **Build (A6)** without birthdays/freelancer |
| **Global search** (customers, orders, bills, files) at the top of the dashboard | Fast at the desk while a client is on the phone | Per-list search only | **Build (A7)** |
| **Quick actions as a numbered chain** (Add customer → Quotation → Order → Receipt → Gallery → Bill) | Teaches the workflow to new studios | Get-started checklist + "Needs attention" | **Borrow the idea** into the get-started card (part of A7, 0.5 day) |
| **Profile completeness**: "0 of 5 done" chips (name, logo, contact, address, bank/UPI) | Gets details onto quotes and bills | Get-started checklist | Add the missing items (UPI, address) to our checklist, **in A7** |
| **Customise layout** of the dashboard | Each owner sees what they use | Fixed Today page | **B3** |
| **Overview** with date filter: revenue, expenses, net profit, outstanding; quotation conversion (sent → booked); billing paid/pending/overdue; task completion; orders received vs pending; customers new/repeat/leads/converted; team payments; last 6 months; top overdue invoices | Answers "how is my business doing" | Today page with trends and unpaid invoices | **B2**, except net profit (decision O1) |
| **Reports hub**: Orders, order events, monthly summary, customers, customer payments, dues, leads, bills, quotations, expenses, team, team payments, team earnings, tasks; date range, totals row, export, import | One place for the CA | Excel exports scattered across pages | **B1** |
| **Payment QR codes**: reusable, named, fixed-amount UPI QRs | Shared over WhatsApp for advances | UPI QR on invoices is planned (USP item 2) | **B4**, a small add-on to that |
| **WhatsApp settings**: auto-send on/off, "notify on every upload", credit balance, credit packs | Studio controls cost | Off switches exist for beta; no usage view | **B5** switches + usage; packs wait on O4 |
| **Help, contact support, version & what's new** | Trust and self-serve | Help pages partly | **B6** "What's new" panel + help links |
| **Terms library, instructions/notes library** | Reusable text | T&C on billing profile | Fine as is; a notes library is optional (B, 1 day, only if asked) |
| **Photos data management**: hard disks with name, type, capacity, used, purchase/retire date | Studios lose track of RAW disks | None | **Decision O2** |
| **Birthdays and wishes templates** | Repeat business | None | **Decision O3** |
| Community (gear rental, find freelancer, tips, poses, AI prompts) | Engagement | — | **Skip**: a marketplace is a different product |
| "I work as Studio / Freelancer", Freelancer bookings | Freelancer view | Crew are never users (rejected) | **Skip** |
| Theme (dark), Language | — | One identity, English only | **Skip** |
| Lock software access | App lock | Billing passcode | **Skip** |
| Public profile with stats, tabs, profile score | Mini website | Portfolio removed 2026-11-12 | **Skip** |
| Payout details (bank account for paid-download earnings) | — | No paid downloads | **Skip** |
| Coming soon: lead form builder, equipment, walk-in daily billing, AI culling, AI assistant | — | Enquire leads exist; sharpness scores exist | Watch only; walk-in billing doesn't fit wedding studios |

### UI lessons (structure, not looks)
- **Say what a default does.** Their "galleries you already have keep their own settings" line prevents confusion. Use the same honesty in A1.
- **Every settings row has a one-line description.** We mostly do this; keep it strict.
- **Choice cards with a picture of the result** (selection button combos, 9-position grid) beat dropdowns. Use them for A2 and A3, in our card style.
- **Don't copy their navigation.** 25 flat sidebar items plus 5 top tabs plus a dashboard grid that repeats the sidebar is their weakest UI. Our grouped sidebar (Weddings · People · Money) is better.
- **Empty states with a next action** ("No events this month" + Add) are good; we already follow `PAGE_ARCHITECTURE.md`.

---

## 2. Wave A: customisation and conveniences (about 2.5 weeks)

| # | Feature | What we build | Fits the code because | Size |
|---|---|---|---|---|
| A1 | **Gallery defaults** in Settings | New `gallery_defaults` on the studio: watermark on, guest/client downloads, screenshot protection, face search on, selection deadline days, validity days (capped by plan), selection buttons (A2), theme + banner. New galleries copy them; existing ones untouched. "Apply to all live galleries" button with a confirm. | Gallery columns already exist; this only seeds them in `gallery/service.create`. | 3 days |
| A2 | **Selection button modes** | Per gallery: Selected only / Selected + Remove / Selected + Important / all three. The client gallery hides unused marks; reports and Drive export skip empty folders. | Marks are one enum in `gallery_picks`; the mode is one gallery column. | 1.5 days |
| A3 | **Watermark designer** | Upload a logo (PNG), choose position (9-grid), size %, margin, opacity, and text or logo. Live preview in the browser on a photo the studio picks (stays in their browser). Stored as settings; `/img` applies it on the fly; the cache key carries a watermark version so a change refreshes the CDN. | `gallery/images.py` already draws the text watermark (hard rule: never stored copies). | 4 days |
| A4 | **Message templates** | Settings, Messages: types (payment reminder, payment received, invoice sent, quotation sent, gallery shared, selection reminder, booking to crew); several named variants each; tag chips (`{client_name}`, `{balance}`, `{upi_id}`, `{studio_name}`, `{gallery_link}`, `{function_date}`…); live preview. Used for WhatsApp click-to-chat and email. Meta-approved templates for automatic sends stay fixed (Meta must approve each text). | Click-to-chat links already exist for crew and sharing. Tags read the region (₹ vs $). | 3 days |
| A5 | **Signature and numbering** | Upload a signature image per billing profile, printed on quotation, invoice, receipt and order PDFs. Add prefix + next number for quotations and orders. | Billing profiles already hold `invoice_prefix`, `receipt_prefix`; `pdf.py` already draws the letterhead. | 1.5 days |
| A6 | **Calendar layers and list view** | Toggle chips: functions (Query/Booked/tentative), payments due, task due dates, selection deadlines, gallery expiries. Month / list views and a "next 7 days" list beside the month. | `GET /calendar` gains optional kinds; data already exists in billing, CRM and gallery tables. | 3 days |
| A7 | **Global search + workflow strip** | ⌘K / top-bar search over clients, bookings, invoices, quotations and galleries (studio-scoped, `ILIKE` on names, phones and numbers). Get-started card shows the numbered flow (client → quotation → booking → receipt → gallery → invoice) and adds UPI and address to the checklist. | Each list already has its own search query; this is one API that unions them. | 2.5 days |
| A8 | **Drive storage meter** | Settings, Drive: used of total, "about N photos left", warning at 85% and on the Today page; note that changing Drive affects existing galleries. | `about.get(fields=storageQuota)` should work with `drive.file`; verify with live credentials. The quota-pause path already exists. | 1 day |

**Wave A total:** about 19.5 days. No new services or monthly cost.

## 3. Wave B: 1.1 (about 2.5 weeks)

| # | Feature | What we build | Size |
|---|---|---|---|
| B1 | **Reports hub** | One Reports page (Money group): bookings, monthly summary, client payments, client dues, invoices, quotations, expenses, crew payments, leads, tasks. Date range, totals row, Excel export. Reuses `features/exports`. Import = the CAMTOM importer from the USP plan. | 4 days |
| B2 | **More business figures** | On Today/trends: quotation conversion (sent → booked, value), invoices paid/pending/overdue, top overdue invoices, new vs repeat clients, leads → booked, crew owed vs paid. Date filter. | 3 days |
| B3 | **Dashboard layout** | Hide and reorder Today sections per user (saved on the user, not the browser). | 1.5 days |
| B4 | **Reusable payment QRs** | Named, fixed-amount UPI QRs ("Advance ₹25,000"), share or print. India only; hidden for US studios. Builds on the invoice UPI QR. | 1 day |
| B5 | **Messaging switches and usage** | Per studio: auto-send gallery links on/off, "message guests on every upload" on/off (off by default: each is a paid template), messages sent this month and their cost. | 2 days |
| B6 | **What's new and help** | A "What's new" panel from a changelog file, help links per page, version shown in Settings. | 1 day |

**Wave B total:** about 12.5 days.

## 4. Decisions for the owner

| # | Question | Recommendation |
|---|---|---|
| O1 | **Studio-level revenue − expenses ("net profit")** on Overview? "Profit per wedding" is rejected scope. | Allow a **studio-level** month view only (revenue received minus expenses). Keep per-wedding profit out. |
| O2 | **Hard-disk tracker** (which wedding's RAW is on which disk, capacity, retire date)? | Yes, in 1.1 as a light list on the booking (2 days). Cheap and loved by studios with many disks, but not V1. |
| O3 | **Client birthdays and anniversaries** with wishes? | Later. Needs extra personal data and a WhatsApp template per message. An anniversary reminder from the wedding date we already have is enough for now (task on the Today page, studio sends by click-to-chat). |
| O4 | **WhatsApp credit packs** (studio prepays for studio-initiated messages)? | Decide with pricing. Show usage first (B5); add packs only if the yearly plan can't absorb the cost. |

## 5. Second batch of screens (quotation, booking, lists, forms, flipbook)

Added 2026-11-29 from 20 more screenshots: the 4-step quotation wizard, the 6-step booking wizard, the bookings list, the new customer and new task forms, the e-album flipbook, the all-in-one QR, the galleries list and the create-gallery form.

| Their screen / feature | What's good about it | Us today | Verdict |
|---|---|---|---|
| **Quotation wizard** (business header with "Update profile", number prefix + number, quote date, valid-until date, optional dates, service groups with reorder, discount, extra charges, tax %, sticky total bar, Save draft) | Clear steps, total always visible | Quotation maker in one large autosaving window, sections, validity, discount, GST presets | **Keep ours.** Borrow the **sticky total bar** for phones (part of A12) |
| **"Set quotation total, system spreads it across items"** | Studios think in one price | One package price for the event (owner decision 2026-11-11) | **Already covered** by our package style |
| **Terms: pick from library + add custom term + reorder** | Different terms for different clients | T&C fixed per billing profile, frozen when sent | **A13**: a terms library; each quotation picks and orders its terms (default = profile's) |
| **Booking wizard, 6 steps** (Overview → Functions → Services → Team brief → Agreement → Review) | Guides beginners | One booking page, faster for regulars | **Don't copy the wizard.** On phones, add a section jump bar (part of A12) |
| **Advance with payment mode chips** (cash / online / cheque / other) | One tap | Advance recorded at "Mark as booked" | Check that mode is chips, not a dropdown (polish) |
| **Per-function client notes "include in quotation/PDF" + notes library** | Same instructions every wedding ("Bride ready by 4 pm") | `functions.notes`, not printed | **A14**: print chosen function notes on the quotation and order PDF; snippets library shared with A13 |
| **Team brief: pay + instructions per assigned member** | One place for what each person earns and does; feeds team payments | Crew rate on the master list only | **A15**: fee and brief per assignment (default = crew rate), in the crew WhatsApp share and crew payments. Crew stay non-users |
| **Private admin notes** (never shown to client or team) | Office notes | `orders.notes` | Label it "Private: only your team sees this" (polish) |
| **Review step: blocking list of missing things** | Catches mistakes | Clash warnings | **Part of A12** as **non-blocking** hints ("1 function has no date", "No crew on Haldi"). Never block: tentative dates are normal |
| **Internal profitability matrix** (revenue, overheads, team payouts, margin per booking) | — | Rejected scope ("profit per wedding") | **Skip** |
| **Bookings list**: stat cards (count, projected, received + outstanding), date filter, **team member filter**, list/grid, calendar button | Answers "what is Rahul shooting?" | Bookings list with search and stage | **A12**: crew filter + a small totals strip |
| **New customer**: company, status, type (individual/corporate), **source** (walk-in, Instagram, referral…), alternate contacts | Source shows where business comes from | Name, phone, email, city, address, notes | **A16**: **source** (studio-editable list) and optional company. Skip status (enquiry pipeline is rejected; leads live in Leads). Wedding contacts stay as POCs |
| **New task**: custom type and status, priority, effort hours, several assignees, observer, link to order, **save as template** | Repeatable checklists | Title, notes, due date, reminder, one assignee, client/booking link | **Decision O5**: priority is cheap; templates risk becoming the rejected production tracker |
| **E-album flipbook**: name, client phone, date, album size, background music, front/back cover, first/last single pages, middle pages, **split 12×36 spreads into two pages**, guidelines panel | Clear upload rules; spreads handled automatically | Not built (USP plan item 10) | **Build later as planned**, with the split toggle and the guidelines. **No music library** (licensing risk); allow the studio's own MP3 with a "you must own the rights" note |
| **All-in-one QR**: QR with Download → Print → Display steps, list of active events, Add gallery | Explains itself | Studio QR built (Wave 1) | Add the 3-step explainer and a print-ready poster (0.5 day, polish) |
| **All galleries list**: stats (galleries, photos, active), **status tabs** (Uploading, Ready, In selection, Completed), filters by created or event date, photo and guest counts | One place to see every gallery's state | Galleries live only inside each booking | **A17**: a Galleries page in the Weddings group |
| **Create gallery form**: Drive usage on top, name + date, every control on one page | Defaults visible at creation | Gallery is set up from the booking | Covered by **A1 + A8** (show the Drive meter where uploads start) |

### Additions to Wave A

| # | Feature | What we build | Size |
|---|---|---|---|
| A12 | **Booking page polish** | Non-blocking "missing details" hints on save, a section jump bar and sticky total on phones, crew filter + totals strip on the bookings list. | 2 days |
| A13 | **Terms library** | Settings, Billing: named terms. A quotation picks and orders them (default = the profile's terms); frozen when sent, as today. | 1.5 days |
| A14 | **Function notes on documents** | "Show on quotation and order" tick per function note; reuses the A13 snippet library. | 1 day |
| A15 | **Crew fee and brief per assignment** | `fee_paise` and `brief` on the crew assignment (default from the crew rate); shown in the crew WhatsApp share; crew payments total from assignments. | 2 days |
| A16 | **Client source and company** | Optional `source` (studio list: Instagram, referral, walk-in, website…) and `company`; source shows in B2 ("where bookings come from"). | 1 day |
| A17 | **Galleries list** | All galleries with status tabs (Uploading, Ready, In selection, Selection done, Expired), photo and guest counts, search, date filters. Studio-scoped, paginated. | 2 days |

**Wave A with these:** about 29 days.

### One more decision

| # | Question | Recommendation |
|---|---|---|
| O5 | **Task priority and task templates?** CAMTOM has types, statuses, priority, effort hours, observers and templates. The production tracker is rejected scope. | Add **priority** (low / normal / urgent) and **several assignees** only. No custom statuses, effort hours or templates: that's the production tracker. |

## 6. Suggested order

1. A1 → A2 → A3 (one settings area, biggest "this is my brand" win; fits USP Promise 2).
2. A4 + A5 + A13 + A14 (documents and messages; fits Promise 3 "does the chasing").
3. A15, A17, A12, A16.
4. A6, A7, A8.
5. Then the USP plan's items 1–5, then Wave B.
