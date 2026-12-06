# Visual language

Exact values are in `docs/design/DESIGN_SYSTEM.md` and `frontend/src/app/globals.css`. This file explains how
to *use* them, with examples.

## The feel

An editorial wedding album bound in oxblood leather: rose-ivory pages, espresso type, a serif that feels
printed, and a thin champagne foil used sparingly. Calm, structured, generous with space, never ornamental.
The memorable moments are typographic (Cormorant titles and figures) and the film strip of a wedding's
functions. Everything else stays quiet.

## Colour in practice

| Situation | Do | Don't |
|---|---|---|
| Primary action | `<Button>` (oxblood) | Champagne or burgundy buttons |
| Secondary actions | `variant="outline"` | A second oxblood button |
| Selected chip / segmented choice | `border-oxblood bg-oxblood text-paper` | Brand colour for unselected states |
| Text that should feel "golden" | `text-champagne-deep` | `text-champagne` on ivory (2.4:1) |
| Accent on the sidebar / oxblood | `text-champagne-light` for text, `text-champagne` icons, `before:bg-champagne` marker; the gradient comes from `bg-oxblood` itself | White glows, new gradients, `text-champagne` on text (4.1:1 on the light end) |
| Status | `Badge variant="warning"` + words | Coloured text alone |
| Quiet fills | `bg-surface-sunken` (parchment), `bg-champagne-subtle` | New tints |
| Hover on light rows | `hover:bg-paper` (built into TableRow) | Shadows on hover |

## Type in practice

```tsx
<h1 className="text-ink text-title font-semibold">Priya & Arjun wedding</h1>   // Cormorant via h1
<h2 className="text-ink text-section font-semibold">Payments received</h2>      // Cormorant via h2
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
- `shadow-overlay` only on things that float (menus, dialogs, sheets).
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
- [ ] One oxblood primary button; others outline/ghost; destructive last
- [ ] Champagne only as accent; text uses `champagne-deep`
- [ ] Tables in `Panel flush`, figures right-aligned `tabular-nums`, row actions in `RowActions`
- [ ] Loading, empty and error states present and worded as next steps
- [ ] No gradients beyond the listed ones (brand gradient via `bg-oxblood`/`bg-primary`, booking hero/date tile, photo scrim); no glass, coloured cards, icon grids, all-caps labels, entrance animations
- [ ] antd/daisyUI only on booking surfaces (ADR 0015); shadcn/ReUI everywhere else
- [ ] Works at 375px without horizontal scroll; touch targets ≥ 40px (44px public)
- [ ] Contrast ≥ 4.5:1; focus ring visible; labels on all controls
