# CamTom: weak points we can use

Written 2026-11-30 from a hands-on walk through the CamTom Windows app (beta 3.2.112) on the owner's test account ("Random Studio", Free plan, no client data in bookings or billing).
This complements `camtom-screens-gap-plan.md` (what to **copy**) and `camtom-usp-strategy.md` (positioning). This file covers where they are **weak**.

**Screens walked through:** Dashboard, Calendar, Overview, Community (top level only), Settings (every section), Plans & Pricing, Customers + Add Customer, Quotation wizard (all 4 steps), Booking Engine (all 6 steps), Bill wizard (all 4 steps), Gallery Settings, Create gallery, Team access roles, Storage/Drive, Lock, WhatsApp credits, Services/Work types, Task management, Photos data (hard disks), Freelancer bookings, Reports, Payment QR, Instructions library.
**Added on a second pass (owner confirmed no photos):** All galleries, E-Albums, All-in-one QR, Public profile (see section 11).
**Guest side:** checked with an empty test gallery (section 12). **Not opened:** Community content, Expenses, Payment receipts, Team Members list, Refer & earn, Download history.

---

## 1. Records don't connect (the biggest gap)

| What we saw | Why it hurts the studio | Our edge |
|---|---|---|
| Quotation, Booking and Bill each start with a blank "Customer name / Mobile / Address" form | The same family gets typed 3 times; spellings drift | One wedding record: client → booking → functions → quotation → invoice → gallery |
| Creating a gallery asks only "Event / Couple name + date" and isn't linked to a customer or booking | You can't see a wedding's money, dates and photos in one place | The gallery belongs to the wedding |
| *Corrected in section 13:* a quotation's menu does have **To Order** and **To Bill**. It carries over the customer, events, services and total, but **loses the venue**, and the quotation has no versions | The quote and the booking drift apart after conversion | "Mark as booked" fixes the agreed quotation version |
| Booking makes you click "Save Customer to Database" in the middle of the wizard | Breaks the flow | The client is created inline |

**Pitch:** "One wedding, one page. Type the family once."

## 2. Flow friction and data-loss risk

- **The booking takes 6 steps** (Overview → Functions → Services → Team Brief → Agreement → Review). Missing fields only show up on the last step ("Action Required to Proceed").
- **The Quotation and Bill wizards close without warning** and drop everything typed. Only the Booking wizard asks "Leave Booking Engine?". It's inconsistent.
- **The Quotation wizard lets you reach "Finish" with no customer at all.**
- **You have to pick a date before you can add a team member to a function.** No dates-to-be-decided or tentative state was seen.
- **No date or crew clash warning was seen.** *Not verified: the account has no crew, so it couldn't trigger.*

**Pitch:** "Bookings that autosave, with clash warnings as you type."

## 3. Polish and bugs (UI quality)

- The **Review step showed a "Healthy margin" badge at 0% profit.**
- **The studio name shows as "Studio Name N/A"** in the Booking Engine, while the Quotation wizard shows it correctly.
- **The Plans page is cut off on the right at 1366 px**, and you can't scroll it sideways. One plan card is unreadable.
- **Mobile wording on desktop:** "swipe sideways to view complete details". The date pickers are Android-style, so it reads like a phone app stretched to fit a PC.
- **Technical wording:** "No quotations are available on the server".
- **Duplicate primary buttons:** "Create from Scratch" and "Create New Quotation" sit on one empty page and do the same thing.
- **Out-of-date tax label:** "Tax (GST / Service Tax)". Service tax ended in 2017.
- **Slow, laggy scrolling:** several clicks landed on the wrong card. The back arrow sometimes needs two clicks.
- **Navigation is a grid of tiles.** Every sub-page is full-screen with only a back arrow, so the sidebar disappears and there's no breadcrumb.
- **Generic blue SaaS look** with multi-coloured icon tiles everywhere. Nothing premium or wedding-specific about it.

**Pitch:** a calm, premium, editorial product. Our design identity is the contrast.

## 4. GST and getting paid

