# Component catalog

Use these before writing new UI. Feature-specific pieces stay in `src/features/<feature>/`. Add a shared
component only when two or more features need it, and list it here.

## Layout — `src/components/layout/`

| Component | Props | Use |
|---|---|---|
| `AppShell` (`app-shell.tsx`) | — | Oxblood sidebar, grouped nav, phone top bar + sheet. Rendered by `app/(studio)/layout.tsx` |
| `PageContainer` (`page.tsx`) | `width: "page" \| "detail" \| "form"` | Width + `space-y` between sections |
| `PageHeader` | `title, description?, actions?, back?: {href,label}, meta?` | The only h1. Actions: secondary first, primary last |
| `Section` | `icon?, eyebrow?, title?, description?, actions?, id?` | h2 group. `icon` (lucide) shows a parchment tile so sections are told apart; one icon per topic. Eyebrow is a short sentence-case context label |
| `Panel` | `flush?` | The card: surface, `rounded-2xl`, 1px line, `shadow-card`; `flush` for tables/lists |
| `SubNav` (`sub-nav.tsx`) | `items: {href,label,match?}[], label` | Tabs as links; `match: "query"` for `?tab=` |
| Settings layout | — | `app/(studio)/settings/layout.tsx` side list |
| `PlanCards`, `ChoosePlanDialog` (`features/subscription/plan-picker.tsx`) | `sub, onChoose, className?` / `plan, sub, prefill, onClose` | Plan catalogue as cards (price, GST, limits, placeholder badge) and the confirm dialog with the server's quote; onboarding and Settings › Plan |
| `BrandLockup` (`brand.tsx`) | `onDark?, size?: sm\|md\|lg, href?` | Platform mark + wordmark: sign-in, onboarding, invite, landing, sidebar foot, phone top bar |
| `SlateGlyph` | `className` | The platform mark (film slate) alone (`currentColor`): champagne on oxblood, champagne-deep on light |
| `FileDrop` (`shared/file-drop.tsx`) | `accept, label, hint?, onFile, busy?, disabled?` | Drop zone that is also a file button (keyboard and phone friendly). Quotation uploads |
| `PoweredBy` | `className` | "Powered by Studio Slate" credit at the foot of client gallery, guest and portfolio pages; inherits the page colour; links to `/register`, plus a Privacy link |
| `LegalLinks`, `LegalDoc`, `LegalSection`, `LegalList` (`legal.tsx`) | `className` / `title, intro` | Policy footer links (Terms, Privacy, Refunds, Contact) and the long-form layout of the `(legal)` pages; business details come from `lib/legal.ts` |

## Data display — `src/components/shared/`, `src/components/ui/`

