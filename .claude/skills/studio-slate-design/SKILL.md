---
name: studio-slate-design
description: Use whenever creating, modifying, redesigning, reviewing or optimizing any Studio Slate frontend page, component, form, navigation, layout, CSS, design token or user interaction. Automatically apply the Studio Slate Oxblood Editorial Luxury design system, UX principles, page patterns and component standards.
---

# Studio Slate design

Studio Slate (the product name; the UI reads it from `frontend/src/lib/brand.ts`) is a web app for Indian
wedding photography studios. It has one design identity, **Oxblood Editorial Luxury**, one visual language
and one UX philosophy. This skill keeps every frontend change inside that identity, so a page built today
looks like it was designed by the same team as the rest of the app.

## Before you write UI

1. **Invoke the `frontend-design` skill** (installed globally) and follow its principles. Studio Slate's brief
   pins the aesthetic, so frontend-design governs *how* you make choices; the Studio Slate system below governs
   *which* colours, fonts and components you use. Where they differ, the Studio Slate system wins.
2. **Read the source of truth** (short files):
   - `docs/design/DESIGN_SYSTEM.md`: tokens, type, space, shape, non-negotiables
   - `docs/design/PAGE_ARCHITECTURE.md`: IA, templates, and the status of each section on the seven core pages
   - `docs/design/COMPONENT_CATALOG.md`: what already exists and when to use it
   - `docs/design/DESIGN_DECISIONS.md`: why things are the way they are
3. Look at the nearest existing page that does something similar and match it.

## How to work (UX before UI)

Follow the sequence in `references/ux-patterns.md`: objective and persona → information architecture →
groups → primary/secondary actions → template → components → tokens → states and interactions →
responsive → verify. Do not start by restyling components; decide what the page is for first. Do not force
every page into one layout: pick the template from `references/page-layouts.md` that fits the task.

Only build sections that real data supports. `PAGE_ARCHITECTURE.md` marks each idea as Built, Data exists,
or Needs PRD/API; anything in the last group, and anything in CLAUDE.md's "Do NOT build" list, needs the
owner's go-ahead. Never fake data, never add a control that does nothing.

## The rules that matter most

- **Tokens only.** Colours, fonts, radii, shadows and widths come from `frontend/src/app/globals.css`
  (`oxblood`, `rani(-deep/-subtle)`, `peacock(-subtle)`, `ink`, `paper`, `surface`, `surface-sunken`,
  `champagne(-deep/-light/-wash/-subtle)`, `burgundy`,
  semantic `success|warning|danger|info`). No hex values or new fonts in feature code. If the system truly
  lacks something, extend the tokens and record why in `DESIGN_DECISIONS.md`.
- **Type:** Cormorant Garamond (`font-display`; h1/h2 automatically) for titles, wedding names, big dates
  and figures at 20px+. Inter for everything operational: nav, forms, tables, labels, inline money.
- **Lively, through the system (2026-12-08):** oxblood is the anchor; rani pink is the energy (primary
  buttons via the CTA gradient, active states, progress); gold (`champagne`) celebrates (featured, markers,
  money tiles); peacock marks photos, sharing and guest AI. Pick a topic **tone** for icon tiles, empty states
  and next-step cards (`components/shared/tone.ts`) instead of colouring by hand. Gold is never text on light
  (use `champagne-deep`). One primary button per view.
- **Always show the next step:** a `NextStep` card, a FlowStep marked next, or a primary action that is
  obviously it. Skeletons in the shape of the content while loading; empty states that invite the action.
- **Reuse before you build:** PageHeader, Section, Panel, SubNav, StatGroup/Stat, Table in Panel flush,
  RowActions, FormSections/Field/FormActions, Dialog, EmptyState/ErrorState/RowsSkeleton, Badge. Details
  and code in `references/component-guidelines.md`.
- **Avoid generic SaaS:** only the gradients listed in `DESIGN_SYSTEM.md` (brand, CTA, sidebar, hero wash, workspace wash, progress, rule), no glass, neon or glow on text, no whole cards filled with a tone colour, no all-caps eyebrows, italic one-word accents, decorative charts or page-load animations.
- **Engineering:** App Router; Server Components by default and `"use client"` at the leaf; TanStack Query
  for server state via `features/*/api.ts` hooks and `api` + `call()`; React Hook Form + Zod for validated
  forms; never hand-write API types; keep business rules in FastAPI; small components; no dead code; no new
  dependencies without a reason (a new UI library needs an ADR; antd and daisyUI are limited to booking surfaces, ADR 0015).
- **Accessibility:** labels on every control (tests rely on them), one h1, visible burgundy focus ring,
  contrast ≥ 4.5:1, colour never the only signal, 40px controls (44px on public phone pages).

Visual detail, with examples, lives in `references/visual-language.md`.

## Verify before you call it done

1. `cd frontend && npm run typecheck && npm run lint && npm test` and prettier on changed files.
2. If the change is visible, open it in the built-in browser at 1366px, 768px and 375px. Check hierarchy,
   spacing, alignment, overflow (`document.documentElement.scrollWidth` equals the viewport width) and
   every state you added. Never open or screenshot pages that can show real wedding photos (CLAUDE.md
   hard rule 1); read their text with `get_page_text` instead.
3. Run the Playwright specs that cover the page (`npx playwright test <spec>`); update specs when a visible
   name or flow changed on purpose.
4. Self-review against `references/visual-language.md` → "Review checklist".

## Subagents

When you delegate frontend work, tell each subagent to use this skill (`studio-slate-design`) and
`frontend-design`, to read `docs/design/`, to touch only the files it owns, and to report every visible
name or flow change so tests can be updated. Shared tokens and components are changed by the lead only.
