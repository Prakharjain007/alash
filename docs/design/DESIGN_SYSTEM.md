# Studio Slate design system: Oxblood Editorial Luxury

The source of truth for how Studio Slate looks. Tokens live in `frontend/src/app/globals.css` and must match
this file. Page structure: `PAGE_ARCHITECTURE.md`. Components: `COMPONENT_CATALOG.md`. Why: `DESIGN_DECISIONS.md`.

**Character:** premium, editorial, warm, photography-led, professionally structured. Minimal but never
empty; distinctive through typography and restraint, not decoration.

## Colour

Proportion: about 60% ivory/parchment surfaces, 30% oxblood and espresso structure, 10% champagne accent.

| Token (Tailwind) | Hex | Role |
|---|---|---|
| `oxblood` | #351019 | Sidebar, primary buttons, selected chips, featured stat, active tab underline. Large fills (`bg-oxblood`, `bg-primary`) draw the brand gradient, see Gradients |
| `oxblood-hover` | #65283d | Hover/pressed on oxblood; light end of the brand gradient; antd primary colour (paper on it 10.1:1) |
| `burgundy` | #713f49 | Focus ring, link hover, secondary emphasis (7.8:1 on ivory) |
| `champagne` | #b69a70 | Accent on dark (6.3:1 on oxblood, 4.1:1 on `oxblood-hover`), active-nav marker, highlighted film frame, decorative rules. **Never text on light** (2.4:1). Text on oxblood fills uses `champagne-light`; plain `champagne` is for icons, markers and rules there |
| `champagne-deep` | #7a6238 | Champagne-coloured text on light: eyebrows, "next up" dates (5.5:1; 5.1:1 on parchment) |
| `champagne-light` | #cab598 | Champagne-coloured text on oxblood fills: sidebar role, sidebar links, "Today" label, studio monogram (5.5:1 on `oxblood-hover`, 8.5:1 on oxblood). Never on light |
| `champagne-subtle` | #fae9ee | Accent background (a soft rose blush), today in calendar, menu hover, light end of the booking hero |
| `ink` (Deep Espresso) | #292421 | Primary text (14.7:1 on ivory) |
| `ink-soft` | #5c524c | Secondary text, descriptions, table headers (7.3:1; 6.6:1 on parchment) |
| `ink-muted` | #6b615a | Captions, hints, empty values (5.8:1; 5.3:1 on parchment) |
| `paper` (Rose Ivory) | #fcf9f9 | Workspace background: a bright ivory with a faint rose tint, so white cards read as crisp sheets |
| `surface` | #ffffff | Panels, cards, inputs, dialogs |
| `surface-sunken` (Parchment) | #f5eef0 | Quiet fills, neutral badges, hover rows |
| `line` / `line-strong` | #e0d4d8 / #cfc3b3 | Card borders and dividers (a clean rose-grey hairline; shadcn `--border` matches) / input and outline-button borders |
| `success` / `-subtle` | #166c3b / #e4f5ea | Paid, confirmed, done (6.5:1 on white, 5.7:1 on its subtle, 5.7:1 on parchment) |
| `warning` / `-subtle` | #8f5a00 / #fff1d6 | Balance due, unassigned, part paid (5.8:1 on white, 5.2:1 on its subtle, 5.1:1 on parchment) |
| `danger` / `-subtle` | #b42318 / #fde9e6 | Errors, overdue, destructive, a true red distinct from oxblood (6.6:1 on white, 5.6:1 on its subtle, 5.8:1 on parchment); shadcn `--destructive` matches |
| `info` / `-subtle` | #2459b3 / #e7effc | Neutral notices, "new" (6.7:1 on white, 5.8:1 on its subtle, 5.8:1 on parchment) |

Status colours are clear, saturated mid-tones (green, amber, red, blue) on pale tints of the same hue, so a
badge or figure reads at a glance; badges carry a dot, text and a 15% hairline of their colour.

