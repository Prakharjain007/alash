---
paths:
  - "frontend/src/**/*.tsx"
  - "frontend/src/**/*.ts"
  - "frontend/src/**/*.css"
  - "frontend/tests/e2e/**/*.ts"
  - "docs/design/**/*.md"
---

# Frontend design rules (Studio Slate)

You are editing Studio Slate frontend code. Before changing UI:

- Invoke the `studio-slate-design` skill and the `frontend-design` skill, and follow them.
- Treat `docs/design/DESIGN_SYSTEM.md` as the source of truth for colour, type, spacing, radius and depth;
  `docs/design/PAGE_ARCHITECTURE.md` for page structure and what may be built;
  `docs/design/COMPONENT_CATALOG.md` for what to reuse.
- Use tokens from `frontend/src/app/globals.css` only. No hex values, new fonts, arbitrary radii or shadows
  in feature code. Extending the system means updating `globals.css`, the docs and `DESIGN_DECISIONS.md` together.
- Decide the page's purpose, groups and primary action before styling. Don't force one layout everywhere.
- Reuse shared components (`src/components/layout`, `src/components/shared`, `src/components/ui`) before
  writing new ones; keep feature-specific pieces in `src/features/<feature>/`.
- Keep accessible names stable (Playwright uses labels and button names); if one must change, update the spec.
- Verify: typecheck, lint, unit tests, the relevant Playwright spec, and the rendered page at 1366/768/375px
  (never screenshot pages that can show real wedding photos).
- Subagents doing frontend work get the same instructions: use `studio-slate-design` + `frontend-design`, read
  `docs/design/`, own a clear set of files, and leave shared tokens/components to the lead.
