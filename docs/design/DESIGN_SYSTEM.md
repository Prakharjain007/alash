# Studio Slate design system: Oxblood Editorial Luxury, in colour

The source of truth for how Studio Slate looks. Tokens live in `frontend/src/app/globals.css` and must match
this file. Page structure: `PAGE_ARCHITECTURE.md`. Components: `COMPONENT_CATALOG.md`. Why: `DESIGN_DECISIONS.md`.

**Character:** premium, editorial, warm, photography-led, and lively: a wedding studio's working tool should
feel like a celebration is being run from it, not like a ledger. Oxblood and Cormorant keep it recognisably
Studio Slate; rani pink, gold and peacock bring the energy; depth comes from soft brand-tinted shadows and
washes, never glass or neon. (2026-12-08, owner request: "vibrant colour and depth, nothing dull or flat".)

## Colour

Proportion: about 55% ivory/white surfaces, 25% oxblood and espresso structure, 15% accent (rani, gold,
peacock), 5% status colour.

### Brand and accents

| Token (Tailwind) | Hex | Role |
|---|---|---|
| `oxblood` | #351019 | The brand anchor: sidebar, featured stat, film strip structure. Large fills (`bg-oxblood`) draw the brand gradient |
| `oxblood-hover` | #65283d | Light end of the brand gradient; antd primary colour (paper on it 10.4:1) |
| `burgundy` | #713f49 | Focus ring, link colour, secondary emphasis (8.4:1 on white) |
| `rani` | #c2185b | **The lively accent** (Indian wedding pink): markers, icons, progress, active underlines; text ≥ 14px (5.9:1 white, 5.6:1 paper, 5.1:1 parchment) |
| `rani-deep` | #a3154a | Rani text on tints (6.3:1 on `rani-subtle`, 6.5:1 on blush); light end of the CTA gradient (paper on it 7.3:1) |
| `rani-subtle` | #fce4ed | Brand tiles, `brand` badges, washes |
| `champagne` (gold) | #c9a25e | Gold accent on dark (7.1:1 on oxblood, 4.6:1 on `oxblood-hover`), active-nav marker, next film frame (ink on it 6.4:1), rules. **Never text on light** (2.3:1) |
| `champagne-deep` | #7a6238 | Gold-coloured text on light: eyebrows, "next up" labels (5.8:1 white, 5.5:1 paper, 5.2:1 on `champagne-wash`) |
| `champagne-light` | #e2c48c | Gold text on oxblood fills: sidebar group labels, role, featured stat label (10.1:1 oxblood, 6.5:1 `oxblood-hover`, 5.2:1 in the sidebar's gold glow). Never on light |
| `champagne-wash` | #fbf1dc | Pale gold: money tiles, the hero wash |
| `champagne-subtle` (blush) | #fae9ee | Hover/highlight fills (menus, rows, outline-button hover), today in calendar |
| `peacock` | #0f6b66 | Photos, sharing, delivery and guest AI: icons, tiles, `peacock` badges (6.3:1 white, 6.1:1 paper, 5.5:1 on its subtle; paper on it 6.1:1) |
| `peacock-subtle` | #e0f4f1 | Peacock tiles and badges |

### Neutrals

| Token | Hex | Role |
|---|---|---|
| `ink` (Deep Espresso) | #292421 | Primary text (14.7:1 on ivory, 13.0:1 on `rani-subtle`) |
| `ink-soft` | #5c524c | Secondary text, descriptions, table headers (7.3:1; 6.6:1 parchment; 6.5:1 `rani-subtle`; 6.8:1 `champagne-wash`) |
| `ink-muted` | #6b615a | Captions, hints, empty values (5.8:1; 5.3:1 parchment; 5.1:1 `rani-subtle`) |
| `paper` (Rose Ivory) | #fcf9f9 | Workspace background, under a faint rani/gold wash at the top (`bg-workspace`) |
| `surface` | #ffffff | Panels, cards, inputs, dialogs |
| `surface-sunken` (Parchment) | #f5eef0 | Quiet fills, neutral badges, table headers, skeleton base, progress track |
| `line` / `line-strong` | #e0d4d8 / #cfc3b3 | Card borders and dividers / input and outline-button borders |

### Status (unchanged hues, stronger edges)

