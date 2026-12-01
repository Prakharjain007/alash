# CamTom vs Studio Slate: side by side, small features to reuse, and how we pull ahead

Written 2026-11-30. CamTom was tested hands-on (see `camtom-weak-points.md`, sections 13–14). Studio Slate was tested the same day on the local build: a new test studio, a client, a crew member, two bookings on 15 Dec 2026 with the same crew, the calendar, and the quotation maker.
**Not re-tested today on our side:** billing/invoices, gallery, guest selfie and selection. Their scores below are left blank, not guessed.
**Rule:** we copy ideas, never CamTom's name, wording, icons or blue look. Everything is redone in Oxblood Editorial Luxury.

---

## 1. Scores side by side (out of 10)

UI = how it looks and reads · Flow = steps, validation, friction · Integration = how it connects to other parts · Captured = what data it asks for · Shown = what it displays and how clearly.

| Feature | CamTom | Studio Slate | Gap | Why ours is ahead or behind |
|---|---|---|---|---|
| New customer onboarding | 5.8 | **7.2** | +1.4 | A 5-field dialog, or created inline from the booking. **Behind on:** contact persons with relation, source/status on the form, WhatsApp buttons beside the number, stat cards on the list |
| Quotation maker | 5.2 | **8.2** | +3.0 | Follows the booking (date and venue are live), saves by itself, discount in % or ₹, GST before/including, add-ons, a checklist before sending, versions and a send link. **Behind on:** no PDF design editor, no "show line prices" switch |
| New booking | 5.6 | **8.0** | +2.4 | One page instead of 6 steps. Query/Booked stages, tentative and to-be-decided dates, 20 Indian function names, venue map link, contacts on the day. **Behind on:** no WhatsApp confirmation to client and crew after saving (not seen), crew fee/brief per function not visible on the form |
| Crew records | 6.0 | 6.6 | +0.6 | Simple and fast, with role and day rate. **Behind on:** skills tags, per-event fee vs package, staff type, notes and reminders, upcoming assignments on the crew page |
| Crew clash | 3.8 | **7.5** | +3.7 | "Double-booked" box on the function, a confirm dialog on save ("Save anyway"), and a flag on the calendar day. **Behind on:** the picker doesn't show who is busy *before* you pick, and the saved booking page doesn't show the clash |
| Date clash | 0 | **7.5** | +7.5 | "Another booking that day" appears as soon as the date is typed. CamTom has none |
| Calendar | 5.5 | 6.3 | +0.8 | Clash flag on the day. **Behind on:** no layers (payments, tasks, deliveries), no list/count views, labels cut off ("Weddin…"), no side panel with team and actions |
| Overview / reports | 7.0 | – | – | Not re-tested. CamTom's reports hub is its best area |
| Team roles | 7.0 | – | – | Not re-tested |

**Today:** on the flows tested, we're about **+2.5 points ahead overall**. CamTom wins on **many small conveniences** around those flows; that's what section 2 is for.

---

## 2. Small CamTom features worth reusing (in our design, our words)

Each row says whether it fits our decisions. ✅ = fits V1, 🕒 = 1.1, ⚠️ = needs an owner decision, ✖ = conflicts with a decision.

