# Visual language

Exact values are in `docs/design/DESIGN_SYSTEM.md` and `frontend/src/app/globals.css`. This file explains how
to *use* them, with examples.

## The feel

An editorial wedding album bound in oxblood leather, opened on the day of the wedding: rose-ivory pages,
espresso type, a serif that feels printed, gold foil, and the rani pink and peacock of the celebration
itself (2026-12-08, owner request for vibrant colour and depth). Structured and generous with space, lively
but never ornamental: colour marks topics (tone tiles), actions (CTA gradient) and status (badges); depth
comes from brand-tinted shadows and soft washes. The memorable moments are typographic (bold Cormorant
names and figures), the film strip, and the one next step on each page.

## Colour in practice

| Situation | Do | Don't |
|---|---|---|
| Primary action | `<Button>` (CTA gradient + rani glow, built in) | Hand-made gradient buttons, a second primary |
| Secondary actions | `variant="outline"` (blush hover) | A second primary button |
| Selected chip / segmented choice / active pill tab | `bg-primary text-paper shadow-cta` (FilterChips, SubNav `prominent` do it) | Brand colour for unselected states |
| A topic's icon | `Section icon tone=…`, `Stat accent=…`, `EmptyState tone=…` (`TONE_TILE` in `shared/tone.ts`) | Hand-coloured tiles, a different colour per item in a list |
| The next thing to do | `NextStep` card with one primary button | A banner of several buttons |
| How far something has got | `ProgressMeter` / `Stat progress` + the figure in words | A bar alone |
| Text that should feel "golden" | `text-champagne-deep` | `text-champagne` on ivory (2.3:1) |
| Rani text | `text-rani-deep` on tints, `text-rani` on white/paper at ≥ 14px | `text-rani` on `rani-subtle` for small text |
| Accent on the sidebar / oxblood | `text-champagne-light` for text, `text-champagne` icons, `before:bg-champagne` marker | `text-champagne` for text on the light end |
| Status | `Badge variant="warning"` + words | Coloured text alone |
| Quiet fills | `bg-surface-sunken`, `bg-champagne-subtle` (blush), `bg-hero` for context cards | New tints, whole cards in a tone colour |
| Hover on light rows | built into TableRow (blush) | Shadows on table rows |
| Clickable cards | `hover-lift` | Custom transforms/shadows |

## Type in practice

```tsx
<h1 className="text-ink text-title font-bold">Priya & Arjun wedding</h1>       // Cormorant via h1
<h2 className="text-ink text-section font-bold">Payments received</h2>          // Cormorant via h2
<h3 className="text-ink text-subsection font-semibold">Haldi</h3>               // Inter
<p className="font-display text-3xl font-semibold">₹2,50,000</p>               // big figure: Cormorant
<td className="text-right tabular-nums">₹2,50,000</td>                          // table money: Inter
<p className="text-ink-muted text-caption">Due 12 Nov</p>
```

Wedding and couple names may use `font-display` when they are the subject of a block (headers, agenda
items at 18px+). In table cells they stay Inter.

## Shape and depth

- Cards (`Panel`, stat cards, form sections) `rounded-2xl border border-line bg-surface shadow-card`. Organise content in cards.
- Inputs/buttons `rounded-lg`; menu items `rounded-md`; badges `rounded-full` with a dot.
- `shadow-raised` for the featured stat and hover lift; `shadow-cta` comes with primary buttons, selected
  chips and active pill tabs; `shadow-overlay` only on things that float (menus, dialogs, sheets, toasts).
- Dividers: `border-line` 1px; between sections use space, not rules.

## Space

Sections are 40px apart (`space-y-section` via `PageContainer`), content inside a section 16px. Panels pad
20–24px. Group related content into cards; key numbers go in stat cards. White space is part of the
luxury: don't fill it with decoration.

## Iconography

lucide-react only, 16px (`size-4`) in UI, 20px in the phone top bar, `aria-hidden` when next to text,
stroke style untouched, colour inherits text. Icons support labels; they never replace them (except
icon buttons, which need `aria-label`).

## Imagery

Photography leads on public pages (gallery, portfolio): images large, chrome minimal. In the studio app,
photos appear only where the task needs them (Photos tab, gallery settings). Never place stock photos or
decorative images in the app.

## Review checklist

- [ ] Only tokens; no hex values, no new fonts, no arbitrary `rounded-[…]`/`shadow-[…]` in feature code
- [ ] One h1 (Cormorant), h2s for sections, Cormorant nowhere below 20px
- [ ] One primary button (or the NextStep's); others outline/ghost; destructive last
- [ ] Champagne/gold only as accent; text uses `champagne-deep`; rani text uses `rani-deep` on tints
- [ ] Icon tiles use the topic tone (brand bookings, gold money, peacock photos, info people)
- [ ] The page says what to do next (NextStep, FlowStep "next", or a primary action that is obviously it)
- [ ] Tables in `Panel flush`, figures right-aligned `tabular-nums`, row actions in `RowActions`
- [ ] Loading uses shaped skeletons (no lone spinner); empty and error states present and worded as next steps
- [ ] Only the gradients listed in DESIGN_SYSTEM.md (via `bg-oxblood`, `bg-primary`, `bg-sidebar`, `bg-hero`, `bg-workspace`, `rule-accent`, `--progress-gradient`); no glass, neon, whole coloured cards, all-caps labels, entrance animations
- [ ] antd/daisyUI only on booking surfaces (ADR 0015); shadcn/ReUI everywhere else
- [ ] Works at 375px without horizontal scroll; touch targets ≥ 40px (44px public)
- [ ] Contrast ≥ 4.5:1; focus ring visible; labels on all controls