| Component | Use |
|---|---|
| `StatGroup` + `Stat` (`stat.tsx`) | Stat cards with large numbers (default `variant="cards"`); `icon` adds a tile; at most one `featured` (oxblood) per group; `tone` for status; `columns` fixes the count. `variant="strip"` only for a dense set of 5+ related figures |
| `Table` family (`ui/table.tsx`) | Inside `Panel flush`. Roomy edge padding, ink-soft headers, sticky last column on phones |
| `RowActions` (`row-actions.tsx`) | "…" row menu; `label="Actions for <name>"`; destructive items last |
| `Badge` (`ui/badge.tsx`) | `success \| warning \| danger \| info \| neutral` pills carry a dot + text. Domain wrappers: `StatusBadge` (bookings), `PaymentStateBadge` (billing) |
| `FilmStrip` (`film-strip.tsx`) | A wedding's functions as frames; the brand's signature element. Use for function sequences only |
| `Pager` (`features/billing/parts.tsx`) | Page navigation for long lists |
| `MoneyByMonthChart`, `SeasonChart` (`charts.tsx`) | shadcn/ReUI Chart (recharts). Load with `next/dynamic` so recharts only ships where a chart is shown. Oxblood main series, champagne comparison, burgundy line. Always pair with a text summary |
| `BillingRangeFilter` + `useBillingRange` (`features/billing/date-range.tsx`) | One period for the whole billing area, kept in the URL; presets plus custom from/to |
| `BookingLinks` (`features/gallery/booking-links.tsx`) | Strip between the booking's figures and tabs: couple's selection link, view-only link, guest link + event code, QR poster |
| `FlowStep` (`flow-step.tsx`) | One step of a real sequence that opens in place (accordion item): number (tick when done, oxblood when it's the next step), title, one-line summary of where it stands, chevron. Several may be open. Use only when the content is a sequence the studio works through; the booking's Gallery tab uses four |
| `StudioLinks` + `SocialIcon` (`studio-links.tsx`, `social-icon.tsx`) | The studio's WhatsApp, Instagram, Facebook, YouTube, website and custom links as pills with their logos (Simple Icons, `currentColor`) on client and guest pages |
| Row separation | Built in: table header tint, alternate-row shading (`TableRow`, lists directly inside a `Panel`) and darker dividers |

## Forms — `src/components/shared/form-layout.tsx`

| Component | Use |
|---|---|
| `FormSections` / `FormSection` | Long forms: each section is a card, title + one-line purpose left, fields right |
| `Field` | Label (+ required marker) + control + hint or error, ids wired for `aria-describedby` |
| `FormActions` | Cancel then primary, right-aligned, below the cards |
| `PhoneInput` (`phone-input.tsx`) + `mobile` / `optionalMobile` (`lib/phone.ts`) | Every mobile field: fixed +91, digits only, exactly 10 starting 6-9. Defaults from stored E.164 via `toLocalMobile` |
| Required marker | `Field required` / `Label required` add a CSS asterisk (not part of the label text, so tests and screen-reader names stay exact) |
| `DatePicker` (`date-picker.tsx`) | Every date field. Type ("12/12/2026", "2026-12-12", "12 Dec 2026") or pick from the calendar; value is an ISO date. Use through RHF `<Controller>`. Public phone pages keep the native date input |
| `Calendar`, `Popover` (`ui/`) | From the shadcn/ReUI registry (react-day-picker). Use for any inline calendar |
| Dropdowns | `NativeSelect` (styled with a chevron; native picker on phones) for choices; `DropdownMenu` for actions |
| Primitives | `Input`, `Textarea`, `Checkbox`, `Select` (`ui/`). React Hook Form + Zod where validated |

## Overlays and feedback

| Component | Use |
|---|---|
| `Dialog` | ≤ 6 fields or a focused task. Title (Cormorant), one-line description, fields, footer Cancel + primary |
| `Sheet` | Side panels (notifications, phone nav) |
| `AlertDialog` | Confirm destructive or irreversible actions; name the thing being changed |
| `DropdownMenu` | Menus; `shadow-overlay` |
| `EmptyState`, `ErrorState`, `RowsSkeleton`, `FieldError` (`states.tsx`) | Every list/section has loading, empty and error states. Empty states say what to do next |
| Toasts (`sonner`) | Confirm a completed action in the same words as its button ("Payment recorded") |

## Buttons

`variant`: `default` (oxblood, one per view) · `outline` · `secondary` (parchment) · `ghost` · `destructive` · `link`.
`size`: `default` 40px · `sm` 36px · `lg` 44px · `icon` 40px · `icon-sm` 32px. For links styled as buttons use
`buttonVariants({...})` (already merged with tailwind-merge).

## Not provided (on purpose)

No global search box (no search endpoint), no dark theme in V1.

## Adding more components (ReUI)

`components.json` has the ReUI registry (`@reui`, style `base-nova` = Base UI). Add a stock component with
`npx shadcn add <name>` and a ReUI one with `npx shadcn add @reui/<name>`; answer **no** when it asks to
overwrite existing `ui/` files. Then restyle it to Studio Slate tokens and list it here.

## Marketing site — `src/components/marketing/`

| Component | Use |
|---|---|
| `SiteHeader`, `SiteFooter`, `CtaBand` | Rendered by `app/(marketing)/layout.tsx` on every marketing page |
| `MarketingSection`, `PageHero` (`section.tsx`) | Section width, spacing, h2 + lede and tones (`paper`, `surface`, `sunken`, `oxblood`, `ink`); the page's one h1 with the trial CTA |
| `BrowserFrame`, `PhoneFrame` (`frames.tsx`) | Device chrome around a real screenshot (`screen` key from `features/marketing/site.ts` `SCREENS`) or a screen drawn in code |
| `MotionRoot`, `TiltOnScroll`, `PointerTilt`, `Reveal` (`motion.tsx`) | Scroll- and pointer-driven motion; `Reveal` at most once or twice per page |

Routes, nav, CTA hrefs, the feature list and screenshot metadata live in `src/features/marketing/site.ts`.