### Booking and crew
| # | CamTom detail | Why it's good | Fit |
|---|---|---|---|
| B1 | **Crew picker shows availability before you pick**: "Already booked: Pre-wedding Shoot (client – date)" under the name | Prevents the clash instead of reporting it after | ✅ Our biggest small win: show "Busy: Asha & Ravi wedding" on each crew chip |
| B2 | **After saving, a "Share booking confirmation" dialog**: tick which functions to include, a pre-written WhatsApp to the client, one to each crew member, "Send all" | Saves 5 minutes of typing per booking; crew get date, venue and role at once | ✅ We have crew WhatsApp. Add the after-save dialog (client + crew), with the guest-first/template rules |
| B3 | **Crew pay per booking: "Package" (one amount) vs "Per event"**, plus role and instructions per function | Matches how freelancers are actually paid | ✅ We added crew fee and brief per assignment (agent 2); make sure both show on the form |
| B4 | **Payment schedule on the booking** with preset reminder rules | The balance follows itself | ⚠️ Instalment schedules were **rejected** in scope; only reminders could fit. Ask the owner |
| B5 | **Work statuses after booking**: Shoot done, Post-production, Postponed, Cancelled by client | Shows where each wedding is after the shoot | ⚠️ The production tracker was rejected. A single "Shoot done / Delivered" may be enough |
| B6 | **Instructions library grouped by topic** (pre-wedding, team, wedding), drag to reorder, "Pick from library" on any function note | Studios repeat the same notes every booking | ✅ We have a terms library; extend it to function notes |

### Customer
| # | CamTom detail | Why it's good | Fit |
|---|---|---|---|
| C1 | **Extra contact persons with relation** (name, phone, email, relation) on the client | Indian weddings run through 3–4 relatives | ✅ We have 1–2 contacts *per booking*; offer "copy from client" |
| C2 | **WhatsApp and call buttons next to every phone number** | One tap from any list | ✅ Small, everywhere |
| C3 | **Stat cards on list pages** (Total clients, Booked, Receivable; on bookings: Projected revenue, Received, Outstanding) | You see money at a glance | ✅ Uses our Stat card |
| C4 | **Notes and reminders on the client page** ("call back Tuesday") | Light follow-up without a CRM | ✅ |
| C5 | **Client tabs: Payments / Bookings / Quotations / Invoices** | Everything about a family on one page | ✅ Check our client detail has all four |

### Quotation and documents
| # | CamTom detail | Why it's good | Fit |
|---|---|---|---|
| Q1 | **PDF design editor**: pick a layout, page settings, reorder sections, add text/image/divider | Studios want their brand on the quote | 🕒 A lighter version: 2–3 layouts + section order. Not templates of content (those were rejected) |
| Q2 | **"Show item prices on the quotation" switch** | Some studios show one price only, some show line prices | ✅ For add-ons |
| Q3 | **"Set the total, spread it over the items"** | Fast when you've agreed a number on the phone | ✖ Our quotes are package-style with one price, so it isn't needed |
| Q4 | **Duplicate a quotation** | A second similar family | ✅ Small |
| Q5 | **"Where this shows" preview** in the profile editor (how each field appears on the PDF and profile) | Teaches the studio by showing | ✅ Use on letterhead and billing settings |

### Calendar
| # | CamTom detail | Why it's good | Fit |
|---|---|---|---|
| K1 | **Layer chips**: Events, Orders, Payments, Birthdays, Schedules, Freelancer | One calendar for everything due | ✅ Already planned as A6; add payments due and tasks |
| K2 | **Three views: month grid / list / counts** | The list view reads better on a phone | ✅ List view first |
| K3 | **Click a day or event → side panel** with client, time, venue, contact, team, and Notify on WhatsApp / Edit / Open client | No page jump | ✅ |
| K4 | **"All: 2" count on busy days** | Busy days stand out | ✅ Fixes our cut-off labels |

### Gallery and guests
| # | CamTom detail | Why it's good | Fit |
|---|---|---|---|
| G1 | **Confirm-permissions summary before creating** (downloads, face search, screenshot, guest form) | No surprises after sharing | ✅ A small review card before "Share" |
| G2 | **Each share link comes with an editable WhatsApp message, its own QR and "Download QR"** | Ready to paste | ✅ We have the selection link + QR poster; add the editable message |
| G3 | **Registered guests list with per-guest switches** (download, all photos, block) | Handle a misbehaving guest | 🕒 Blocking a guest is useful; skip the Excel export of phone numbers (privacy) |
| G4 | **Drive meter: "photos you can still upload"** | Prevents "Drive full" mid-upload | ✅ Already planned as A8 |
| G5 | **Selection button modes** (Select only / Select + Reject / + Favourite) | Simple albums need one button | ✅ Already planned as A2 |