- **Bill GST:** you pick Plain / GST / TDS, then a **single "Tax %" field**. The form showed no CGST/SGST/IGST split, no place of supply, no SAC code and no inclusive/exclusive switch. *We didn't check the PDF.*
- **No online payment link.** The bill prints bank/UPI details, and "Payment QR" makes static UPI QRs. Someone has to match every payment to its bill by hand.
- **Ours:** GST presets (inclusive/exclusive), Razorpay orders with verified webhooks, and receipts that update the balance on their own.

**Pitch:** "Send a bill, get paid online, and the balance updates itself."

## 5. Storage and delivery

- **All galleries live on one Google Drive** (the meter showed a 15 GB free account). The app warns that **changing the Drive breaks existing galleries**.
- **Default upload quality is "HD", 1500 px at about 500 KB.** Higher settings cost the studio's own Drive space. Guests see photos served from Drive, not from a CDN.
- **"Apply Watermark to Uploads"** bakes the watermark into stored copies.
- **Ours:** web copies on R2 behind a CDN, so galleries are fast on 4G. Drive keeps only the originals, and a Drive change never breaks a gallery. Watermarks are applied on the fly.

**Pitch:** "Galleries that open fast on any phone, without filling your Drive."

## 6. Pricing is split into pieces

- **Separate modules:** Photo Selection, CRM, Face AI, E-Album and the TOM AI Assistant are each sold separately. Plans seen: ₹299/month (selection), ₹999/year (selection), ₹1,999/year (selection + Face AI), all + 18% GST.
- **2 devices included**, then **₹199 + GST per extra device**.
- **Odd plan matrix:** the ₹999/year plan *drops* 24×7 WhatsApp support, which the ₹299/month plan includes.
- **WhatsApp credits:** ₹1 + GST per message, prepaid in packs. "Notify on every upload" spends credits quickly.
- **Free galleries carry CamTom's name, logo and colours.** White-label is paid.

**Pitch:** one plan with everything, no per-device fees, and guest-first WhatsApp so most messages are free. Our pricing isn't final, so keep "no device limits" and "no message credits for guest replies" as the anchor.

## 7. Privacy (DPDP)

- **Face search is a single switch** ("CATEYE-AI"). No consent screen, retention note or selfie-deletion promise was seen when setting it up. *We didn't check the guest-side flow.*
- **Guest registration collects the mobile number by default.** You can also turn on a forced "Strict Instagram follow" gate.
- **Screenshot blocking only works in their mobile app.** Web links can't block screenshots, and the app says so.

**Pitch:** consent first, the selfie is deleted right after matching, and faceprints are deleted when the event expires. Write it down as a trust page.

## 8. Where they're heading (watch list)

"Coming soon" on their dashboard: **AI photo culling, Leads (form builder), Equipment management, Studio daily billing, Daily billing reports, the TOM AI voice/text assistant.**
Culling and leads are the ones that collide with us. Culling is our name's origin, so ship our story there first.

## 9. Strengths to respect (don't attack these)

- Ready-made team roles: Studio Manager, Sales & Front Desk, Accountant, Photographer, Photo Editor, View Only, Freelancer. Access is set per section (13 sections).
- A big reports hub (orders, customer dues, bills, expenses, team payments/earnings, tasks) with export and import.
- Excel import/export on the lists. That's a fast way in for studios coming from spreadsheets, and we should match it for clients and bookings.
- A services catalogue with cost, selling price and profit, plus a library of instructions and terms.
- An Overview page with revenue, expenses, outstanding and conversion figures.

## 10. What to do with this

1. **Marketing:** build the comparison story around sections 1, 4, 5 and 6: one wedding page, online payment, fast galleries, one plan. Never name or show CamTom.
2. **Product guardrails** (cheap, and they keep our lead): autosave or a leave-warning on every long form; inline validation on each step, not at the end; a correct GST split on invoice PDFs; a Plans page that works at 1366/768/375 px.
3. **Close the gap on their strengths:** Excel import for clients and bookings (new; not in the existing gap plan). Role presets and the reports hub are already planned.

## 11. Galleries, e-albums, QR and public profile (second pass)