| Token | Hex | Role |
|---|---|---|
| `success` / `-subtle` | #166c3b / #e4f5ea | Paid, confirmed, done (6.5:1 white, 5.7:1 on its subtle) |
| `warning` / `-subtle` | #8f5a00 / #fff1d6 | Balance due, unassigned, part paid (5.8:1 white, 5.2:1 on its subtle) |
| `danger` / `-subtle` | #b42318 / #fde9e6 | Errors, overdue, destructive; a true red distinct from oxblood and rani (6.6:1 white, 5.6:1 on its subtle) |
| `info` / `-subtle` | #2459b3 / #e7effc | Neutral notices, "new", people (6.7:1 white, 5.8:1 on its subtle) |

Badges carry a dot, text and a 25% hairline of their colour. Toasts are dark (espresso `ink` with paper
text) so they stand out on the light workspace; their status shows as a 3px left edge and a tinted icon
(2026-12-11). Dropdowns are the styled list (Base UI Select inside `NativeSelect`): `rounded-xl` popover,
`shadow-overlay`, blush highlight, burgundy check; a hidden native `<select>` carries the value for forms.
Scrollbars are thin, `line-strong` on a clear track, burgundy on hover; champagne on the sidebar.

### Accent tones (`components/shared/tone.ts`)

Icon tiles, empty states, next-step cards and progress bars take a **tone**, one per topic, so areas read
apart at a glance: `brand` (rani) = weddings and bookings · `gold` = money · `peacock` = photos, sharing,
delivery, guest AI · `info` = people and notices · `success`/`warning`/`danger` = status only. A tile is a
soft diagonal wash of the tone (subtle → surface) with its strong colour for the icon and a 15% ring.
Never colour a whole card by tone; the tile, the badge or the figure carries it.

`accent` is **not** a light fill in the app: the marketing `@theme` sets `--color-accent` to oxblood, so app
components use `champagne-subtle` for hover/highlight fills and never `bg-accent`.

Client-gallery themes (`features/gallery/client/shared.tsx`), quotation/invoice document designs and
invitation designs (`features/makers/`, including the ten wedding websites with their own fonts in
`invite-fonts.ts`) are studio-chosen content and are the only place other palettes and faces appear.

### Gradients (2026-12-08)

Only these, each between neighbouring hues. No rainbow, neon, glow-on-text or glass.

| Token / utility | Value | Where |
|---|---|---|
| `--brand-gradient` (`bg-oxblood`) | 145°, oxblood → oxblood-hover | Featured stat, marketing `.tone-dark` bands, film strip accents |
| `--cta-gradient` (`bg-primary`) | 135°, oxblood-hover → rani-deep | Primary buttons, selected chips, active prominent tab, the next FlowStep number, next date tile. Hover (`bg-primary-hover`) darkens toward oxblood. Paper text ≥ 7.3:1 on both ends |
| `--sidebar-gradient` (`bg-sidebar`) | oxblood → oxblood-hover at 170°, a 28% rani glow top-left, a 14% gold glow bottom-right | Sidebar, phone top bar, phone nav sheet |
| `--hero-gradient` (`bg-hero`) | white with a rani-subtle wash top-right and a champagne-wash wash bottom | Context headers (booking hero), next-step cards, empty states, Get started, Today glance |
| `--workspace-wash` (`bg-workspace`) | paper with faint rani and gold radial washes along the top edge | The signed-in workspace behind every page |
| `--progress-gradient` | rani-deep → rani | Progress bars (brand), active tab underlines, the next-step edge |
| `--rule-gradient` (`rule-accent`) | rani → gold → transparent | Hairline under page headers, top edge of the booking hero |
| `glow-rani` | 45% rani radial | Corner glow inside the featured stat card and a `band` section heading only |
| `bg-gold-cta` | 135°, champagne-light → champagne | The `card` button: a record card's one action (espresso text, 6.4:1 on its darker end) |
| Booking date tile (`.dateTile`) | surface → rani-subtle; next tile uses the CTA gradient | Booking surfaces |
| Photo scrim (unchanged) | oxblood → transparent from the bottom | Over photos |

Text on any gradient is checked against its lighter end.

### Third-party components (ADR 0015)

antd `Select` and `Calendar` are allowed only on booking surfaces, inside a `ConfigProvider` mapped to these
tokens. daisyUI is allowed only inside a `.daisyui` wrapper with `daisy-` classes, with its colour, radius
and shadow overridden by tokens. Everywhere else uses shadcn/ReUI.

## Typography