### Shell and help
| # | CamTom detail | Why it's good | Fit |
|---|---|---|---|
| S1 | **"Need help? Questions, videos and WhatsApp support"** card pinned in the sidebar | Reassures small studios | ✅ |
| S2 | **Favourite shortcuts in the sidebar** and "Customise layout" on the dashboard | Each studio works differently | 🕒 |
| S3 | **Excel import with a sample file** (clients, bills) | The fastest way in from spreadsheets | ✅ Highest-value import: clients and bookings |
| S4 | **Ready-made team roles with one-line descriptions** | Easy to give access | ✅ We have roles; add the descriptions |
| S5 | **Profile score** ("0 profile score") | Nudges completion | ⚠️ Our setup checklist covers it |

**Don't copy:** the 6-step booking wizard, manual 12-stage client status, the guest phone-number Excel export, the forced Instagram follow gate, per-device fees, prepaid message credits, the app install for selection.

---

## 3. Our own weak points found today (fix these first, they're cheap)

| # | What we saw | Fix |
|---|---|---|
| W1 | **The studio name is asked twice:** at sign-up, then again, empty, on onboarding step 1 | Pre-fill step 1 from sign-up (or drop the field from sign-up) |
| W2 | **The "Add client" dialog says "Only the name is required" but marks Mobile as required** | Make the text match the rule |
| W3 | **The crew picker doesn't show who is busy** until after you pick | B1: a busy line on the chip |
| W4 | **The saved booking page doesn't show the clash.** It only appears while editing and on the calendar | A small "Double-booked: Test Crew also at Asha & Ravi wedding" notice on the Functions tab |
| W5 | **Calendar labels cut off** ("Weddin…", "Recepti…") and there's no day side panel | K3 + K4 |
| W6 | **Booking name is required when bride/groom are empty** but isn't filled from the chosen client (it is when the client is created inline) | Fill "<Client> wedding" for an existing client too |
| W7 | **Start/End time boxes show "Not se…"** in the 800 px pane | Check the function card's time fields at 768 px |
| W8 | **The studio name in the sidebar is cut off** ("Compare St…") | Wrap to two lines or a smaller size |
| W9 | **A stale local database gave "Something went wrong on our side."** on onboarding (missing migration) | Dev-only, but: on start-up, fail loudly in the API log when the database is behind the migrations |

---

## 4. How we pull ahead: the order to do it

Things CamTom can't easily copy come first, because it's a Flutter phone app on desktop with a 7 MB web gallery.

**Wave 1: fix and polish (about 1 week)**
W1–W8, B1 (crew availability in the picker), W4 (clash notice on the booking), C2 (WhatsApp/call buttons), C3 (stat cards), S1 (help card).

**Wave 2: the "one wedding, one page" story (about 2 weeks)**
B2 (after-save WhatsApp to client and crew), K1–K4 (calendar layers, list view, side panel, counts), C1/C4/C5 (contacts, notes, client tabs), Q2/Q4 (show line prices, duplicate), G1/G2 (permission review, editable share message), S3 (Excel import for clients and bookings).

**Wave 3: brand and growth (1.1)**
Q1 (a light PDF layout editor), G3 (block a guest), S2 (shortcuts), B6 (notes library for function notes).

**Keep proving the big four** (these are CamTom's 0–3 scores):
1. Selection works in any phone browser, with no app. Keep the selection page light (JS budget in CI).
2. Date clash and crew clash shown everywhere: picker → form → save → booking page → calendar.
3. A quotation that keeps what you typed, with versions and a family link.
4. Consent first, one private link, no guest phone export.

**Needs your decision:** B4 (payment reminders on the booking: instalments were rejected) and B5 (post-shoot statuses: the production tracker was rejected).