| Screen | What we saw | Weak point | Our edge |
|---|---|---|---|
| **All galleries** | List with tabs All / Ready / Completed / Uploading / In selection; columns for event ID, event date, couple name, status, total photos, total guests; three counters at the top (galleries, photos, active projects) | Galleries live on their own and aren't grouped under a client or booking (same as section 1) | Galleries sit inside the wedding, next to its money and dates |
| **E-Album flipbook** | Their own banner says the flipbook is still being reworked ("more realistic flipbook… in a few days"; for now, share or print by QR). The form asks for album name, client mobile, event date, size (12×18), an optional MP3 under 2 MB, then the studio uploads finished spreads named 01, 02… | Not finished, by their own admission. It needs pre-designed spreads; there's no layout help | If we ever do albums (not V1), the bar is low. For now, call it a known gap of theirs, not a feature to chase |
| **All-in-one QR** | One studio QR. You add galleries to it by hand, and guests scan, register, then choose an event | Guests choose from a list of events, so every active event is visible to anyone who scans | Our Studio QR makes guests search by the couple's name instead of seeing a list. Say "your other clients' events stay private" |
| **Public profile** | Tabs About / Photos / Videos / Team / Reviews, a profile score, contact and social cards. The editor has 8 steps (Details, Media, Contact, Specialization, Social, Packages, Stories, Team). The address is on their domain (`pt.camtom.in/<handle>`). The name and tagline also print on quotation, bill and order PDFs | It showed the placeholder "Photography Name" even though the studio is named in Settings. **Profile packages are typed again** and aren't reused from the services catalogue or quotation packages. The Enquire button just opens WhatsApp: no lead lands in their CRM (Leads is "coming soon"). The page lives on CamTom's domain | One studio profile feeds documents and the public page; packages come from Settings, Packages; an enquiry becomes a client record (if/when the public profile ships, per O-decisions) |

## 12. Guest side (checked 2026-11-30 with an empty test gallery, "Claude Test Gallery", at 375 px)

**Studio side when a gallery is created**
- A confirm dialog warns that **"Some permissions may not be changeable later."**
- Face search can't be switched on without the paid Face AI module.
- Each gallery gets **four separate share links, each with its own QR**: a Photo Selection link, a Full Event Gallery link (every guest sees everything), a "VIP" link with no registration (the only one with an optional password), and a **raw Google Drive link to the whole folder**.
- The panel says "Anyone with this link can select photos." **There's no PIN on the selection link.**
- Access Details has a **"Download Excel Data"** button that exports the guest list, phone numbers included.

**Guest gallery link (browser)**
- It's a **Flutter web app**. `main.dart.js` alone is **about 7.4 MB uncompressed**, plus Firebase SDKs and about 8 MB of decoded assets in total. **Nothing draws for several seconds:** a black screen, then a cover page. That's heavy for a low-end Android on 4G.
- Cover → "View Gallery" → a **sign-up sheet asking for name and mobile**, and "Powered by CamTom AI" stays visible.
- The sheet has **no consent text, no privacy note and no reason given for needing the mobile number** ("For safety, only guests of this event can see them"). We didn't submit it, so we don't know whether an OTP follows.

**Selection link on a phone (the worst screen)**
- An **unstyled HTML page with broken images** (alt text shows: "CamTom App", "CamTom Preview").
- An "OPEN" button sends the client to **install the CamTom app**. A pre-ticked box allows "copying the event details to the application".
- **A red warning in Hindi and English** says that if the login page asks for Event ID and date, tap OPEN again. In other words, the app hand-off is known to fail.
- The studio panel confirms it: *on a mobile phone the client must install the CamTom app to select photos*. Only PCs and tablets work in the browser.

**What this means for us (the strongest pitch we have)**
- **"Your family picks photos in WhatsApp's browser. No app, no Event ID, no second try."** Our selection works in any phone browser.
- **"Opens in seconds on any phone."** A light page with CDN images, against a 7 MB+ app download.
- **"Consent first, one private link with a PIN."** We don't hand out four links, a raw Drive folder or a guest phone-number export.
- **Guardrail:** keep our gallery and selection pages small. Put a JS budget on the guest routes, e.g. check in CI that the first load stays under about 200 KB, so the pitch stays true.

**Test data left behind:** the empty gallery "Claude Test Gallery" (Event ID 72RA3) is still in the CamTom account. Delete it from All galleries when you're done.

## 13. Deep test: customer → quotation → booking → clash → calendar (2026-11-30)

