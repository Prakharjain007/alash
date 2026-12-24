# Component catalog

Use these before writing new UI. Feature-specific pieces stay in `src/features/<feature>/`. Add a shared
component only when two or more features need it, and list it here.

## Layout — `src/components/layout/`

| Component | Props | Use |
|---|---|---|
| `AppShell` (`app-shell.tsx`) | — | Oxblood sidebar, grouped nav, phone top bar + sheet. Rendered by `app/(studio)/layout.tsx` |
| `PageContainer` (`page.tsx`) | `width: "page" \| "detail" \| "form"` | Width + `space-y` between sections |
| `PageHeader` | `title, description?, actions?, back?: {href,label}, meta?, eyebrow?, plain?` | The only h1. Actions: secondary first, primary last. `eyebrow` = a gold context line above the title (date, area); a rani-to-gold rule sits under it unless `plain` (inside a hero card). The back link is the breadcrumb pill |
| `Section` | `icon?, tone?, look?, eyebrow?, title?, description?, actions?, id?` | h2 group. `look`: `plain` (default), `band` (heading on an oxblood band, light text, gold icon, actions on a light pill; at most two per page, for what the page is mostly about) or `ruled` (heading over a rani-to-gold rule, for supporting sections). `icon` (lucide) shows a tone tile (`tone`: brand bookings, gold money, peacock photos, info people) so sections are told apart; one icon per topic. Eyebrow is a short sentence-case context label |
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
| `Table` family (`ui/table.tsx`) | Inside `Panel flush`. Roomy edge padding, ink-soft headers. When it doesn't fit, it steps down by itself: first `compact` (tighter cells, 13px), then `cards` (one card per row, headers as labels, the first cell as the title, a last "Actions" column along the foot). `stack={false}` keeps a grid that must stay a table |
| `RowActions` (`row-actions.tsx`) | "…" row menu; `label="Actions for <name>"`; destructive items last |
| `Badge` (`ui/badge.tsx`) | `success \| warning \| danger \| info \| neutral` pills carry a dot + text. Domain wrappers: `StatusBadge` (bookings), `PaymentStateBadge` (billing) |
| `FilmStrip` (`film-strip.tsx`) | A wedding's functions as frames; the brand's signature element. Use for function sequences only |
| `Pager` (`features/billing/parts.tsx`) | Page navigation for long lists |
| `MoneyByMonthChart`, `SeasonChart`, `TrendChart` (`charts.tsx`) | shadcn/ReUI Chart (recharts, MIT). Load with `next/dynamic` where it matters so recharts only ships where a chart is shown. Oxblood-to-rani gradient bars for the main series, gold gradient for the comparison, burgundy line; `TrendChart` is one series as a rani area. Interactive: the hovered bar is outlined, the tooltip gives exact figures and legend chips show or hide a series. Always pair with a text summary |
| `BillingRangeFilter` + `useBillingRange` (`features/billing/date-range.tsx`) | One period for the whole billing area, kept in the URL; presets plus custom from/to |
| `AlbumSelectionTab`, `FindMeTab` (`features/gallery/booking-gallery-tabs.tsx`) | The booking's two sharing flows, same shape top to bottom: a status card (hero wash, tone tile, "Links are live" badge, one next action, Stop sharing), a `band` section of `LinkCard`s, a `ruled` work section (picks and reports / usage and people), then `SettingsArea` |
| `LinkCard` (`features/gallery/link-card.tsx`) | One link to send, as a card: tone rule on top (rani = album selection, peacock = Spotlight, gold = viewing), icon tile, who it is for, the link in a sunken mono field, what goes with it (PIN, album ID, event code), a gold `card` Copy button, then WhatsApp/QR as outline or ghost. Message opens `ShareLinkDialog` |
| `SettingsArea` (`features/gallery/gallery-settings.tsx`) | A flow's settings on a recessed parchment surface with a dashed edge, so they read apart from the work above: an Essentials card with the two or three controls people change, then "More options" as an accordion with a one-line summary per group. Controls save on change. Never label anything "default" |
| `FIND_ME` (`features/gallery/find-me.ts`) | The one product name for guest face search. Use the constant in studio UI; never "selfie search" or "face search" in copy |
| `PhoneActions` (`phone-actions.tsx`) | A phone number with one-tap Call and WhatsApp icon buttons; `name` makes the labels unique in lists. Use wherever a client, contact or crew mobile shows |
| `ShareConfirmationDialog` (`features/bookings/share-confirmation-dialog.tsx`) | After a booking is saved (`?share=1`) or from Share booking: ready, editable WhatsApp messages for the family and each crew member. Opens WhatsApp on the studio's phone; nothing is sent by us |
| `QuoteLayoutEditor` (`features/billing/quote-layout.tsx`) | The quotation maker's How it prints block: style, program columns, line prices, discount, section order/headings/visibility, closing note |
| `FlowStep` (`flow-step.tsx`) | One step of a real sequence that opens in place (accordion item): number (tick when done, oxblood when it's the next step), title, one-line summary of where it stands, chevron. Several may be open. Use only when the content is a sequence the studio works through; the booking's Gallery tab uses three (Sharing, Album selection, Picks and download) |
| `Accordion` (`ui/accordion.tsx`) | Groups of settings in one card that open in place, one at a time; each trigger shows the group's title and a one-line summary of how it is set. Used in the Gallery settings sheet and Settings, Gallery defaults. Never inside a `FlowStep` or another accordion |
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
| `PeoplePicker` (`features/bookings/parts.tsx`) | Crew/team toggle chips; `busy` marks people already on another booking that day (warning tint + icon + a Busy line) before anyone picks them |
| `DatePicker` (`date-picker.tsx`) | Every date field. Type ("12/12/2026", "2026-12-12", "12 Dec 2026") or pick from the calendar; value is an ISO date. Use through RHF `<Controller>`. Public phone pages keep the native date input |
| `Calendar`, `Popover` (`ui/`) | From the shadcn/ReUI registry (react-day-picker). Use for any inline calendar |
| antd `Select`, `Calendar` (booking form only, ADR 0015) | Searchable pickers and the inline function-date calendar in the booking wizard, inside its `ConfigProvider` token theme; popups mount beside the trigger. Not for use outside booking surfaces: use `NativeSelect`/`Calendar` above |
| Dropdowns | `NativeSelect` (40px, chevron, burgundy hover/focus ring, danger when invalid; native picker on phones; add `native-select--dark` on oxblood, e.g. the studio switcher) for choices; `DropdownMenu` for actions; `Select` (Base UI) when a styled list is needed. All popups share one look: surface, `rounded-xl`, 1px `line` border, `shadow-overlay`, `p-1.5`, 36px items with a blush (`champagne-subtle`) highlight, burgundy check for the selected item, portalled at `z-50` so dialogs and sheets never clip them. `Select` drops below its trigger at least as wide as it (not over it) |
| Primitives | `Input`, `Textarea`, `Checkbox`, `Select` (`ui/`). React Hook Form + Zod where validated |
| `SettingSwitch` (`setting-row.tsx`) + `Switch` (`ui/switch.tsx`) | A setting that saves the moment it changes: name, one line of help, switch on the right (oxblood when on). Clicking the name flips it; the switch's accessible name is the setting's name. Use checkboxes for choices inside a form that has a Save button |
| `MarksChoice` (`features/gallery/marks-choice.tsx`) | Which choice buttons the family gets, as four radio cards that show the buttons themselves |
| `WatermarkDesigner` / `WatermarkLook` (`features/gallery/watermark-designer.tsx`) | Large dialog: text or logo, size, strength and margin sliders, 9-position grid, landscape/portrait preview, try on a local photo (never uploaded). `WatermarkLook` is its one-line summary + button inside a Protection group |

## Overlays and feedback

| Component | Use |
|---|---|
| `Dialog` | ≤ 6 fields or a focused task. Title (Cormorant), one-line description, fields, footer Cancel + primary |
| `Sheet` | Side panels (notifications, phone nav, a gallery's settings). A settings sheet holds an `Accordion` of groups and saves as you go; full width on phones |
| `AlertDialog` | Confirm destructive or irreversible actions; name the thing being changed |
| `DropdownMenu` | Menus; `shadow-overlay` |
| `EmptyState`, `ErrorState`, `RowsSkeleton`, `StatsSkeleton`, `CardsSkeleton`, `FieldError` (`states.tsx`) | Every list/section has loading, empty and error states. Skeletons take the shape of the content (rows with avatar and two lines, stat cards, record cards) and shimmer. Empty states sit on the hero wash and say what to do next; `icon` + `tone` add a tone tile, `compact` for inside a section |
| Page skeletons (`shared/page-skeletons.tsx`) | For route `loading.tsx` files: `LoadingPage`/`LoadingBody` (frame + status), `HeaderSkeleton` (real title, bar actions), `TabsSkeleton` (`line`, `pill`, `prominent`), `ToolbarSkeleton`, `ChipsSkeleton`, `StripStatsSkeleton`, `SectionHeadingSkeleton` (`band`), `TableSkeleton`, `RecordCardsSkeleton`, `ListCardsSkeleton`, `FormSkeleton`, `PanelSectionSkeleton`, `LinkGroupsSkeleton`, `CardSkeleton`, `SplitSkeleton`, `CalendarSkeleton`, `BookingSkeleton` (also the booking page's in-page `DetailSkeleton`). Compose a new page's loading state from these |
| `NextStep` (`shared/next-step.tsx`) | `icon, tone, title, body?, action?, label?`: The page's next logical step: hero wash, rani edge, tone tile, one sentence, one primary button (the header's buttons step down to outline). `BookingNextStep` (`features/bookings/detail/booking-next-step.tsx`) derives it for a booking |
| `ProgressMeter` (`shared/progress-meter.tsx`) | `value, label, tone?, onDark?`: A labelled progressbar (rani gradient by default); always beside the figure in words |
| `PlanLock`, `LimitMeter` (`features/subscription/plan-lock.tsx`) | `PlanLock feature` shows its children when the plan includes the feature, else a gold-tile locked card with **See plans**; `LimitMeter limit` shows a count limit from 80% used (`always` on the plan page). The server enforces both (`plan_feature_locked`, `plan_limit_reached`); the toast for either offers **See plans** |
| `AiCreditsMeter` (`features/subscription/ai-credits.tsx`) | The AI credits bar: "37 of 300 credits used, resets 1 Jan", amber from 80%, skeleton while loading. At 100% it offers the add-on pack ("Add 500 credits, ₹…", price from config) on plans that can buy it, else **See plans**. On the plan page (buys in place) and in the assistant panel header. `aiCreditsView` holds the wording and states |
| `Tone`, `TONE_TILE`, `TONE_BAR` (`shared/tone.ts`) | Topic colours for tiles and bars: `brand \| gold \| peacock \| info \| success \| warning \| danger` |
| Utilities (`globals.css`) | `bg-hero` (context cards, empty states), `bg-workspace`, `bg-sidebar`, `rule-accent`, `hover-lift` (clickable cards), `skeleton-sweep` (skeleton bars; never `shimmer`, which is shadcn's text shimmer), `glow-rani` (featured stat only) |
| Toasts (`sonner`) | Confirm a completed action in the same words as its button ("Payment recorded") |

## Buttons

`variant`: `default` (oxblood, one per view) · `card` (gold gradient, espresso text: the one action on a record card, so it never competes with the page's primary) · `outline` · `secondary` (parchment) · `ghost` · `destructive` · `link`.
`size`: `default` 40px · `sm` 36px · `lg` 44px · `icon` 40px · `icon-sm` 32px. For links styled as buttons use
`buttonVariants({...})` (already merged with tailwind-merge).

## Added 2026-12-01 (Wedza gap list)

| Component | Use |
|---|---|
| `AiFillButton` (`components/shared/ai-fill.tsx`) | Ghost "Fill with AI" beside a dialog title; reads a screenshot or text into a draft that fills the form. Says the input is read by Claude (Anthropic) and not kept |
| `InvoiceDesigner` (`features/billing/invoice-design.tsx`) | Invoice look with a live PDF preview (blob URL, like the quotation preview) |
| `DeliveryPanel`, `EditorsPanel` (`features/bookings/`) | Booking Gallery tab: dispatch dates + courier label; who may edit this booking |
| `FilmsPanel` (`features/gallery/films-panel.tsx`) | Upload films with progress (XHR) and remove them |
| `WhatsAppNumber` (`features/studio/whatsapp-number.tsx`) | Connect the studio's WhatsApp Business number; lists the templates to create |
| `EnquiryForm`, `StudioPublicPage`, `EmbeddedEnquiry` (`features/profile/public-page.tsx`) | The public studio page and its framable form; consent checkbox required |

## Added 2026-12-06 (payment plans, tracking, web quote)

| Component | Where | Use |
|---|---|---|
| `PaymentPlanSection` | `features/billing/payment-plan.tsx` | A booking's instalments (edit, status badges) and the family's "I've paid" reports to approve or decline. On the Money tab |
| `WeddingTracker` | `features/billing/wedding-tracker.tsx` | The family's tracking page on a confirmed booking's link, with the "I've paid" form |
| `WebQuote` | `features/billing/web-quote.tsx` | A sent quotation as a themed page on its link (plans with the `web_quote` entitlement only) |

## Added 2026-12-08 (guest page looks)

| Component | Where | Use |
|---|---|---|
| `GuestHero` | `features/guest-brand/guest-hero.tsx` | The top of a guest page in the event's look: `cover` (photo behind the title, scrim), `framed` (photo in an arch) or `minimal` (title only); `full` on the welcome step, `compact` after. Container queries (`@xl:`) so it draws the same in the phone preview |
| `GuestFonts`, `guestButtons` | same file | The look's bundled `@font-face` rules (our `/api/` only, `font-display: swap`) and the filled/outline/pill button classes |
| `GuestPreview` | `features/guest-brand/preview.tsx` | An `inert` phone frame drawing the look being edited; photo tiles are placeholder gradients, never photos |
| `GuestBrandEditor` | `features/guest-brand/editor.tsx` | Settings › Guest page and an event's own look: template thumbnails (radiogroup), words, cover and logo, colours with contrast notes, fonts, layout and shape, white label |
| `Segmented`, `ImagePicker`, `ColourField` | same file | Local to the editor: a radiogroup of small buttons, an upload-or-replace picker for the cover and logo, a colour input with its hex text |

## Navigation and records

| Component | Use |
|---|---|
| `SearchDialog` + `useSearchShortcut` (`features/search/search-dialog.tsx`) | Ctrl K / ⌘K search over records and app destinations (`destinations.ts`), filtered by capability. Opened from the sidebar's Search button |
| `ViewToggle` + `RecordList` (`shared/record-view.tsx`) | Cards \| List switch for record lists (Bookings, Clients, Leads); the toggle is a labelled group. Cards carry a rani-to-gold hairline on top and lift on hover; a card's one action is a `card` button. `wide` gives ~28rem cards for records with many details (Leads) |
| `FilterChips` (`shared/filter-chips.tsx`) | One-of-many quick filters as pill toggles with counts (`aria-pressed`, labelled group; selected = `bg-primary` CTA gradient with its glow). Leads status filter. 44px tall on phones |
| `LeadCard`, `LeadFilterBar` (`features/crm/leads.tsx`) | A lead with its status badge, Call/WhatsApp, an event date · asked about · source fact box, the message as a quote, and icon + label actions (Reply on WhatsApp, Turn into booking, Follow up, Add as client/Open client; Mark lost set apart on the right, undoable from the toast; Reopen when lost). Filter bar: search, received, event date, source (client-side) |
| `StudioLoading` (`app/(studio)/loading.tsx`) | Route-level skeleton (header + `StatsSkeleton` + `RowsSkeleton`) with a screen-reader status |
| `AssistantReply` (`features/assistant/assistant-reply.tsx`) | Markdown answer in the assistant chat (lists, GFM tables); headings render as bold text so no extra h1/h2 lands on the page |
| `AvailabilityCalendar` (`features/bookings/availability-calendar.tsx`) | The booking wizard's function-date picker: each day labelled Free, Hold, Booked, "N left", Full or Closed from `/availability/days`; busy days stay selectable (booking surfaces only, antd) |
| `DayWarnings` (`features/bookings/booking-review.tsx`) | Closed or full dates for a booking's functions, as a warning list; used on function cards and the review step |
| `BookingReminders` (`features/studio/booking-reminders.tsx`) | Settings, Studio: weekly/daily switches and which missing details to remind about |
| `LocalPicker`, `LocalThumb` (`features/shares/local-picker.tsx`, `local-thumb.tsx`) | In-app folder browser: open or drop a folder, local previews (made in the browser, 4 at a time, on scroll), tick with shift-click ranges, sub-folder chips, recent folders. Nothing uploads until the caller says so |
| `ShareLinkCard`, `ShareList` (`features/shares/`) | A share's link with Copy link, WhatsApp and Open plus expiry/PIN badges; the list of shares (all, or one booking's) |
| `shareUploads` / `useShareUploads`, `makeWebCopies` (`features/shares/share-uploads.ts`, `web-copies.ts`) | Share upload queue (2 at a time, kept across page changes, leave-page guard): web copies made in the browser, original PUT straight to Drive, then confirm. Not a component; the share page's progress panel reads it |
| Booking surfaces (`features/bookings/booking-surface.module.css`) | `hero`, `card`, `dateTile` for the booking detail and wizard, inside `.daisyui` + `daisy-card` (ADR 0015) |

## Not provided (on purpose)

No separate dark components: dark mode is a token switch (DESIGN_SYSTEM.md, Dark theme).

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
