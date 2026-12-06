# ADR 0015 — Ant Design and daisyUI alongside shadcn, scoped to booking surfaces

**Status:** Accepted (2026-12-06, approved by the owner). Amends the "Web" row in CLAUDE.md. shadcn (Base UI style) stays the default component layer everywhere else.

## Context
The booking form became a step-by-step wizard, and the booking detail page was redesigned. Two of its pieces were built with outside libraries instead of our shadcn primitives:

- **Ant Design (`antd` 6)**: `Select` for searchable pickers and an inline `Calendar` for choosing a function's date. **`dayjs`** comes with it, because antd's date components use dayjs values.
- **daisyUI 5** (a Tailwind plugin, dev dependency): `daisy-card` for the booking hero and function cards.

CLAUDE.md requires asking before a stack change. The owner reviewed these on 2026-12-06 and chose to keep them.

## Decision
- **antd is allowed only in booking surfaces** (`features/bookings/booking-form.tsx` today). Each use sits inside a `ConfigProvider` whose theme maps to Studio Slate tokens: primary `oxblood-hover`, border `line-strong`, text `ink`, container `surface`, radius 8px (`rounded-lg`), control height 40px and font `var(--font-sans)`. A popup is mounted next to its trigger so it stays inside the open dialog or sheet.
- **dayjs is used only to talk to antd components.** Everywhere else, dates use `date-fns` and ISO strings, as before. Values leave the form as ISO dates (`YYYY-MM-DD`).
- **daisyUI is opt-in and fenced off.** The plugin is configured in `globals.css` with `root: ".daisyui"` and `prefix: "daisy-"`. Only elements inside a `.daisyui` wrapper get its styles, and only `daisy-*` classes are its own, so it can't restyle shadcn components. Its root colour, scrollbar, scroll lock, SVG and theme-controller rules are excluded. Studio Slate tokens set the colours, borders, radius and shadows of daisy cards (`booking-surface.module.css`), not a daisyUI theme.
- **Anywhere else, use shadcn/ReUI.** A new antd or daisyUI use outside booking surfaces needs a new entry in `docs/design/DESIGN_DECISIONS.md` and an update to this ADR's scope.

## Alternatives considered
- **Rebuild the wizard's pickers and calendar with shadcn `Select`/`Calendar` (react-day-picker).** This adds no dependencies and gives one look everywhere, but the owner preferred how the antd controls behave.
- **Style the cards with plain Tailwind classes on `Panel`.** This adds no plugin. daisyUI was kept because the redesign already uses it and the prefix and root keep it contained.

## Trade-offs
- **Bundle size:** antd adds weight to the booking routes. Keep imports per component (`import { Select } from "antd"` tree-shakes in antd 6), and never import antd from shared or layout code, so other routes, the gallery and the selection pages don't load it.
- **Two component systems:** antd and Base UI handle focus, keyboard and ARIA differently. Booking controls must still pass our rules: a label on every control, a visible burgundy focus ring, 40px height and stable accessible names for Playwright.
- **Colour drift:** the antd theme object holds hex values that copy our tokens. A token change in `globals.css` must also change it. This could later move into one shared `lib/antd-theme.ts`.
- **Two date libraries:** dayjs and date-fns both ship on booking routes. This is a small cost, kept local.

## Revisit when
- antd spreads past booking surfaces.
- The booking routes' JS grows enough to slow first load on low-end Android.
- antd or daisyUI changes how it themes in a way that breaks token mapping.

The fallback is the shadcn `Select` and `Calendar` already in `components/ui/`.