| Use | Class | Face, size/line, weight |
|---|---|---|
| Landing hero only | `text-hero` (sm: `text-display`) | Cormorant 64/68 (44/48), 600 |
| Page h1, wedding names | `text-title font-bold` (h1 gets Cormorant automatically) | Cormorant 34/40, 700 |
| Section h2 | `text-section font-bold` | Cormorant 24/30, 700 |
| Dialog/sheet titles | built into `DialogTitle`/`SheetTitle` | Cormorant 20/28, 600 |
| Stat card numbers (money, counts) | built into `Stat` (`font-figure text-figure`) | Playfair Display 600, lining tabular numerals, sized to the card (18–40px, `clamp(1.125rem, 16cqi, 2.5rem)`) so crore amounts stay on one line (2026-12-15). Plain stat rows stay Inter |
| Big dates and figures elsewhere | `font-display tabular-nums text-2xl…3xl font-semibold` | Inter (any `font-display` element with `tabular-nums` or `lining-nums` is set in Inter) |
| Card titles, form section titles (h3/legend) | `text-subsection font-semibold` | Inter 15/22, 600 |
| Body, inputs, buttons, tables, nav | `text-sm` | Inter 14/20, 400–500 |
| Page eyebrow (date, context) | `PageHeader eyebrow` | Inter 14/20, 600, `champagne-deep` |
| Captions, hints, section eyebrows | `text-caption` | Inter 12/16 |

High contrast where it matters: client and wedding names, event dates, booking statuses and payment amounts
are the boldest things on their card (Cormorant 700 for names, Inter 600 for figures, `font-semibold` Inter for dates
and amounts in rows, status as a badge). Cormorant only at 20px and above (thin strokes blur when small).
Money and dates inside tables and sentences stay Inter with `tabular-nums`. No all-caps labels, no
letter-spaced eyebrows, no italic or coloured single-word accents in headings.

## Space, shape, depth

- Spacing: Tailwind 4px scale. Page gutter `px-4 sm:px-6 lg:px-10`, top `py-6 lg:py-8`. Between page
  sections `space-y-section` (40px); inside a section `space-y-4`; panel padding `p-5 sm:p-6`; form
  field gap `gap-4`; toolbar gap `gap-2`.
- Widths: `max-w-page` 76rem (lists, dashboard), `max-w-detail` 70rem, `max-w-form` 46rem.
- Radius (`--radius` 0.5rem): `rounded-2xl` cards (Panel, stat cards, form-section cards); `rounded-xl`
  popovers; `rounded-lg` inputs, selects, buttons, dialogs; `rounded-md` nav and menu items; `rounded-full`
  badges, avatars, dots.
- Depth (2026-12-08), all brand-tinted, never grey: `shadow-card` (1px `border-line` + a soft oxblood lift,
  `0 1px 2px` 5% and `0 10px 26px -16px` 24%) on every card; `shadow-raised` on the featured stat, the
  phone top bar and clickable cards on hover (`hover-lift`); `shadow-cta` (a rani glow, `0 8px 18px -8px`
  rani-deep 45%) under primary buttons, selected chips and the active prominent tab; `shadow-overlay` on
  menus, popovers, dialogs, sheets, toasts. Nothing else gets a shadow.
- Booking surfaces (hero, function cards, date tiles) use the scale too: `rounded-2xl` cards and `rounded-xl`
  tiles with `shadow-card` (2026-12-06 redesign; the 18px exception is gone).
- Controls: 40px default (inputs, selects, date pickers, buttons), 36px small, 44px large and on public
  phone pages.
- Table rows ≈ 44–48px (`py-3`), edge cells `pl-5`/`pr-5`; last column sticks on narrow screens.

## Cards and figures

Content is organised in cards: every table, list, form section and settings topic sits in a `Panel` or a
`FormSection` card. Key figures are stat cards with large Inter numbers, an optional tone tile
(`accent`: gold for money, peacock for photos, info for people; the status colour when `tone` is set), an
optional thin progress bar (`progress`), and at most one featured (oxblood gradient, rani corner glow) card
per group: the figure the page is about.

## Next action

Every working view surfaces its next logical step (book → shoot → upload → share → collect). Where data
says what that is, a `NextStep` card (hero wash, tone tile, rani edge, one sentence, one primary button)
sits between the context header and the figures, and the header's other buttons step down to outline. The
booking page derives it from the booking (overdue money, missing details, deliver photos, next function);
the booking's Album selection and Spotlight tabs put their next step as the one primary button in their
status card. One primary button per view still holds.

