# Page layouts

Templates and the seven core page patterns. The status of each section (Built / Data exists / Needs PRD/API)
is in `docs/design/PAGE_ARCHITECTURE.md`; check it before adding a section.

## Skeletons

### List page
```tsx
<PageContainer>
  <PageHeader title="Crew" description="Freelancers you hire per function."
    actions={<><Button variant="outline">Export to Excel</Button><Button>Add crew member</Button></>} />
  <div className="flex flex-wrap items-center gap-2">{/* search, filters, tabs */}</div>
  <Panel flush>
    <Table>…<TableCell><RowActions label={`Actions for ${c.name}`} actions={[…]} /></TableCell></Table>
  </Panel>
  {/* or <EmptyState title="No crew yet" body="Add the freelancers you hire…" action={…} /> */}
</PageContainer>
```

### Detail page
```tsx
<PageContainer width="detail">
  <PageHeader back={{ href: "/bookings", label: "Bookings" }} title={booking.name}
    meta={<><StatusBadge status={booking.status} /><span>{client.name}</span></>}
    actions={…} />
  <FilmStrip frames={…} />                     {/* signature block, only for function sequences */}
  <StatGroup>…</StatGroup>                      {/* strip of 3–5 figures */}
  <SubNav label="Booking sections" items={[{ href: base, label: "Functions", match: "query" }, …]} />
  {tab === "functions" ? <Section title="Functions" actions={…}>…</Section> : null}
</PageContainer>
```

### Dashboard
```tsx
<PageContainer>
  <PageHeader title={`Good morning, ${firstName}`} description={todayLong} actions={<Button>New booking</Button>} />
  <StatGroup variant="cards" columns={4}>
    <Stat featured label="Functions this week" value={n} />
    <Stat label="To collect" value={formatPaise(due)} tone={due > 0 ? "warning" : "default"} />
    …
  </StatGroup>
  <div className="grid gap-section lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
    <Section eyebrow="Next 45 days" title="Upcoming functions">…agenda…</Section>
    <div className="space-y-section">
      <Section eyebrow="Needs attention" title="Tasks">…</Section>
      <Section title="Unpaid invoices">…</Section>
    </div>
  </div>
</PageContainer>
```

### Form page
`PageContainer width="form"` → `PageHeader back` → `FormSections` of `FormSection`s → `FormActions`
(Cancel, primary). Short tasks (≤ 6 fields) use a Dialog instead.

### Settings page
Inside the settings layout: `PageHeader` → one `Panel` per topic → `FormActions` at the panel's end.
Dangerous actions in a final panel with `border-danger/30 bg-danger-subtle`.

### Public phone page
Brand bar (studio colour band + logo/name) → one task per screen → sticky bottom bar with the primary
action → 44px targets, no sidebar.

## The seven core pages

| Page | Lead with | Then | Primary action |
|---|---|---|---|
| Dashboard | What's next today (featured), headline figures | Upcoming functions agenda; attention lists (overdue tasks, unpaid invoices, unassigned functions); recent notifications | New booking |
| Billing | Figures for the financial year | Tabs: Invoices, Payments, Expenses, Quotations as data tables | New invoice |
| Crew | Directory table (name, role, mobile, rate) | Inactive toggle; per-person assignments when built | Add crew member |
| Team | Members with role badges | Waiting to join (invites); what each role can do | Invite member |
| Events (Bookings) | List: name, dates, functions, total, status | Detail: film strip, money strip, tabs Functions · Photos · Gallery · Access · Insights · Money | New booking / Add function |
| Calendar | Month grid with function chips and double-booking markers | Phone: agenda by date | New booking |
| Tasks | To do list with overdue first | All tasks tab; due/overdue badges; linked client | Add task |

Crew ≠ Team: crew are freelancers without logins, priced per day; team members are users with roles.
Never merge their pages or reuse one's components for the other's semantics.
