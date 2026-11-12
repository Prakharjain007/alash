# UX patterns

## The design sequence (every new page or redesign)

1. **Objective:** write one sentence: "<persona> comes here to <task>." If you can't, the page isn't defined.
2. **Persona:** owner/manager (everything, money), photographer/editor (their functions, no money), couple
   (selection on a phone), guest (find own photos, once, on a phone). Permissions come from `useCan()`;
   the UI hides what a role can't do, the API enforces it.
3. **Information architecture:** list everything the page could show, then rank it: what must be visible
   without scrolling, what is secondary, what belongs elsewhere (another tab, page or nothing).
4. **Group:** related information together, unrelated apart; one topic per Section.
5. **Actions:** one primary action for the page; secondary actions next to the content they affect;
   destructive actions last, behind confirmation.
6. **Layout:** choose the template (`page-layouts.md`) that fits the task, not the one you used last.
7. **Components:** reuse from the catalog; feature-specific pieces stay in the feature folder.
8. **Design system:** tokens, type roles, spacing roles.
9. **Interactions and state:** loading, empty, error, success, disabled, pending; optimistic only when safe.
10. **Responsive:** design the phone version deliberately (stack, agenda instead of grid, sheet instead of side panel).
11. **Verify:** render it, look at it, fix what you see.

## Recurring flows

- **Create:** button (primary) → dialog or form page → validation inline → submit disabled while pending →
  toast + the new item visible where the user expects it (list refreshed or navigation to detail).
- **Edit:** from the record's header or its row menu → same form prefilled → unsaved changes kept on errors.
- **Delete/cancel:** row menu or header → AlertDialog naming the record and consequence → toast → list updated.
- **Filter/search:** above the table, left-aligned; state in the URL when it should survive reloads.
- **Tabs on a detail page:** `?tab=` so links, back/forward and tests work.
- **Locked areas (billing):** a clear locked state with what to do, never a blank page.
- **Empty states:** say what this place is for and offer the first action.
- **Warnings that don't block** (crew clashes): show inline at the moment of decision, allow continuing.

## Writing

Plain, specific, active, sentence case. Buttons say what happens ("Save booking", "Record payment"); the
toast echoes it ("Booking saved"). Errors say what went wrong and how to fix it, without apologising.
Name things the studio's way: functions, POCs, crew, selection, album; not "entities", "records", "items".

## Mobile and low-end Android

Public routes must stay light: no new client libraries, lazy images, 44px targets, sticky primary action.
Studio pages on phones: no horizontal page scroll; tables scroll inside their panel with the action column
pinned; dialogs fill the width; navigation in a sheet.

## Accessibility

Semantic HTML first; labels on all inputs; `aria-current` on nav; headings in order; focus returns to the
trigger after dialogs; status changes announced (`aria-live` for counters); colour never the only signal;
WCAG 2.2 AA contrast.
