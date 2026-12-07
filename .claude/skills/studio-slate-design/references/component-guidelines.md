# Component guidelines

The catalog (what exists, where) is `docs/design/COMPONENT_CATALOG.md`. This file is about using them well.

## Choosing

| Need | Use | Not |
|---|---|---|
| Page title | `PageHeader` | A bare `<h1>` |
| Group of related content | `Section` (+ `Panel` when it needs a surface) | Wrapping every block in a card |
| Several views of one thing | `SubNav` links (`?tab=` for detail tabs) | Client-only `Tabs` that lose the URL |
| 3–5 related figures | `StatGroup` strip | Big separate cards |
| Dashboard headline figures | `StatGroup variant="cards"`, ≤ 4, one `featured` | Coloured icon cards |
| Rows of records | `Table` in `Panel flush` | Cards per record on desktop |
| Row's secondary actions | `RowActions` | Loose text buttons |
| Quick create/edit (≤ 6 fields) | `Dialog` | A new page |
| Long create/edit | Form page with `FormSections` | A giant dialog |
| Confirm destructive | `AlertDialog` naming the thing | `window.confirm` |
| Status | `Badge` semantic variant (dot + word) | Coloured text |
| Nothing to show | `EmptyState` with tone, next step + action | "No data" |
| What to do next | `NextStep` with one primary button | Several equal buttons |
| How far along | `ProgressMeter` / `Stat progress` + words | A bar alone |

## Component standards

- Props are typed; variants are unions (`variant: "strip" | "cards"`), not booleans that combine badly.
- Composition over configuration: pass children/slots (`actions`, `meta`) rather than adding flags.
- Every interactive element is a real `<button>`/`<a>`/form control with an accessible name.
- Loading: a skeleton in the shape of what is coming (`RowsSkeleton`, `StatsSkeleton`, `CardsSkeleton`), never
  a lone spinner; disable submit and show "Saving…" while pending.
- Empty: `EmptyState` with the topic `tone`, what will appear here, and the one action that makes it appear.
- Next step: when the data says what comes next, a `NextStep` card whose button is the page's primary.
- Errors: `ErrorState` for queries (with retry), `Field` error text for inputs (from Zod or `ApiError.fields`),
  toast for mutation failures that aren't tied to a field. Switch on `ApiError.code`, never on message text.
- Success: toast in the same words as the button ("Payment recorded"), and invalidate the narrowest query keys.
- Feature components live in `src/features/<feature>/`; promote to `src/components/` only when a second
  feature needs it, and update the catalog.

## Snippets

```tsx
// Status
<Badge variant="warning">Part paid</Badge>

// Row menu
<RowActions label={`Actions for ${task.title}`} actions={[
  { label: "Edit", onSelect: () => setEditing(task) },
  { label: "Delete", onSelect: () => remove.mutate(task.id), destructive: true },
]} />

// Field
<Field label="Daily rate (₹)" htmlFor="rate" hint="Used to estimate crew cost" error={errors.rate?.message}>
  <Input id="rate" inputMode="numeric" aria-invalid={!!errors.rate} {...register("rate")} />
</Field>

// Button-styled link
<Link href="/bookings/new" className={buttonVariants({ variant: "outline" })}>New booking</Link>
```

## Changing shared components

Shared components and tokens are changed deliberately, by one owner at a time: update the component,
`COMPONENT_CATALOG.md`, and `DESIGN_DECISIONS.md` together, then run the full Playwright suite, because a
shared change touches every page.
