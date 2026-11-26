# Page architecture

How Studio Slate is organised and how each kind of page is built. Read with `DESIGN_SYSTEM.md`.

## Information architecture

```
Sidebar (oxblood)
  Weddings   Dashboard (/dashboard, landing) · Today (/today) · Bookings (/bookings, "Events") · Calendar · Tasks
  People     Clients · Enquiries (/leads) · Crew · Team
  Money      Billing (/billing: Overview · Invoices · Payments · Expenses · Quotations)
  ─────
  Settings   (/settings/*: Studio profile · Plan and AI credits · Google Drive ·
              Billing and invoices · Portfolio and referrals · Data and privacy)
  Sign out
Public, no sidebar: /g/[code] client gallery · /guest selfie search · /p/[slug] portfolio
Auth: /login /register /forgot-password /reset-password /verify-email · /onboarding · /invite/[token]
```

"Events" in design briefs = **Bookings** in the app (route `/bookings`). Crew (freelancers, no login) and
Team (users with roles) are separate concepts and stay on separate pages.

## Public marketing site

`/`, `/features`, `/features/{bookings,billing,delivery,face-search}`, `/why-studio-slate`, `/pricing`, `/faq`
in the `(marketing)` route group. Template, sitemap and link map: `MARKETING_SITE.md`.

## Design sequence for any new page

1. The user's objective and persona (owner, manager, photographer, editor; couple; guest).
2. Information architecture: what the page is for, what must be seen first, what is secondary.
3. Group related information into sections; separate unrelated content.
4. One primary action; secondary actions near the content they affect.
5. Pick the template below that fits (don't force one layout on every page).
6. Reuse components from `COMPONENT_CATALOG.md`; apply tokens.
7. Implement states (loading, empty, error, success), permissions, responsive behaviour.
8. Verify the rendered page at 1366px, 768px and 375px.

## Templates

| Template | Structure | Used by |
|---|---|---|
| Dashboard | PageHeader (greeting, date) → StatGroup `cards` (≤4, one featured) → 2-column grid of Sections (main 2/3: agenda; side 1/3: attention lists) | Today |
| List | PageHeader (purpose, primary action) → toolbar (search, filters, tabs) → `Panel flush` Table → EmptyState / Pager | Bookings, Clients, Crew, Team, Enquiries, Billing lists |
| Detail | PageHeader (back, meta, actions) → signature block (film strip) → StatGroup strip → SubNav tabs (`?tab=`) → Sections | Booking, Invoice, Client |
| Form | PageContainer `form` → FormSections → FormActions | New booking, invoice |
| Settings | Settings layout (side list) → PageHeader → Panel per topic → FormActions | /settings/* |
| Calendar | PageHeader → month title + controls → grid Panel; agenda list on phones | Calendar |
| Public | Brand bar → one task per screen → sticky bottom action; 44px targets | /g, /guest, /p |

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
Overview figures · Invoices · Quotations · Expenses · Payments: **Built**. Passcode lock with 15-min idle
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
deliverables (exports): **Built**, as tabs Functions · Quotation · Photos · Gallery · Access · Insights · Money, with the links strip above the tabs. Event cover image and an
activity timeline: **Needs PRD/API**.

### Calendar
Month view with functions and same-day double-booking markers; phone agenda: **Built**. Week and day
views, crew filter: **Data exists**. Drag-to-reschedule: **Needs PRD/API** (no partial-update flow designed).

### Tasks
To do / All, due dates, overdue, linked client/booking, mark done: **Built**. Assignee (`assignee_membership_id`
exists), "Today", "Upcoming", "Mine" filters: **Data exists**. Priorities: **Needs PRD/API** (no field).
