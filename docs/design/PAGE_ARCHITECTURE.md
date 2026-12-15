# Page architecture

How Studio Slate is organised and how each kind of page is built. Read with `DESIGN_SYSTEM.md`.

## Information architecture

```
Sidebar (oxblood)
  Weddings   Dashboard (/dashboard, landing) · Today (/today) · Bookings (/bookings, "Events") · Calendar · Tasks
  People     Clients · Enquiries (/leads) · Crew · Team
  Money      Billing (/billing: Overview · Invoices · Payments · Expenses · Quotations)
  ─────
  Settings   (/settings/*: Studio details · Studio website · Plan and Spotlight credits · Booking capacity ·
              Google Drive · New gallery setup · Spotlight page · Packages · Services and rates ·
              Quotes and invoices · Message wording · Data and privacy)
  Sign out
Public, no sidebar: /g/[code] client gallery · /guest and /guest/[code] selfie search
                    /s/[code] studio QR event lookup · /q/[token] family quotation
Auth: /login /register /forgot-password /reset-password /verify-email · /onboarding · /invite/[token]
```

"Events" in design briefs = **Bookings** in the app (route `/bookings`). Crew are freelancers without a login. Team members sign in with assigned roles. New studios start in solo mode, which hides Crew and Team until team tools are enabled.

## Public marketing site

`/`, `/features`, `/features/{bookings,billing,delivery,face-search}`, `/why-studio-slate`, `/pricing`, `/faq`
in the `(marketing)` route group. Template, sitemap and link map: `MARKETING_SITE.md`.

## Design sequence for any new page

1. The user's objective and persona (owner, manager, photographer, editor; couple; guest).
2. Information architecture: what the page is for, what must be seen first, what is secondary.
3. Group related information into sections; separate unrelated content.
4. One primary action; secondary actions near the content they affect. When the data says what comes
   next (book → shoot → upload → share → collect), surface it as a `NextStep` card and let that button be
   the primary.
5. Pick the template below that fits (don't force one layout on every page).
6. Reuse components from `COMPONENT_CATALOG.md`; apply tokens.
7. Implement states (loading, empty, error, success), permissions, responsive behaviour.
8. Verify the rendered page at 1366px, 768px and 375px.

## Templates

| Template | Structure | Used by |
|---|---|---|
| Dashboard | PageHeader (date as `eyebrow`, purpose) → StatGroup `cards` (≤4, one featured, money stat `accent="gold"`) → 2-column grid of Sections (main 2/3: agenda; side 1/3: attention lists) | Today |
| List | PageHeader (purpose, primary action) → toolbar (search, filters, tabs) → `Panel flush` Table → EmptyState / Pager | Bookings, Clients, Crew, Team, Enquiries, Billing lists |
| Detail | PageHeader (back, meta, actions; in a hero card) → signature block (film strip) → `NextStep` when there is one → StatGroup (with `progress` where it fits) → SubNav tabs (`?tab=`) → Sections | Booking, Invoice, Client |
| Form | PageContainer `form` → FormSections → FormActions | New booking, invoice |
| Settings | Settings layout (side list) → PageHeader → Panel per topic → FormActions | /settings/* |
| Calendar | PageHeader → month title + controls → grid Panel; agenda list on phones | Calendar |
| Public | Brand bar → one task per screen → sticky bottom action; 44px targets | /g, /guest, /s, /q |
| Guest page | GuestHero in the event's look (full on the welcome step, compact after) → three-step bar → one card per step → photo grid (square, masonry or editorial) with a full-screen viewer → privacy line and "Powered by" (unless white label) | /guest/[code] |

## The seven core pages

Status: **Built** = in the app today. **Data exists** = can be built from existing endpoints, no backend
change. **Needs PRD/API** = not in V1; don't build without the owner's go-ahead (see CLAUDE.md "Do NOT build").

### Dashboard (/dashboard): the studio's landing page, "how is the studio doing"
Shown after sign-in and after switching studio; every figure is for the active studio only.
| Section | Status |
|---|---|
| Greeting, date, New booking | Built |
| Get your studio ready checklist (owners, until done or hidden) | Built |
| Today at a glance (one line, links to Today) | Built |
| Headline figures: functions this week (featured), to collect, open tasks, functions without crew | Built (calendar, billing summary `finance.read`, tasks) |
| Charts: money in and out (6 months, `finance.read`), the season ahead (6 months); hidden while both are empty | Built (`/billing/trends`, calendar) |
| Unpaid invoices (`finance.read`, respects the billing lock) and recent activity (`clients.read`) | Built |

### Today (/today): the working view, "what needs doing now"
No money, no charts.
| Section | Status |
|---|---|
| Shoots today: time, function, venue, who is on it | Built |
| Upcoming weddings: next 45 days as film strips, crew gaps | Built |
| Needs attention: open tasks (by urgency) and functions without crew in the next 14 days, as two labelled groups | Built |

### Billing
Overview figures · Invoices · Quotations · Expenses · Payments · Reports: **Built**. Passcode lock with 15-min idle
relock: **Built**. Tables are data-first: figures right-aligned, status badges, row menus.

### Crew
Directory, role (specialisation), daily rate, active/inactive, assignment through functions, clash warning
on booking save: **Built**. Per-person availability view and assignment history: **Data exists** (functions
with crew). Payment history per freelancer: **Needs PRD/API**. Crew never log in (no accept flow).

### Team
Members, roles, invitations, remove/withdraw: **Built**. Capabilities per role (read-only explanation):
**Data exists** (`/auth/me` capabilities). Account status (pending invite vs active): **Built**. Activity
history: **Needs PRD/API** (audit log has no studio endpoint).

### Events (Bookings)
Couple/client and POCs, functions with venue, crew and team, money, photos, gallery and selection,
deliverables (exports): **Built**, as tabs Functions · Quotation · Photos · Album selection · Spotlight · Delivery · Money. Album selection (couple and family pick photos) and Spotlight (guests find their photos; the view-only link sits here too) are separate flows, each with a status card, link cards, its work, and its own settings (Essentials first, More options folded). Delivery holds deliverables, films, editing access, dispatch, renewals and the upload lock. Old `?tab=gallery|access` links open Album selection and `?tab=insights` opens Spotlight. Settings, Gallery defaults sets what new galleries start with. Event cover image and an
activity timeline: **Needs PRD/API**.

### Calendar
Month view with functions and same-day double-booking markers; phone agenda: **Built**. Week and day
views, crew filter: **Data exists**. Drag-to-reschedule: **Needs PRD/API** (no partial-update flow designed).

### Tasks
To do / All, due dates, overdue, linked client/booking, mark done: **Built**. Assignee (`assignee_membership_id`
exists), "Today", "Upcoming", "Mine" filters: **Data exists**. Priorities: **Needs PRD/API** (no field).

### Settings
Home `/settings`: grouped rows that open a page, open in place, or open a window (2026-11-30). Pages: Studio
details, Studio website, Plan and Spotlight credits, Booking capacity, Google Drive, New gallery setup, Spotlight page,
Packages, Services and rates, Quotes and invoices, Message wording, Data and privacy. Each item in the side list
explains itself in a tooltip on hover or focus (2026-12-15).
In place: Alerts and team tools, Google Drive summary. Window: Watermark. **Built.**

**Guest page** (`/settings/guest-page`, needs `media.manage`; 2026-12-08): the studio's look for the selfie
search page, with a sticky phone preview beside the form on desktop (above it on phones and tablets). The
same editor opens for one event at `?event=<booking id>` (from the gallery's Guests group, "Guest page look"),
with a "Use the studio's look" way back. **Built.**