## Loading and empty

Never a blank screen or a lone spinner. Loading uses skeletons in the shape of what is coming
(`RowsSkeleton` rows with an avatar and two lines, `StatsSkeleton`, `CardsSkeleton`) with a slow light
sweep (`skeleton-sweep`; still under reduced motion). Every signed-in route has its own `loading.tsx`
built from `shared/page-skeletons.tsx` in the shape of that page (real title and description, then its
figures, tabs, table, cards, form sections, calendar grid or booking hero), so nothing jumps when the
content arrives (2026-12-15).
Empty states are invitations: a tone tile, what will appear here, and the one action that makes it
appear, on the hero wash.

## Shell

Oxblood sidebar (15rem, `bg-sidebar`: brand gradient with a rani glow at the top and a gold glow at the
foot; collapses to a 4.5rem icon rail from its foot) led by the Studio Slate lockup over a gold hairline, then the studio name in Cormorant, user and role beneath, grouped navigation (Weddings · People ·
Money, group labels in `champagne-light`), Settings, theme, Sign out and Collapse pinned at the bottom; the top (lockup, studio, switcher, Search) is pinned too and only the menu scrolls. A sidebar click shows the route skeleton at once. Active item = a
white-to-clear fill, a 1px light ring, a gold icon and a 4px gold marker; hover turns the icon gold. On
desktop, a Search button (Ctrl K / ⌘K) under the studio switcher opens the search dialog. Workspace =
`bg-workspace`. Notices (verify email, uploads, letterhead) stack above the page with a 24px gap. Every page
header carries a rani-to-gold hairline (`rule-accent`) and, on detail pages, a back link to its list as
the breadcrumb. Phones: a sticky sidebar-gradient top bar → sidebar in a sheet.

## Dark theme (2026-12-13)

Light is the default; a person can switch the whole app to dark with the theme toggle in the sidebar footer
(phones: in the menu sheet). The choice is kept in the browser (`next-themes`, `.dark` on `<html>`), applied
before paint, and never taken from the OS setting.

- **Tokens switch, classes don't.** Palette utilities read `--c-*` variables; `html.dark` in `globals.css`
  redefines them. Feature code keeps using `text-ink`, `bg-surface`, `bg-paper` and never writes `dark:`.
- **Dark values:** `paper` #161012, `surface` #201719, `surface-sunken` #2a1f23, `line` #3b2d33,
  `line-strong` #54454b; `ink` #f4ece8, `ink-soft` #cdbfb9, `ink-muted` #ab9d96; text accents lighten
  (`burgundy` #e0a3b2, `rani` #f06a9d, `rani-deep` #f59cbb, `peacock` #5ec9be, `champagne-deep` #dcbb80,
  status #63c98f / #e8b250 / #f2877b / #88b0f0) and `-subtle` washes become low-light tints of the same hue.
  `oxblood` used as text becomes #f0b7c5.
- **Light islands.** Anything already on a deep or saturated fill keeps the light palette inside it, so
  paper text stays light and the fill stays deep: the sidebar, `bg-oxblood`, `bg-primary`, solid status and
  gold fills, the featured stat, selected chips and tabs, the film strip, toasts and marketing `.tone-dark`
  bands. The list lives in `globals.css`; a new dark fill goes on it.
- **antd** takes values, not variables: `features/bookings/antd-theme.ts` holds its light and dark maps.
- Use `var(--c-*)` (not `var(--color-*)`) when CSS or inline styles need a palette colour, so light
  islands work.

## Motion

Only in response to a person's action (menus, dialogs, toasts, expanding, hover). 150–200ms with
`--ease-out-soft`; progress bars ease to their value over 500ms. Primary buttons deepen and lift their
glow on hover and press down 1px; clickable cards lift 2px (`hover-lift`, motion-safe only); tab and chip
changes cross-fade colour. No page-load entrances. `prefers-reduced-motion` is honoured globally.

## Non-negotiables

1. Never add a colour, font, radius, shadow or gradient for one feature. Extend tokens here first, with a reason in `DESIGN_DECISIONS.md`. A new UI library needs an ADR (see ADR 0015).
2. Text contrast ≥ 4.5:1; focus ring always visible (burgundy).
3. One primary (CTA gradient) button per view; secondary = outline; tertiary = ghost; destructive = `destructive`.
4. Labels on every control; one h1 per page; colour never the only signal (badges carry text and a dot).
