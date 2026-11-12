# Studio Slate design system: Oxblood Editorial Luxury

The source of truth for how Studio Slate looks. Tokens live in `frontend/src/app/globals.css` and must match
this file. Page structure: `PAGE_ARCHITECTURE.md`. Components: `COMPONENT_CATALOG.md`. Why: `DESIGN_DECISIONS.md`.

**Character:** premium, editorial, warm, photography-led, professionally structured. Minimal but never
empty; distinctive through typography and restraint, not decoration.

## Colour

Proportion: about 60% ivory/parchment surfaces, 30% oxblood and espresso structure, 10% champagne accent.

| Token (Tailwind) | Hex | Role |
|---|---|---|
| `oxblood` | #351019 | Sidebar, primary buttons, selected chips, featured stat, active tab underline |
| `oxblood-hover` | #4a1a26 | Hover/pressed on oxblood |
| `burgundy` | #713f49 | Focus ring, link hover, secondary emphasis (7.6:1 on ivory) |
| `champagne` | #b69a70 | Accent on dark (6.3:1 on oxblood), active-nav marker, highlighted film frame, decorative rules. **Never text on light** (2.4:1) |
| `champagne-deep` | #7a6238 | Champagne-coloured text on light: eyebrows, "next up" dates (5.3:1) |
| `champagne-subtle` | #f3ece1 | Accent background, today in calendar, menu hover |
| `ink` (Deep Espresso) | #292421 | Primary text (14:1 on ivory) |
| `ink-soft` | #5c524c | Secondary text, descriptions, table headers (6.9:1) |
| `ink-muted` | #6b615a | Captions, hints, empty values (5.5:1) |
| `paper` (Warm Ivory) | #f7f4ee | Workspace background |
| `surface` | #fffdf9 | Panels, cards, inputs, dialogs |
| `surface-sunken` (Parchment) | #ede6dc | Quiet fills, neutral badges, hover rows |
| `line` / `line-strong` | #e4dbcf / #cfc3b3 | Dividers / input and outline-button borders |
| `success` / `-subtle` | #3d5a2f / #ecf0e4 | Paid, confirmed, done |
| `warning` / `-subtle` | #7f5700 / #f8efd9 | Balance due, unassigned, part paid |
| `danger` / `-subtle` | #a8281e / #f8e7e3 | Errors, overdue, destructive (a true red, distinct from oxblood) |
| `info` / `-subtle` | #33507a / #e8edf3 | Neutral notices, "new" |

Rules: colour signals status or structure, never decoration. No gradients, glass, coloured cards or
multi-coloured icon grids. Client-gallery themes (`features/gallery/client/shared.tsx`) are studio-chosen
content and are the only place other palettes appear.

## Typography

| Use | Class | Face, size/line, weight |
|---|---|---|
| Landing hero only | `text-hero` (sm: `text-display`) | Cormorant 64/68 (44/48), 600 |
| Page h1, wedding names | `text-title font-semibold` (h1 gets Cormorant automatically) | Cormorant 34/40, 600 |
| Section h2 | `text-section font-semibold` | Cormorant 24/30, 600 |
| Dialog/sheet titles | built into `DialogTitle`/`SheetTitle` | Cormorant 20/28, 600 |
| Stat card numbers | built into `Stat` (`text-figure`) | Cormorant 40px, lining tabular numerals |
| Big dates and figures elsewhere | `font-display text-2xl…3xl font-semibold` | Cormorant, lining tabular numerals |
| Card titles, form section titles (h3/legend) | `text-subsection font-semibold` | Inter 15/22, 600 |
| Body, inputs, buttons, tables, nav | `text-sm` | Inter 14/20, 400–500 |
| Captions, hints, eyebrows | `text-caption` | Inter 12/16 |

Cormorant only at 20px and above (thin strokes blur when small). Money and dates inside tables and
sentences stay Inter with `tabular-nums`. No all-caps labels, no letter-spaced eyebrows, no italic or
coloured single-word accents in headings.

## Space, shape, depth

- Spacing: Tailwind 4px scale. Page gutter `px-4 sm:px-6 lg:px-10`, top `py-6 lg:py-8`. Between page
  sections `space-y-section` (40px); inside a section `space-y-4`; panel padding `p-5 sm:p-6`; form
  field gap `gap-4`; toolbar gap `gap-2`.
- Widths: `max-w-page` 76rem (lists, dashboard), `max-w-detail` 70rem, `max-w-form` 46rem.
- Radius (`--radius` 0.5rem): `rounded-2xl` cards (Panel, stat cards, form-section cards); `rounded-xl`
  popovers; `rounded-lg` inputs, selects, buttons, dialogs; `rounded-md` nav and menu items; `rounded-full`
  badges, avatars, dots.
- Depth: cards use a 1px `border-line` plus `shadow-card` (a faint warm lift off the ivory page).
  `shadow-overlay` on menus, popovers, dialogs, sheets. Nothing else gets a shadow.
- Controls: 40px default (inputs, selects, date pickers, buttons), 36px small, 44px large and on public
  phone pages.
- Table rows ≈ 44–48px (`py-3`), edge cells `pl-5`/`pr-5`; last column sticks on narrow screens.

## Cards and figures

Content is organised in cards: every table, list, form section and settings topic sits in a `Panel` or a
`FormSection` card. Key figures are stat cards with large Cormorant numbers, an optional icon tile
(`champagne-subtle` tile, `burgundy` icon) and at most one featured (oxblood) card per group.

## Shell

Oxblood sidebar (15rem) with the studio name in Cormorant, user and role beneath, grouped navigation
(Weddings · People · Money), Settings and Sign out pinned at the bottom; active item = lighter fill +
champagne marker. Ivory workspace. Phones: oxblood top bar → sidebar in a sheet.

## Motion

Only in response to a person's action (menus, dialogs, toasts, expanding). No page-load entrances.
`prefers-reduced-motion` is honoured globally.

## Non-negotiables

1. Never add a colour, font, radius or shadow for one feature. Extend tokens here first, with a reason in `DESIGN_DECISIONS.md`.
2. Text contrast ≥ 4.5:1; focus ring always visible (burgundy).
3. One primary (oxblood) button per view; secondary = outline; tertiary = ghost; destructive = `destructive`.
4. Labels on every control; one h1 per page; colour never the only signal (badges carry text and a dot).