`accent` is **not** a light fill in the app: the marketing `@theme` sets `--color-accent` to oxblood, so app
components use `champagne-subtle` for hover/highlight fills (menus, select items) and never `bg-accent`.

Rules: colour signals status or structure, never decoration. No glass, coloured cards or
multi-coloured icon grids, and only the gradients listed below. Client-gallery themes (`features/gallery/client/shared.tsx`) are studio-chosen
content and are the only place other palettes appear.

### Gradients (2026-12-06)

Only these. Each is one hue moving to its neighbour. There are no rainbow, glow or glass effects.

| Where | Value |
|---|---|
| Every oxblood fill (`bg-oxblood`, `bg-primary`: sidebar, phone top bar, primary buttons, selected chips, featured stat) and marketing `.tone-dark` bands and `bg-accent` | `--brand-gradient`: `linear-gradient(145deg, oxblood, oxblood-hover)`; `bg-oxblood-hover` reverses it |
| Booking hero (`booking-surface.module.css` `.hero`) | `surface` → `champagne-subtle`, 142° |
| Booking date tile (`.dateTile`) | `surface` → 21% `champagne` mixed into `surface`, 145° |
| Photo scrim (unchanged) | oxblood → transparent from the bottom |

Text on the gradient is checked against its lighter end (`oxblood-hover`): paper 10.1:1, `champagne-light` 5.5:1. Plain `champagne` (4.1:1 there) is for icons and markers only.

### Third-party components (ADR 0015)

antd `Select` and `Calendar` are allowed only on booking surfaces, inside a `ConfigProvider` mapped to these
tokens. daisyUI is allowed only inside a `.daisyui` wrapper with `daisy-` classes, with its colour, radius
and shadow overridden by tokens. Everywhere else uses shadcn/ReUI.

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
- Depth: cards use a 1px `border-line` plus `shadow-card`, a light, crisp oxblood-tinted lift off the page
  (`0 1px 2px` at 5%, `0 8px 22px -14px` at 20%). `shadow-overlay` on menus, popovers, dialogs, sheets.
  Nothing else gets a shadow.
- Booking surfaces (hero, function cards, date tiles) use the scale too: `rounded-2xl` cards and `rounded-xl`
  tiles with `shadow-card` (2026-12-06 redesign; the 18px exception is gone).
- Controls: 40px default (inputs, selects, date pickers, buttons), 36px small, 44px large and on public
  phone pages.
- Table rows ≈ 44–48px (`py-3`), edge cells `pl-5`/`pr-5`; last column sticks on narrow screens.

## Cards and figures

Content is organised in cards: every table, list, form section and settings topic sits in a `Panel` or a
`FormSection` card. Key figures are stat cards with large Cormorant numbers, an optional icon tile
(`champagne-subtle` tile, `burgundy` icon) and at most one featured (oxblood) card per group.

## Shell

Oxblood (brand-gradient) sidebar (15rem) with the studio name in Cormorant, user and role beneath, grouped navigation
(Weddings · People · Money), Settings and Sign out pinned at the bottom; active item = lighter fill +
champagne marker. On desktop, a Search button (Ctrl K / ⌘K) under the studio switcher opens the search dialog. Ivory workspace. Phones: oxblood top bar → sidebar in a sheet.

## Motion

Only in response to a person's action (menus, dialogs, toasts, expanding). No page-load entrances.
`prefers-reduced-motion` is honoured globally.

## Non-negotiables

1. Never add a colour, font, radius, shadow or gradient for one feature. Extend tokens here first, with a reason in `DESIGN_DECISIONS.md`. A new UI library needs an ADR (see ADR 0015).
2. Text contrast ≥ 4.5:1; focus ring always visible (burgundy).
3. One primary (oxblood) button per view; secondary = outline; tertiary = ghost; destructive = `destructive`.
4. Labels on every control; one h1 per page; colour never the only signal (badges carry text and a dot).