Run end to end with test records: customer "Claude Test Client", crew "Claude Test Crew" (freelancer photographer, ₹5,000/day), quotation Q2026NOV2, and two bookings on **15 Dec 2026** with the same crew.

### How it hangs together

| Link | Works? | Detail |
|---|---|---|
| Customer → quotation | Yes | Starting from the customer's Quotations tab pre-fills name and phone |
| Quotation → booking ("To Order") | Partly | Customer, events, services and total ₹1,50,000 carry over. **The venue is lost**: it wasn't saved on the quotation at all and is missing from its PDF |
| Booking → quotation status | Yes | The quotation flips to "Booked" by itself |
| Quotation → customer status | **Wrong** | Saving a **draft** quotation moved the customer to "Quotation Sent", though nothing was sent |
| Crew day rate → booking cost | **No** | The crew's ₹5,000/day isn't pulled into the Team Brief, so the "Internal Profitability Matrix" shows **100% margin, "Healthy margin"** |
| Booking → calendar | Yes | Both events show on 15 Dec and the side panel lists the team |
| Booking → gallery | **No** | Galleries are still separate (section 1) |

### New customer onboarding

- **Only the name is required.** Phone is optional, so a customer can exist with no way to contact them. Email is validated, but the "Invalid email" error **stays after the field is cleared**.
- **The status has 12 manual stages** (New Lead, Contacted, Follow-up, Qualified, Quotation Sent, Negotiation, **Booked *and* Order Booked**, Active, Completed, Repeat Customer, Lost). Some overlap, and one changes by itself, wrongly (see above).
- **No wedding info on the customer:** no wedding date, couple names or event type. Extra contacts can be added (name, phone, email, relation), which is close to our POCs.
- **The detail page has tabs for Payments, Orders, Quotations and Bills,** and a "Customer Portal: coming soon" card. There's no gallery tab.

### Quotation maker

- **The event name was replaced.** I typed "Wedding" and it saved as **"Pre-wedding Shoot"**, apparently swapped in from the suggestion list. The PDF and the booking carry the wrong name.
- **The venue typed on the event isn't saved.** The PDF's "Venue / Services" column shows only services.
- **Inconsistent totals.** "Make Final Total" spreads ₹1,50,000 backwards, so the summary shows **Subtotal ₹1,37,118.64** (paise on a quote), while every line item and the event total still show **₹0**.
- **Discount is ₹ only**, with no % option. Tax is one "GST / Service Tax %" line on the PDF: no CGST/SGST split and no GSTIN.
- **The quote is wizard-only:** 4 steps, no live preview beside the form. "Preview PDF" opens a separate screen. The design editor is good, though: templates, page settings, and sections you can add and reorder.
- **Free plan stamp:** the PDF footer reads **"FREE VERSION OF CAMTOM.IN"**.
- **Sharing = save a file.** The share icon opens a Windows "Save As" dialog. There's no link for the family, no accept or ask-for-changes, and no WhatsApp send from the quotation.
- **No versions.** The actions are View PDF / Update / To Bill / To Order / Duplicate / Assign to Team / Delete. "Update" overwrites the quote. Status is manual (Draft, Sent, Hold, Booked, Updated, Rejected), and the number started at **2** on an account with no quotations.

### New booking onboarding

- **6 steps.** Errors only appear on the last one. The Review header says **"Booking Confirmed"** before you've saved.
- **The studio's name shows as "Studio Name, N/A"** on the booking's business card, in every booking.
- **Dates:** a function needs a date before crew can be added. There's **no date-to-be-decided and no tentative/enquiry stage.** Order statuses are Awaiting, In Progress, Complete, Cancelled by Client, Cancelled, Postponed, Shoot Done and Post Production.
- **The payment schedule exists** (custom reminders), and the advance has a mode (cash/online/cheque/other).
- **After saving**, a "Share Booking Confirmation" dialog offers WhatsApp messages to the customer and to each crew member, plus the order PDF. That's a **real strength.**

### Event clash and crew clash

| Check | Present? | How it shows |
|---|---|---|
| **Crew clash** | **Yes, a warning, not a block** | In the crew picker, a small red line under the name: *"Already booked no start time: Pre-wedding Shoot (Claude Test Client - 15 Dec 2026)"*. Once added, the crew chip turns red with "BOOKED ELSEWHERE" |
| **Date clash** (same date, another booking) | **No** | Picking 15 Dec for booking 2 showed nothing. Nothing warns that the studio, or even the same client, already has a booking that day |
| Clash on the Review step | **No** | Review said "Booking Confirmed" and listed no clash |
| Clash on the calendar | **No** | 15 Dec shows "All: 2" with both events, and no conflict mark. The side panel lists the team per event but doesn't flag the double-booked crew |
| Time-aware clash | **Unclear** | The message says "no start time". It may compare times when they're filled; not tested |

### Calendar

- **Layout:** month grid with Hybrid / List / Counts views and filters (Events, Orders, Payments, Birthdays, Schedules, Freelancer). An event panel shows customer, event, date, time, duration, address, contact and team, with Update Order / View Full / Manage Client / Notify on WhatsApp.
- **"Upcoming Events" is really "this month":** in November it said "No events this month" while bookings existed in December.
- **No tentative state and no clash mark.** The day cell's colour bars don't say which events are booked or pencilled in.
- **"+ Add Event" did nothing** when clicked, twice.

### Where we win (take these to the product and the pitch)

1. **Clash warnings at every step:** when the date is picked, in the crew picker, on the review/save step, and as a mark on the calendar. Theirs is one small red line in one dialog.
2. **Dates to be decided and tentative dates** with the Query → Booked stages. They have neither.
3. **A quotation that keeps what you typed** (event names, venue). Totals match line by line; discount in % or ₹; GST split; and a share link the family can accept, with versions frozen when sent.
4. **Statuses that update themselves correctly.** Theirs moves a client to "Quotation Sent" on a draft.
5. **Copy their good parts:** WhatsApp confirmations to client and crew after booking, a payment schedule on the booking, crew day rates (but actually use them in costs), and a design editor for the PDF.

**Test data left in the CamTom account:** customer "Claude Test Client", crew "Claude Test Crew", quotation Q2026NOV2, bookings ORD2026NOV-1 and ORD2026NOV-2, and gallery "Claude Test Gallery". Nothing was sent on WhatsApp.

## 14. Feature scorecard (out of 10, from what we saw on 2026-11-30)

UI = how it looks and reads · Flow = steps, validation, friction · Integration = how it connects to other parts · Captured = what data it asks for · Shown = what it displays and how clearly.

| Feature | UI | Flow | Integration | Captured | Shown | Overall |
|---|---|---|---|---|---|---|
| Customer onboarding | 6 | 6 | 6 | 5 | 6 | **5.8** |
| Quotation maker | 6 | 5 | 6 | 5 | 4 | **5.2** |
| Booking engine | 6 | 4 | 6 | 7 | 5 | **5.6** |
| Crew / team members | 6 | 6 | 5 | 7 | 6 | **6.0** |
| Crew clash | 4 | 5 | 3 | – | 3 | **3.8** |
| Date / event clash | – | – | – | – | – | **0 (absent)** |
| Calendar | 6 | 5 | 6 | – | 5 | **5.5** |
| Billing / invoices | 6 | 5 | 6 | 4 | 5 | **5.2** |
| Gallery settings and creation | 6 | 6 | 3 | 6 | 6 | **5.4** |
| Guest gallery (browser) | 6 | 5 | 5 | 4 | 6 | **5.2** |
| Photo selection on phone | 2 | 2 | 3 | – | 2 | **2.3** |
| E-album flipbook | 5 | 4 | 3 | 4 | – | **4.0** |
| All-in-one QR | 6 | 6 | 5 | – | 5 | **5.5** |
| Public profile | 6 | 5 | 3 | 7 | 6 | **5.4** |
| Overview and reports | 7 | 7 | 7 | – | 7 | **7.0** |
| Team roles and permissions | 7 | 6 | 7 | 8 | 7 | **7.0** |
| Settings | 6 | 6 | 6 | – | 6 | **6.0** |
| Plans and pricing page | 5 | 6 | – | – | 4 | **5.0** |

**Strongest:** reports, roles, crew records, WhatsApp confirmations after booking.
**Weakest:** phone selection (needs their app), date clash (missing), crew clash (one small warning), quotation accuracy (lost venue, replaced event name, ₹0 line items).
