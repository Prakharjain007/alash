# Design decisions

Newest first. Add an entry whenever a token, component or pattern changes, with the reason.

## 2026-12-15 — Page-shaped loading skeletons (owner request)
- **Decision (owner):** one generic loading screen for every page felt generic. Each signed-in route now
  has its own `loading.tsx` in the shape of its page (header with its real title, figures, tabs, table,
  cards, forms, calendar grid, booking hero), built from new shared blocks in `shared/page-skeletons.tsx`.
  The booking page's in-page `DetailSkeleton` uses the same `BookingSkeleton`, so route and in-page
  loading agree. No new colours, radii or shadows: card chrome, `surface-sunken` bars, the sweep.
- **Fix, utility renamed `shimmer` → `skeleton-sweep`:** shadcn 4's `tailwind.css` (imported in
  `globals.css`) defines its own `shimmer` utility, a text shimmer with `background-clip: text` and a
  transparent text fill. Tailwind merged it into ours, so every skeleton bar rendered invisible and
  loading screens showed only empty cards. Our sweep now has its own name.

## 2026-12-08 — Vibrant colour, depth and next steps (owner request)
- **Decision (owner):** the app felt flat and quiet. The owner asked for vibrant colour and depth, bold
  high-contrast names, dates, statuses and amounts, an unmistakable next action on each page, expressive
  status (progress, toasts, micro-interactions) and skeleton loaders, benchmarking a competitor for energy
  and clarity only. Nothing was copied: no names, layouts, copy or palette.
- **Identity kept:** oxblood stays the anchor (sidebar, featured stat, film strip); Cormorant titles (now
  700 for h1/h2 and figures) and Inter. Client-gallery themes and quotation/invoice designs stay studio-chosen.
- **New tokens:** `rani` #c2185b (5.9:1 white), `rani-deep` #a3154a (6.3:1 on `rani-subtle`; paper on it
  7.3:1), `rani-subtle` #fce4ed, `peacock` #0f6b66 (6.3:1 white, 5.5:1 on its subtle), `peacock-subtle`
  #e0f4f1, `champagne-wash` #fbf1dc. Gold brightened: `champagne` #c9a25e (7.1:1 on oxblood),
  `champagne-light` #e2c48c (10.1:1 oxblood, 6.5:1 `oxblood-hover`). `--primary` #8c2149.
- **Gradients (supersede "only the 2026-12-06 list"):** brand, CTA (oxblood-hover → rani-deep on every
  primary button and selected chip), sidebar (rani and gold glows), hero wash, workspace wash, progress, rule.
  Text on each is checked against its lighter end (all ≥ 4.5:1, listed in DESIGN_SYSTEM.md).
- **Shadows:** `shadow-card` slightly deeper, new `shadow-raised` (featured, hover lift, phone bar) and
  `shadow-cta` (rani glow under primary actions). All brand-tinted.
- **Tones** (`shared/tone.ts`): brand = bookings, gold = money, peacock = photos/sharing/guest AI, info =
  people; used by Section, Stat `accent`, EmptyState, NextStep and ProgressMeter. This supersedes "colour
  never decoration": colour now marks topics as well as status and structure, through tone tiles only, never
  whole coloured cards.
- **New components:** `NextStep` (+ `BookingNextStep`: overdue money → missing details → deliver photos →
  up next), `ProgressMeter`, Stat `progress`, `StatsSkeleton`, `CardsSkeleton`, a shaped `RowsSkeleton` and
  a shimmer skeleton, PageHeader `eyebrow`/`plain` with a rani-to-gold rule, Badge `brand`/`peacock`.
- **Feedback:** toasts take the status tints; buttons, chips and tabs ease colour and glow in 150–200ms;
  clickable cards `hover-lift`; all motion-safe under `prefers-reduced-motion`.

## 2026-11-10 — Booking flow and form rules (owner requests)
- Booking status "Quotation sent" (before booked); quotations are per booking on its Quotation tab
  (upload, send on WhatsApp, revise, create invoice); Billing → Quotations is read-only and links to the
  booking. Note: this is a single pre-booking stage, not the rejected full enquiry pipeline.
- Links strip on every booking (couple's selection link, view-only, guest + event code, QR poster).
- Every mobile field: +91 and exactly 10 digits; required fields carry an asterisk.
- One crew member can't cover two functions of the same booking on the same date (blocked, not a warning).
- Film strip frames show weekday and year; the default package name is "Custom".
- A studio can connect several Google Drives; a booking and each function folder choose where originals go.

## 2026-11-10 — Owner review fixes
- Rows: darker `line`, tinted table headers, alternate-row shading in tables and card lists (entries were hard to tell apart).
- Sections: `Section icon` tiles on every titled section (sections looked alike).
- Dashboard: graphs (money in/out for 6 months, the season ahead) via the shadcn/ReUI Chart; tasks list now shows every open task by urgency so it matches the Tasks page.
- Billing: one date range for all tabs (URL-based); payments can be recorded against an invoice and link to it.
- Photos: folder upload (picker and drag-and-drop, sub-folders included, non-photos skipped). Importing a Drive *folder* waits on the open `drive.file` + Picker question.

## 2026-11-10 — Owner direction: cards, large numbers, proper forms, pickers (ReUI)
- **Decision (owner):** more cards with rounded corners, large numbers, card-based forms, proper dropdowns
  and a calendar date picker, using shadcn/ReUI components (https://reui.io/components).
- **Changes:** Panel → `rounded-2xl` + `shadow-card`; `StatGroup` defaults to stat cards with 40px Cormorant
  numbers, icon tiles and an optional featured card; `FormSection` is a card; controls 40px; `DatePicker`
  (Calendar + Popover, react-day-picker) on every studio date field; native selects styled with a chevron.
- **Supersedes:** the earlier "prefer few cards / no oversized figures" guidance.
- **Kept:** native `<select>` (fast native picker on low-end Android, works with tests); native date input on
  public phone pages; date-time fields (task due, selection deadline) stay native until a time picker is needed.
- **Stack:** ReUI is a shadcn registry on the same Base UI style (`base-nova`); not a library swap. New
  dependency: react-day-picker.

## 2026-11-10 — Oxblood Editorial Luxury becomes the permanent identity
- **Decision:** replace the indigo/cool-paper/marigold theme with the owner's Oxblood Editorial Luxury
  palette (oxblood, deep espresso, warm ivory, parchment, champagne, muted burgundy), Cormorant Garamond
  for editorial titles and Inter for operations. Applied through tokens, so every page changed at once.
- **Why:** the owner wants a premium, photography-led identity that matches wedding studios' own brands.
- **Contrast work:** champagne is 2.4:1 on ivory, so it is decorative on light backgrounds and an accent on
  oxblood; `champagne-deep` (5.3:1) carries champagne-coloured text; focus ring is burgundy (7.6:1);
  danger is a true red (#a8281e) so errors never read as brand colour.
- **Cormorant only ≥ 20px:** its hairline strokes blur at small sizes; money in tables stays Inter tabular.
- **Renames:** `marigold*` → `champagne*`; `font-film` → `font-display`; legacy `sindoor`/`mehendi` removed
  (use `danger`/`success`). The gallery theme value `"marigold"` is API data and was not renamed.

## 2026-11-10 — Reference-led component refinements
- **Inputs:** a reference dashboard (warm ivory canvas, plum primary, serif titles, soft white cards, one dark
  featured figure, pill badges with dots) and web research (60-30-10 colour proportion; serif for large
  headings only; colour for status not decoration; 1px borders over shadows; calmer ~44px rows; dashboards
  lead with what's next and unpaid money).
- **Adopted:** `rounded-xl` panels, `StatGroup variant="cards"` with one `featured` oxblood stat, badge dot,
  `Section eyebrow` (sentence case), warm `shadow-overlay` on floating layers only.
- **Not adopted:** white sidebar (brief says oxblood sidebar); all-caps eyebrows and italic one-word
  accents (read as templated, hurt scanning); top search bar and "download app" promos (no backend
  feature behind them; no non-functional UI); decorative charts and timers (no data).

## 2026-11-10 — Structural redesign (UX before UI)
Audit findings and fixes: booking page split into tabs; settings unified; sidebar grouped; row actions
moved into "…" menus; dark-mode leak fixed (`dark:` tied to `.dark` class, `color-scheme: light`);
page width tokens; FormSections for long forms; StatGroup for figures; shared states. Details in
`PAGE_ARCHITECTURE.md`.

## 2026-11-12 — Sign-up brand image
- The auth panel now shows the owner's AI-generated brand image (`public/brand/signup-hero.webp`: a
  photographer shooting a couple under a flower arch). It is brand art, not a client photo, and it's
  only loaded on wide screens (phones keep the plain form).
- **Scrim, the one gradient:** an oxblood-to-transparent wash from the bottom (`from-oxblood
  via-oxblood/70 to-oxblood/25`) keeps the ivory text at 4.5:1 or better over the photo. It is
  functional, so it's allowed only as a scrim over brand photography, never as decoration.
- The story text sits at the foot of the panel over the darkest part of the image; the film strip is
  removed from this panel so the photo can breathe.

## 2026-11-12 — Policy pages
- `/terms`, `/privacy`, `/refunds` (also covers shipping, which Razorpay asks for) and `/contact`, in a
  `(legal)` route group: light header, one `max-w-form` column, Cormorant h1/h2, Inter body. Public, no
  sign-in. Company details (name, address, emails, Grievance Officer, court city) live in one file,
  `frontend/src/lib/legal.ts`, and are placeholders until the company is registered.
- Linked from the sign-up note, under the auth card, the landing footer, the "Powered by" credit on
  galleries and guest pages, and the guest consent screen (opens in a new tab so the flow isn't lost).
- The text is a plain-language starting draft based on how the app actually works; it needs a lawyer's
  review before launch.

## 2026-11-12 — Sign-up page and brand links
- **Layout (owner's reference):** the auth split screen keeps the oxblood brand panel, now with the
  platform story ("From the first booking to the last photo.", `text-display`, the one hero-size line
  outside the landing page), four plain points on what the platform does, and the film strip (the strip was replaced by the brand image the same day; see the entry above).
- **Form side:** a top bar with the sign-in/sign-up switch (`AuthSwitch`), the form in a `rounded-2xl`
  `shadow-card` card, quiet leading icons in inputs, a show/hide password control, and Google's own
  four-colour "G" on the Google button (a third-party brand mark, required by Google's branding rules;
  the only non-token colours, kept inside that logo). No Apple sign-in (not in the auth stack).
- **Brand links:** every clickable Studio Slate name a visitor sees (auth pages, landing header, the
  "Powered by" credit on galleries and guest pages) goes to `/register`. The signed-in sidebar keeps
  going to the dashboard.

## 2026-11-12 — Product name: Studio Slate (final)
- **Name:** Studio Slate (owner's final decision; replaces the working titles Alash and Kalash). Default in
  `frontend/src/lib/brand.ts` and backend `PRODUCT_NAME`; the env vars still override it.
- **Mark:** the kalash pot is replaced by an original single-line film slate (clapperboard) with the
  clapper open, the symbol of planning and running a shoot, and neutral to region. Same stroke weight,
  `currentColor` and token rules as before (`SlateGlyph`, `app/icon.svg`, `app/apple-icon.tsx`).
- **Credit:** client and guest pages say "Powered by Studio Slate"; the studio's brand still leads.
- The 2026-11-11 entry below is kept for history; its placement and sizing rules still apply.

## 2026-11-11 — Platform brand: Kalash mark (superseded 2026-11-12)
- **Name:** Kalash (owner's choice; still a working title, changed in one place: `NEXT_PUBLIC_PRODUCT_NAME`
  for the web app, `PRODUCT_NAME` for emails).
- **Mark:** an original single-line drawing of a kalash, the pot that opens an Indian wedding: round body,
  sacred thread, rim and three mango leaves. Drawn with `currentColor` so it uses tokens: champagne on
  oxblood (6.3:1), champagne-deep on ivory (5.3:1; plain champagne fails 3:1 for graphics on light).
  Wordmark in Cormorant 600, never below 20px. No new colours, fonts or shadows.
- **Where:** app icon and browser tab (oxblood tile, `app/icon.svg`, `app/apple-icon.tsx`); sign-in,
  onboarding, invitation, landing; the foot of the studio sidebar and the phone top bar; platform admin
  title; email sign-off; a quiet "Made with Kalash" credit at the foot of client gallery, guest and
  portfolio pages.
- **Why the credit is small:** on client-facing pages the studio's brand leads (their logo, colour and
  theme); the platform credit inherits the page colour at 70% opacity so it never competes. It can be
  hidden for paid plans later.

## 2026-11-11 — Query and Booked stages, quotation maker
- **Stage colours (existing tokens only):** Query = warning badge, and on the calendar a dashed warning-tinted
  chip marked "tentative"; Booked = success; Completed = info; Cancelled and Declined = neutral. Badges always
  carry the word, so colour is never the only signal.
- **Quotation tab:** one oxblood primary per state ("Make quotation" before there is one, "Send on WhatsApp"
  after). Uploads use `FileDrop` (a drop zone that is also a button, for phones). A sent version is locked;
  "Update quotation" sits inside the amber booking-changed notice so the fix is next to the problem.
- **Client page:** grouped by booking (card per booking with stage, quotation status and a drop zone), instead
  of separate flat lists of bookings and quotations.
- **Leads:** the "Enquiries" page is now "Leads", so it doesn't collide with the Query stage.

## 2026-11-12 — Package-style quotation maker; selection counts and Drive download
- **Maker in a large dialog** (`QuoteMaker`, `sm:max-w-6xl`): the form on the left, the total and a
  "Before sending" checklist pinned on the right. It autosaves a moment after each change and on any close
  (Esc, outside click, "Save and close"), so leaving midway loses nothing.
- **Structure follows how studios quote**: programs (function dropdown + custom name) with "count - service"
  lines and +/- steppers, deliverables (drag or arrows to reorder), one price for the event, discount as %
  or ₹ (each updates the other), add-ons with "+" to add and "−" to remove and "Family chose it" to put one
  in the total. Notes, payment terms and T&C print only in the PDF. Payment terms are text, never tracked.
- **Everyone's picks shows numbers, not photos** (Important, Selected, With comments, Marked remove,
  Selectors disagree). The download is the Drive export, sorted into the same folders.

## 2026-11-12: Gallery, Selection and Access become one Gallery tab with steps

- The studio's work after the shoot is one sequence: set how people get in, share the gallery, collect the
  album picks, download them. Three tabs hid that order and sent people back and forth ("set a PIN on the
  Access tab" from the Gallery tab). They are now four numbered steps on one **Gallery** tab (`FlowStep`):
  Access and protection, Sharing, Album selection, Picks and download.
- Collapsed steps still say where things stand ("PIN set, watermarked, downloads off, selfie search on",
  "2 of 3 submitted, closes 20 Dec"), so the tab reads as a checklist. The first unfinished step opens by
  itself and is marked "Next step"; finished steps show a tick. Old `?tab=selection` and `?tab=access`
  links open the matching step. Insights stays its own tab (it's looking back, not part of the work).
- Social logos come from Simple Icons (CC0) and use `currentColor`, so they follow the studio's gallery
  theme instead of adding brand colours to the palette.

## 2026-11-12: Booking tabs, dates and placeholders

- The booking page's section bar is `SubNav prominent`: a card with the active section as a filled oxblood
  pill and 16px semibold labels, so the record's main sections can't be missed. Other sub-navigation stays
  the quieter underline style.
- Dates are typed day first everywhere: the date field's placeholder always shows `DD/MM/YYYY` (after any
  custom text such as "To be decided"), slashes are added while typing, plain digits (14012027) are read,
  and unreadable text gets a one-line hint. Date and time use `DateTimePicker` (the same field plus a time
  box) instead of the browser's datetime-local box, whose format varies by browser.
- Example placeholders start with "e.g." ("e.g. 250000", "e.g. https://instagram.com/yourstudio"), so
  they never read as filled-in values; placeholders that state an empty value ("No deadline", "To be
  decided") or an action ("Choose a function", "Search…") don't.


## 2026-11-13: Lively client pages, time picker

- Client-facing pages (gallery, its sign-in, the guest selfie pages) were too quiet for a wedding. Their
  colour now comes from fuller gallery themes: each theme defines page, surface, ink, soft text, accent,
  text-on-accent, a soft accent tint and a line colour (`features/gallery/client/shared.tsx`), and every
  text pair is at least 4.5:1. Five Indian wedding palettes were added (Haldi, Mehendi, Rani, Peacock,
  Royal). These stay studio-chosen content; the studio app's own palette is unchanged.
- The accent carries the page: the main button, the active folder chip and the pick progress. Folder
  chips, notes and photo placeholders use the tint. The title sits in a card that overlaps the cover photo.
- Owner decision (2026-11-13, from a reference design): the client pages (gallery sign-in, gallery and
  album selection, the QR guest pages and the printed QR poster) sit on `ClientBackdrop` (two soft accent
  glows in opposite corners and a few flowing silk-like lines) with frosted `CLIENT_CARD`s, a small spaced
  capital label above the title (`ClientLabel`: "Your gallery", "Album selection", "Find your photos"),
  a lock in the PIN box, an arrow on the main button and a "Photos are private" note. The glows and the
  spaced capitals break the studio app's rules on purpose; they are allowed only on these themed client
  pages, never in the studio app. The label has its own colour per theme (`--g-accent-text`, 4.5:1).
- The guest selfie pages now use the event's theme instead of the studio app's ivory and oxblood, so a
  guest sees the same colours from the QR poster to their photos. Text boxes stay light with dark text on
  every theme so typing is always readable.
- Times are typed or picked with `TimePicker` ("5:30 pm", or a quarter-hour list), shown in 12-hour form,
  replacing the browser's time box, which looked different in every browser.

## 2026-11-15 — Auth pages: image blend, one switch, icons
- **Image-to-page blend (owner request):** the brand image now dissolves into the ivory workspace with a
  `transparent → paper` wash (to the right on wide screens, downwards on phones). Like the scrim, it is
  allowed only on brand photography, never as decoration. Text stays clear of the wash (`lg:pr-36`).
- **Phones:** the image is no longer hidden; it is a short band (brand + one Cormorant line) that the
  form card overlaps, served at phone width by `next/image`. Inputs are 44px on phones, 40px from `sm`.
- **One switch link:** the sign-in/sign-up switch moved from the top bar to the foot of the form card;
  the duplicate links inside the forms ("Create a studio account", "Already have an account? Sign in")
  and the brand lockup's self-link to `/register` on the auth pages are gone.
- **Icons:** the platform points use line icons in champagne rings on the oxblood panel; sign-in now
  shares the sign-up's leading input icons, show/hide password and Google "G" (`features/auth/auth-fields.tsx`).
  Email/Phone tabs carry icons. Sign-in heading reads "Welcome back".
- **Secondary auth pages (same day):** forgot, reset, verify-email and invite open with a 48px icon
  tile (`AuthIcon`: champagne-subtle tile, burgundy icon; danger tone for broken links), use the shared
  icon inputs, and end with one "Back to sign in" arrow link. Forgot-password swaps to a "Check your
  email" state instead of a green alert. The invite card matches the auth card (`rounded-2xl shadow-card`).

## 2026-11-15 — Onboarding
- Phones show "Step 2 of 5 · Add your logo" with a thin oxblood progress bar; the five-label stepper
  starts at `sm`. Each step title carries its icon tile from `sm` up.
- Every step after the first has a ghost **Back** button on the left; actions sit on a rule at the foot
  of the card and stack full-width on phones. "Skip for now" on the social step is an outline button.
- The card matches other cards (`rounded-2xl`, `shadow-card`).

## 2026-11-15 — Dashboard for a new studio (owner go-ahead)
- **Get your studio ready** (`features/dashboard/get-started.tsx`): owners only, under the header. First
  booking, crew, Google Drive (when configured), logo and team, each ticked off from existing data
  (bookings total, crew list, Drive status, studio logo, members), with a progress bar. It disappears
  when everything is done, or when the owner hides it (remembered per studio in this browser). The
  letterhead isn't a step: the banner above every page already asks for it.
- The two charts are hidden while there is nothing to plot (no money in six months and no functions in
  the next six); empty grids were noise.
- "Open Today" is dropped from the glance line when nothing is booked (Today would be empty too).
- Stat cards: the icon tile is hidden below `sm` and padding is `p-4`, so two cards per row read cleanly at 375px.

## 2026-11-15 — Marketing site (owner request)
- The public site lives in the `(marketing)` route group: Home, Features (hub + four pages), Why Studio
  Slate, Pricing, FAQ. Plan, sitemap, link map and motion thesis: `MARKETING_SITE.md`.
- **Motion on the marketing site is driven by scroll and pointer** (owner asked for Apple-style, Framer
  Motion pages). This keeps the system rule "motion only in response to a person's action": scrolling and
  pointing are the visitor's actions, scroll-scrubbed scenes reverse when they scroll back, and nothing
  animates on load. One focal sequence on Home ("One wedding, start to finish"); elsewhere motion is
  feedback on clicks. `MotionConfig reducedMotion="user"` turns transforms off; pinned scenes fall back to
  a stacked list. The studio app keeps its stricter rule.
- 3D is CSS perspective (scroll tilt on the hero product shot, a few degrees of pointer tilt), not WebGL:
  three.js would add ~150 KB and battery cost on the low-end phones the site must serve.
- Product imagery is **real app screenshots** of a demo studio with fictional data and no photos
  (`scripts/capture-marketing-screens.mjs`). Photo-led screens (gallery, selection, guest matches) are
  drawn in code with parchment placeholder tiles, never photos (CLAUDE.md hard rule 1).
- Competitors are never named. Comparisons use categories: spreadsheets and WhatsApp, guest photo-sharing
  apps, generic CRMs.
- Prices come from the public `GET /api/v1/plans`; a placeholder price shows as "to be announced".
- The marketing header is solid ivory (no blur), sticky, with one oxblood "Start free trial".
- Photo stand-ins on drawn screens are parchment `Tile`s (`surface-sunken` with a faint `line` frame), never
  photographs. Feature pages mark the "how it's done today" line with a 1px `line-strong` left rule, the only
  rule of that kind, so the old way reads as an aside.
- Data location is written as "servers in India" (beta may run in Hyderabad, production in Mumbai; ADR 0014).
- Renamed the unused spacing token `--spacing-block` to `--spacing-stack`. Tailwind 4 turned it into an
  `inline-block` utility (`inline-size: 1.25rem`), which squeezed every `inline-block` element to 20px.

## 2026-11-16 — Marketing site v2: Marigold Night (owner request)
- The owner found v1 bland and chose **Marigold Night** for the public site only: aubergine-black `night`
  surfaces, `marigold` for the one primary CTA and key figures, `rani` pink as a second accent, `ivory`
  and `mauve` text. The signed-in app keeps Oxblood. Tokens and contrast are in `globals.css`; the plan
  is in `MARKETING_SITE.md`.
- On marketing pages only, the system's "no gradients, glass or decoration" rule is relaxed at the
  owner's request: liquid glass (`glass`, `glass-strong`, a pointer-following specular highlight and a
  marigold→rani rim), blurred glows, dot, line-grid and jaali lattice backgrounds, and glossy 3D icon
  chips. They stay off the studio app.
- Motion goes further on marketing pages, after Apple's product pages: pinned zoom (`StickyZoom`),
  read-along text (`ScrollWords`), a pinned horizontal track, and parallax columns. All of it is
  scroll-linked and flat under reduced motion.
- `/` always shows the landing page, signed in or not, and every logo on public and sign-in pages links
  to `/`. Signed-in people reach their studio through Sign in.
- The time-back estimator was removed from Why Studio Slate.

## 2026-11-17 — Marketing site v3: Harbour Navy, four focus features (owner request)

The owner found v2 childish and repetitive. The marketing site now uses the owner's palette:
- navy #1B3C53 and #234C6A,
- steel #456882,
- sand #D2C1B6.

Sand is the only accent; graphics are hairline drawings and real screenshots.

The site focuses on four features: AI face search, photo selection, the quotation maker and event dates. Each feature has one page. Smaller
features are rows in one table on /features. Every page owns its content, and none repeats another's (see
MARKETING_SITE.md); the thread hero, the scroll-zoom scenes, the read-along text and the repeated
"every plan includes" block were removed. The signed-in app is unchanged.

Later on 2026-11-17 the owner replaced the navy palette with the app's own palette, as a mix: light workspace pages with oxblood
bands for the hero, the closing call to action and the footer. Marketing tokens became switchable role variables
(`canvas`, `fg`, `accent`…) so one component works in both bands; no new colours were added.

## 2026-11-29 — Gallery tab: settings in a side panel, switches for instant settings (owner request)

The owner found the booking's Gallery tab cluttered next to CAMTOM's settings screens. Step 1 ("Access and
protection") held five cards and about 12 controls beside the daily work.
- The tab now opens with a status bar: shared or not, photo count, how many have submitted, a one-line
  summary of the setup, a **Gallery settings** button and one primary button that follows the job
  (Set a PIN → Share the gallery → Send to the couple).
- Every setting moved to a right-hand `Sheet` with an `Accordion` of groups (How clients get in, What people
  see, Downloads, Protection, Guest selfie search, Album selection rules, After delivery). Each group's
  trigger says how it is set, so the closed list reads at a glance.
- The steps are now three: Sharing, Album selection, Picks and download. Adding a family member opens a
  dialog; per-person "Copy link" moved into the row menu.
- Settings that save at once use a `Switch` (new primitive, oxblood when on); checkboxes stay for choices
  inside forms with a Save button. No new tokens.
- We kept our autosave (CAMTOM needs "Save All Settings") and the step guidance; we did not copy its look.
- Settings, **Gallery defaults** uses the same accordion: what every new gallery starts with.

## 2026-11-29 — Selection buttons and watermark designer (CAMTOM review A2, A3)

- **Choice cards that show the result:** the selection-buttons setting is four radio cards, each with the
  buttons the family will see (heart, star, bin). Picking one saves at once.
- **Watermark designer** is a large dialog (the one place a dialog goes beyond `sm:max-w-sm`): controls left,
  preview right, Cancel + Save watermark. Sliders are native range inputs with `accent-oxblood` and a
  tabular value; the position grid fills oxblood for the chosen cell. The sample preview uses `ink-soft`
  so the white watermark reads; a studio can try it on one of its own photos, which stays in the browser.
- One watermark style per studio, drawn on the fly from the signed image link, so a change reaches every
  gallery at once without stored copies.

## 2026-11-30 — Settings home of rows; studio details step (owner request)

- `/settings` is now a home page of grouped rows (Studio · Galleries and photos · Money · Your data), after the
  owner liked CAMTOM's single settings list. Each row has an icon tile, title and a one-line summary of how it
  is set, and does one of three things: opens its own page (big forms, chevron), opens in place (a few
  switches, `Accordion`, one open per group), or opens a window (focused tools such as the watermark designer).
  Sub-pages keep the side list, which now starts with "All settings". The sidebar's Settings goes to the home.
- Group labels are small Inter text (`font-sans` overrides the h2 display face; Cormorant stays ≥ 20px).
- "Get your studio ready" replaces "Add your logo" with **Complete your studio details**: chips for logo,
  contact number, studio address and UPI/bank (from `/auth/me` `payments_ready`), each linking to where it is
  filled in; done chips turn green with a tick.

## Quotation designer (2026-12-01)

- **The quotation PDF may use its own accent colours** (espresso, oxblood, burgundy, navy, forest, teal, antique gold, charcoal, or the studio's brand colour). The PDF is the studio's document, sent to its families, like a gallery theme, so it isn't bound to the app's palette. The list lives in one place on each side (`features/billing/quote-accents.ts`, `billing/schemas.py` `QUOTE_ACCENTS`); the designer shows them as swatches with their names, so colour is never the only signal.
- **The designer has its own view in the maker** (Content | Design), with the real server-rendered PDF beside the controls rather than an HTML imitation, so what the studio sees is exactly what the family gets. The API never lets its PDFs be framed, so the preview fetches the file and shows a local `blob:` copy; the web app's CSP allows `blob:` frames for this.
- **Custom blocks** (heading, text, divider, space, image) sit in the same ordered list as the built-in sections. The price section always prints.

## Wedza gap list (2026-12-01)

- **Embeddable enquiry form.** `/p/<slug>/embed` is the only page that may be framed: the proxy sends
  `frame-ancestors https:` for it and every other page keeps `frame-ancestors 'none'` plus
  `X-Frame-Options: DENY`. The form posts only to our API and needs the visitor's consent tick.
- **Films play from storage.** `media-src` allows the R2 host so signed film links play in the client
  gallery; nothing else loads from there.
- **AI drafts are drafts.** Fill with AI never saves; it fills the open form and lists anything unclear as
  questions. The dialog says the input goes to Claude (Anthropic) and isn't kept. Production defaults to
  `AI_PROVIDER` off unless set to `anthropic` with a key (the fake provider is turned off there).
- **Rejected scope stays out.** From the Wedza list we did not build instalments, contract e-sign, a
  client order portal, crew logins/payslips, a deliverables tracker, profit per wedding, a sales pipeline
  board, desktop/mobile apps, a marketplace or ad management (owner decision, 2026-12-01).

## Follow card, deliverables, white label (2026-12-01)

- **Follow card, not a step.** Instagram/Facebook links sit in a card beside the photos with "Not now";
  nothing waits on it (owner: "not force"). Never shown to the couple; we never claim a follow happened.
- **Deliverables for the family.** Only items the studio marks visible show, with a status label written
  for families ("Waiting for your review"), the due date and the family note; the team note never leaves.
- **White label.** Client pages drop our "Powered by" line (the privacy link stays), titles and link
  previews use the studio's name, and client emails come from the studio's name on our verified address.
  The studio's own domain needs DNS and certificate set-up and isn't built yet.

## 2026-12-06 — Rose ivory, brand gradient, booking wizard libraries (owner decision)

The owner reviewed the redesign on the `studio-assistant` branch and chose to keep it. This entry records it
after the fact. The library choice is in ADR 0015.

- **Palette moved from warm to rose ivory.** `paper` #f7f4ee → #faf5f6, `surface` #fffdf9 → #ffffff,
  parchment #ede6dc → #f3e9ec, `champagne-subtle` #f3ece1 → #fae9ee (now a soft blush). Pure white cards
  stand out more against the page, and the rose tint ties the neutrals to oxblood. The ink colours didn't
  change, and every text pair still passes 4.5:1 (ink-muted 5.1:1 and champagne-deep 4.9:1 on parchment
  are the lowest). Marketing `canvas` tokens follow the app values.
- **`oxblood-hover` #4a1a26 → #65283d.** The old hover was barely visible against oxblood. The new one is a clear step
  lighter and is also the light end of the brand gradient (paper on it 10.1:1).
- **Brand gradient on oxblood fills.** `bg-oxblood`/`bg-primary` now draw `--brand-gradient`
  (oxblood → oxblood-hover, 145°), so the sidebar, top bar, primary buttons, selected chips and marketing
  dark bands get depth without a new colour. This relaxes the old "no gradients" rule in the studio app,
  but only for the gradients listed in `DESIGN_SYSTEM.md`. Glass, glows and multi-hue gradients stay out.
  Champagne on `oxblood-hover` is only 4.1:1, so a new token, **`champagne-light` #cab598** (champagne mixed
  70/30 with paper), is used for champagne text on oxblood fills: the sidebar role line and help links,
  the studio-switcher error, the "Today" label and the studio monogram. It is 5.5:1 on the light end and
  8.5:1 on oxblood. Plain `champagne` stays for icons, markers and rules (non-text, 3:1 is enough).
- **Card shadow is oxblood-tinted and deeper** (6% / 23% instead of 4% / 10% espresso), so cards lift off the
  lighter page.
- **Booking surfaces have their own look** (`booking-surface.module.css`): hero with a surface → blush
  gradient, function cards and date tiles at an 18px radius with a 13% oxblood hairline. This is the one
  radius outside the scale, and it stays in that module.
- **Booking form is a step-by-step wizard.** Each step's heading takes focus when the step changes, fields
  are checked when you leave them, and function times that overlap get a warning. Its searchable selects and inline calendar are
  antd (`Select`, `Calendar`) under a `ConfigProvider` mapped to tokens (primary `oxblood-hover`, border
  `line-strong`, 8px radius, 40px controls, Inter). The cards are daisyUI `daisy-card`, used only inside a
  `.daisyui` wrapper.
- **Native selects** show a burgundy border on hover and a danger border when invalid, like the inputs.
- **Global search (Ctrl K).** Replaces "no global search box": a dialog that searches records (clients by
  name/email/phone, bookings, galleries) and jumps to app pages and settings. Only results the person's
  permissions allow are shown.
- **Cards | List toggle** on Bookings, Clients and Leads (`ViewToggle` + `RecordList`).
- **Studio route loading state** (`app/(studio)/loading.tsx`) and a small spinner on the clicked nav item while its page loads, so
  navigation never looks frozen. Neither is a page-load entrance animation.
- **Assistant replies render Markdown** (bullets, compact tables, bold sparingly) with `react-markdown` +
  `remark-gfm`, styled with existing type tokens. Voice input shows a waveform while recording.

## 2026-12-06 — Brighter, crisper, livelier (owner: "looks dull")

The owner asked for a cleaner, brighter and livelier app. We took only those qualities, not any other
product's look, and kept Oxblood Editorial Luxury.

- **Brighter page, crisper cards.** `paper` #faf5f6 → #fcf9f9 and parchment #f3e9ec → #f5eef0, so white
  cards sit on an almost-white page and read as clean sheets. `line` #ddd2c3 → #e0d4d8: the old beige hairline
  looked muddy on the rose page; the new one is a neutral rose-grey. `line-strong` (#cfc3b3) is unchanged
  because the booking wizard's antd theme copies it (ADR 0015). The card shadow is lighter and tighter
  (5% / 20%), which reads crisper than the deeper lift. Every text pair improves slightly (ink 14.7:1,
  ink-muted 5.8:1 on paper; champagne-deep 5.1:1 on parchment is the lowest).
- **Livelier status colours.** The old olive/ochre/brick/slate pairs were dull. New pairs are clear
  mid-tones on pale tints of the same hue: success #166c3b / #e4f5ea, warning #8f5a00 / #fff1d6, danger
  #b42318 / #fde9e6, info #2459b3 / #e7effc. Each passes 4.5:1 on white, on its own subtle tint and on
  parchment (lowest: warning on parchment 5.1:1). Danger stays a true red, distinct from oxblood.
- **Badges** are a step larger (24px, semibold) with a 15% hairline of their colour, so status reads at a
  glance. **Stat** icon tiles take the status colour when the stat has a `tone`; figures sit a little
  lower and tighter.
- **Active states:** the sidebar's active item is a stronger fill and semibold; filter chips and the
  Cards | List toggle use the oxblood fill.
- **Dropdowns fixed.** Menu and select highlights used `bg-accent`, which the marketing `@theme` maps to
  oxblood, so the highlighted item was dark with dark text. Menus, selects and popovers now share one
  look (border-line hairline, `p-1.5`, 36px items, blush highlight, burgundy check), `Select` opens below
  its trigger instead of over it, native selects get the same focus ring as inputs and a dark variant for
  the sidebar's studio switcher. No new library was needed.
- **Assistant button on phones** lifts above a sticky form footer (`FormActions` with `sticky`) so it never
  covers the primary button.
- **Leads page** reworked for triage: status chips with counts (All, Open, New, Contacted, Clients, Lost),
  search and received / event date / source filters (client-side over the latest 500 leads; the API has
  no filter parameters), an open-enquiry and overdue-follow-up summary, a fact box per lead (event date,
  asked about, source), and icon + label actions with **Mark lost** set apart on the right. "Closed" is now
  shown as **Lost**. Mark lost is undoable from the toast for 10 seconds; there is no lost reason because
  the model has none. The funnel table moved below the list so leads come first. No pipeline board
  (rejected scope), no quote value (leads carry no quote).

## 2026-12-06 — Availability: functions per day, closed and limited dates (owner request)

- **Settings, Availability** (`settings/availability`): a studio-wide "a day is full at N functions" (none
  = no limit), plus closing a date or taking fewer functions on it, with a note. Before saving it lists
  what is already booked on that date; those bookings stay. Closed and limited dates are listed from today
  on, each with what is booked and a Remove.
- **Only booked functions on a fixed date fill a day.** Queries and pencilled-in dates are holds, as with
  clashes. A closed or full day **warns and never blocks**: the wizard's function card and review step
  show it, and the date can still be picked and saved.
- **Booking date calendar states** use existing semantic tokens, no new colours: Free (success), Hold
  (warning), Booked (champagne-subtle/burgundy), "N left" when a limit leaves room (info), Full (danger),
  Closed (surface-sunken/ink-soft). Every state has a text label, so colour is never the only signal.
- **Booking surfaces back on the radius scale.** The booking-detail redesign moved `booking-surface.module.css`
  to `rounded-2xl`/`rounded-xl` and `shadow-card`, so the 18px booking radius from the entry above no longer
  exists.

## 2026-12-06 — Invoice redesign (PDF and editor)

- **One accent family with quotations.** The invoice PDF uses the studio's chosen `QUOTE_ACCENTS` colour
  for the number, the rule under the header, the summary band tint and the filled Total bar. A pale
  accent falls back to ink for text so it stays readable. Status tones reuse the app's semantic
  success/warning/danger values; nothing new was added to the tokens.
- **Read top to bottom like a bill.** Header with the logo (or the studio's initial on an accent tile)
  and a large invoice number; a tinted summary band with the total, invoice date, event date(s), due date
  and status; Billed by / Billed to cards (GSTINs, state and place of supply kept); a quieter items table
  with SAC and GST rate under each description instead of extra columns; a strong Total bar, then Paid so
  far and Balance due; a thank-you note with how to pay and a "View it online" link when the invoice
  already has a share link.
- **Status is written out.** "Paid in full", "Part paid", "Due", "Overdue", "Cancelled" appear as words
  in a chip, so greyscale prints and colour-blind readers get the same meaning. Overdue is judged by the
  studio's own timezone.
- **Payments received, not a schedule.** The PDF lists payments already received (date, receipt, method,
  reference, amount). There is no instalment schedule: that is rejected scope.
- **Live preview without saving.** The editor's "Preview PDF" opens a side sheet with the real
  server-rendered PDF shown from a `blob:` copy (the API's PDFs can't be framed), redrawn 600 ms after
  each change through `POST /billing/invoices/preview`. Nothing is saved and no invoice number is used up.
  It sits in a sheet rather than beside the form because the shell caps the workspace at `max-w-page`,
  which leaves the form too narrow for a side-by-side preview.
- **Money labels follow the region.** Built-in PDF fonts lack the ₹ glyph, so India prints "Rs." (as the
  other PDFs do) and the totals end with "All amounts in Indian rupees (Rs.)"; US studios get dollars and
  "Tax" instead of GST lines.

## 2026-12-06 — Quotation templates (owner: "PDFs customisable, template-wise, different layouts and styles")

- **Documents are studio content, like gallery themes.** A quotation's colours and fonts belong to the
  studio's document, not to the app. The renderer (`billing/render/`, ADR 0016) has its own palette maths
  and ten bundled OFL fonts; they never appear in app UI. The builder's swatches and thumbnails show those
  document colours inline, the same exception the gallery themes already have. Every control around them
  uses app tokens only.
- **24 original templates in four groups** (wedding, modern, minimal, formal) over eight page layouts. A
  template is only a preset of `DocumentDesign`; picking one never changes the content, sections or words,
  and keeps the quote's cover photo and greeting. "Reset to template" puts the preset's look back.
- **One brand colour makes five schemes** (light, tinted, deep header, ivory, high contrast). Every text
  colour is nudged until it reaches 4.5:1 on its background, including colours the studio sets by hand, so
  no template can print unreadable text.
- **Thumbnails are the real thing.** `scripts/render_document_templates.py` renders page one of each
  template with sample content into `frontend/public/document-templates/`, so the picker never drifts from
  the PDF. The live preview beside the builder stays the real PDF.
- **Classic look kept.** Quotes made before templates keep their accent, type and spacing controls until
  the studio picks a template; the server maps them to the closest design when printing.
- **The grid sizes by its panel** (container queries), not the window: two columns in the maker's side
  panel, three when it is wider. The maker header's actions wrap on phones.
- **Portfolio-style web quote** (a themed page instead of a PDF) is a later, paid feature behind an
  entitlement flag; PDF quotes with these templates are for every studio.

## 2026-12-06 — Photo shares and the in-app folder browser (owner request)

- **Picking happens inside Studio Slate**, not in the Windows file dialog: "Open a folder" (or drop one)
  shows every photo in it as a local preview, with sub-folder chips, "Ticked only", "Tick all" and
  shift-click ranges. Only ticked photos upload. Recent folders are listed for one-click reopening.
- **Separate from album selection.** Shares have their own nav item (Weddings group, needs media
  permission) and a "Shared links" section on a booking's Photos tab; they never show in the album.
- **The link card is the primary output**: read-only link, Copy link, WhatsApp, Open, with expiry and PIN
  badges. The detail page has no oxblood button; the new-share page has one ("Upload N photos and make the
  link").
- **Public page** follows the guest pages: ivory, the studio name in `champagne-deep`, a Cormorant title,
  a 2/3/4-column grid and a full-screen viewer with 44px controls and a Download button. Light for 4G.
- **Drive first** (same day, owner decision): originals go straight to the studio's Drive, so the new-share
  page shows a `warning-subtle` "Connect Google Drive first" notice with a link to Drive settings and
  disables "Make the link" until Drive is connected. The share page has a ghost "Originals in Drive" link
  and a per-photo progress panel (preparing, sending, failed with "Try again"/"Hide"); leaving the tab
  mid-upload asks first.

## 2026-12-06 — Drive order: one active Drive, the rest in line (owner request)

- Settings → Google Drive lists the accounts as a numbered list in the order they are used. The first
  carries an "Active" badge (was "Default"); "Make active" moves an account to the top. Ghost up/down icon
  buttons (named "Move <email> up/down") rearrange the rest.
- Each account below the active one says what it does: "Takes over when the active Drive is full", "Next
  after Drive N", or "Full: skipped until it has space again".
- Shares follow the same order as bookings: a share starts on a Drive with room and moves on when Google
  says one is full, with a note to the studio. Its "Originals in Drive" link opens the Drive in use now.
- A Drive that loses access gets one "Reconnect Google Drive" alert, and originals move on to the next usable
  Drive in the order; they wait as "not connected" only when no other Drive can take them.

## 2026-12-06 — Payment plans, the family tracking page and the web quote (owner request)

- **The booking link becomes the family's tracking page** once the booking is confirmed: a header with the
  couple, a status badge and a countdown, then Next up, Payments, Schedule, Documents, deliverables and the
  gallery, as stacked cards on the phone-first `max-w-lg` column the public quote page already used.
- **"I've paid" is a report, not a payment.** The family's form records what they say they paid (amount,
  date, method, UTR or a screenshot shrunk in the browser); nothing counts until the studio approves it on
  the booking's Money tab, which creates the payment and receipt. The badges say "Waiting for the studio",
  "Confirmed" or "Not matched", so status never rests on colour alone.
- **Payment plan statuses reuse the badge set:** Paid (success), Part paid (warning), Due (neutral),
  Overdue (danger).
- **The web quote uses the quotation's own look.** Like client-gallery themes, its colours and fonts are
  studio-chosen content: they arrive from the API as CSS variables and bundled fonts, never as app tokens.
  The Accept and Ask for changes cards below it stay in the app's design. It widens the column to
  `max-w-2xl` and keeps a "Read the PDF" link.
- **An invoice keeps its look.** Picking a template changes invoices issued from then on; an issued
  invoice keeps the look it went out with, through revisions, so the family's copy and the studio's
  reprint always match. Receipts follow their invoice; booking sheets use the current look. The invoice
  design page and its save message say so.

## 2026-12-08 — Guest page looks (owner request: "background image, logo, name, fonts and stylings, multiple templates")

- **The guest selfie page is studio-chosen content**, like client-gallery themes and the web quote: its
  palette, fonts, corners and buttons come from the studio's look (or the event's own) as `--g-*` CSS
  variables, never from app tokens. Everything around it that belongs to us (the settings editor, the code
  entry screen) stays in Oxblood Editorial Luxury.
- **Six templates** (Classic Ivory, Midnight Gold, Floral Blush, Minimal Mono, Royal Heritage, Mehendi
  Garden) are starting points; every part can be changed after. Picking one keeps the studio's words and the
  cover's framing.
- **Readable by construction.** The studio picks a background mode and tone and an accent; the server works
  out ink, soft text, the accent text colour and the text on the accent so each reads at 4.5:1 (3:1 for the
  accent itself on the page), and the editor says when it had to darken or lighten a colour. The browser
  repeats the same maths for the preview, and a unit test pins it to the server's output.
- **Cover text sits on a scrim** of the page colour that, where the title sits, is never lighter than
  that look needs for light text at 4.5:1 over a white photo (`scrimFloor`: 60–64% for the templates,
  up to 70% for pale custom colours; owner 2026-12-08 found a flat 70% too dark). The studio's "darken"
  slider only adds to it. The cover's focus point is set by dragging a point on the photo (arrow keys too).
- **Fonts are bundled only** (the OFL set the PDFs already use, served from `/api/v1/document-fonts/`, with
  `font-display: swap`); Inter and Cormorant reuse the app's own. No Google Fonts or other CDNs. A script
  title font is used for the big title only; smaller headings and the studio name fall back to the second font.
- **Radii on guest pages** follow the look's corners (sharp, soft, round) and buttons (filled, outline,
  pill). The settings preview's phone frame uses a fixed 2.25rem outer radius so it reads as a phone; it is
  a picture, not a card, and is `inert`.
- **Events without a saved look keep their old gallery theme** (the legacy fallback), so nothing changes
  for a guest until the studio saves a look.
- **"Powered by Studio Slate" stays** unless the studio's plan allows white label and it is switched on.
- The consent, selfie and liveness steps keep their order and wording; only their styling changed.


## 2026-12-11 — Polish pass (owner list of 18 items)

- **Dark toasts.** The workspace is light, so light toasts disappeared into it. Toasts are now `ink` with
  paper text (well over 4.5:1) and keep their status as a 3px left edge and a tinted icon.
- **One dropdown.** `NativeSelect` keeps its API (options as children, RHF `register`) but renders the
  Base UI Select list in our tokens; a hidden native select keeps form posts, `reset()` and tests working.
  The label points at the visible trigger (role combobox).
- **Themed scrollbars.** Thin `line-strong` thumbs, burgundy on hover, champagne on the oxblood sidebar.
- **Sidebar footer pinned.** Settings, Sign out and the Slate lockup stay at the bottom; the nav scrolls.
- **WhatsApp buttons show the WhatsApp glyph** (`shared/whatsapp-icon.tsx`) in the button's own text
  colour, never WhatsApp green, so the palette stays ours.
- **Booking header facts.** Couple (Cormorant), client, dates and venue each under a small `champagne-deep`
  label, so the hero reads in four clear columns. The section tabs moved below the gallery link cards, right
  above the content they switch. Gallery links are cards with tone tiles: brand (selection), gold (view),
  peacock (guest selfie).
- **Lists in list view get column headings** (`RecordList columns`) on a parchment band.
- **Print only the poster.** `.print-target` hides everything else on the page when printing.
- **Quotation documents.** Crest (Zari) leads with the studio name at 2.1em and bold dates; invoices take
  colour from the studio accent in the summary edge, labels and table head. These are document styles
  (studio-chosen content), not app tokens.

## Phones show less, cleaner (2026-12-11)

- **Cards only on phones.** `RecordList` ignores the saved list view under 48rem and hides the Cards/List
  toggle; tables that remain (crew, suppliers) drop secondary columns and fold role and rate under the name.
- **Call and message get their own column** (`Contact`) in people tables, separate from the number.
- **Smaller figures and titles on phones.** Stat figures are 24px (`text-2xl`) up to `sm`; page h1 is
  `text-3xl`; page descriptions, dashboard trend charts and helper captions are hidden on phones.
- **Calendar:** month cells have a fixed height and show at most two items plus "+N more"; money in the day
  panel is split by dividers; the empty day panel is hidden on narrow screens until a day is picked.
- **`cn` knows the type scale.** `lib/utils.ts` registers `text-caption`, `text-title` etc. as font sizes, so
  merging them with a text colour no longer drops the size.

## Readable figures and a dark theme (2026-12-13)

- **Figures in Inter.** Owner request: numbers were hard to read. Cormorant's old-style, thin numerals
  blur at a glance, so stat figures, money, counts, calendar day numbers and film-strip dates are set in
  Inter (600, tabular). Cormorant stays for titles and couple names. A `font-display` element marked
  `tabular-nums` or `lining-nums` switches to Inter automatically.
- **Dark theme with a toggle.** Owner request. Light stays the default and the OS setting is ignored (phones
  in dark mode keep the light app until the person chooses). Dark is a token switch on `<html>`, not new
  component styles, so every page follows it. Deep fills keep their light palette inside ("light islands")
  so the oxblood sidebar, CTA buttons and toasts look the same in both themes.

## Cards, sections, tables, charts and the Slate credit (2026-12-13)

Owner request: tables should shrink before they turn into cards, cards should feel livelier with a
CTA in a different colour, sections should stand apart (dark headings or bands), graphs should be
interactive and use a third-party library, and the Slate branding should show on free plans and trials.

- **Tables step down by themselves.** `Table` measures whether its content overflows: full → compact
  (tighter cells, 13px) → cards (one card per row, header labels copied from `thead`). It remembers the
  width each layout needed so it steps back up. Measured, not a fixed breakpoint, because a 3-column
  and a 9-column table stop fitting at very different widths.
- **Gold card CTA (`card` button, `bg-gold-cta`).** The page's one primary stays the rani-oxblood CTA;
  an action on a card is gold with espresso text so a grid of cards doesn't read as a grid of primaries.
- **Record cards** get a rani-to-gold hairline on top and `hover-lift`.
- **Section looks.** `band` (oxblood heading band, the featured-stat treatment applied to a heading) for
  the one or two sections a page is mostly about; `ruled` (heading over the rule gradient) for the rest.
  Plain stays the default. Band actions sit on a light pill, because ghost and outline buttons are
  designed for light surfaces.
- **Charts** stay on Recharts (already a dependency; MIT): gradient fills between neighbouring hues,
  dashed quiet grid, an outlined active bar, legend chips that show or hide a series, and `TrendChart`
  (rani area) for single series. SVG gradient stops take colours through `style`, because presentation
  attributes can't read CSS variables.
- **Studio Slate credit.** Client pages (galleries, guest pages, studio page, quotes, shares, studio QR
  events, emails) show "Made with Studio Slate" unless the studio has white label on **and** an active
  paid plan that includes it (`hides_slate`). Trials and free plans always show it; the switch can be
  set during a trial and takes effect once paid. The credit is a small outlined pill linking to sign-up.
- **Icons** stay lucide-react (ISC licence, fine for commercial use); no second icon library.

## 2026-12-13: Album selection and Spotlight become separate tabs (owner request)

The owner couldn't find the gallery or selection links and found the Gallery tab overwhelming: album
selection and guest photos were one flow with one 8-group settings sheet, and the links sat in a folded
strip above the tabs.

- **Two flows, two tabs.** *Album selection* (the couple and family choose album photos) and *Spotlight*
  (guests take a selfie and see their photos; the view-only gallery link lives here too). *Delivery*
  takes deliverables, films, editing access, dispatch, renewals and the upload lock. Insights became
  Spotlight's "How it's going" and People sections. The links strip above the tabs is gone.
- **One name for guest face search: Spotlight** (`FIND_ME` constant), on studio screens, guest pages,
  help, plans and marketing. "Selfie search", "face search" and "guest selfie" are no longer used in copy.
- **Same shape on both tabs**, each layer on a different surface so sections read apart at a glance:
  status card on the hero wash with a rani-to-gold top rule → links under an oxblood `band` heading,
  as white `LinkCard`s with a tone rule (rani / peacock / gold) and a gold Copy button → the work under a
  `ruled` heading → settings on a recessed parchment `SettingsArea` with a dashed edge.
- **Settings hierarchy without saying "default".** Essentials (Album selection: how clients get in,
  pick limit, deadline; Spotlight: who sees what, guest downloads) sit in one white card; everything else
  is folded under "More options" with a one-line summary, so the studio sees what it is set to without
  opening it.
- **Sharing stays one switch** (one gallery behind both flows); both status cards say that sharing turns
  on every link of the booking.

## 2026-12-15: Ten signature wedding-website invitations (owner request)

- **Websites, not cards.** The invitation maker now offers "Wedding websites" next to the 110 cards: ten
  full one-page designs (Royal Rajput, Quiet Minimal, Watercolour Garden, Editorial Magazine, Temple Silk,
  Art Deco Bombay, Goa Beach, Mughal Miniature, Retro Bollywood, Cinematic Story) with hero, countdown,
  couple, story, program cards with dress code and directions, travel, RSVP by event and diet, and a
  family footer. Template ids 110-119; one renderer (`invite-website.tsx`) with per-design CSS.
- **Their own palettes and faces.** Like gallery themes, each design's colours and fonts are the content.
  They live only in `invite-website.module.css` and `invite-fonts.ts` (`preload: false`, so guests load
  only the faces their design uses), never in app UI, which stays on Studio Slate tokens.
- **No photo is ever invented.** Photo-led designs show a monogram on the design's own fill until the
  studio adds a cover link; three designs are illustrated or pattern-led and need no photo at all.
- **No music toggle**: there is no audio field yet, and a control that does nothing is not shipped.

## 2026-12-15: Stat figures in Playfair Display, sized to the card (owner request)

- **Why a third face.** The owner asked for a more elegant figure. Cormorant's old-style, thin numerals
  were dropped on 2026-12-13 because they read badly; Playfair Display is a high-contrast serif in the
  same editorial family but with full-height lining numerals, so amounts stay legible at a glance.
  Only `Stat` cards use it (`--font-figure`); tables, rows and sentences keep Inter.
- **No more broken amounts.** A fixed 40px figure wrapped ₹2,53,07,121 mid-number in a quarter-width
  card. The card is now an inline-size container and `--text-figure` is
  `clamp(1.125rem, 16cqi, 2.5rem)` with `whitespace-nowrap`: figures shrink with the card instead.

## 2026-12-15: Find Me is renamed Spotlight (owner request)

- **Guest face search is called Spotlight** in every piece of copy: studio screens, guest pages, help,
  the assistant's handbook, plans and marketing. The settings page that styles it is the
  **Spotlight page** (it was "Guest page"), so the studio sees one name for the feature and its look.
- Internal names stay as they were (`FIND_ME` constant, `?tab=find-me`, `/settings/guest-page`, API
  routes), so saved links and bookmarks keep working.
- Generic "guest pages" (every page a guest opens) keeps its plain meaning.

## 2026-12-15: Settings names say what each page is for (owner request)

- Renamed where the old name was vague or overlapped: Studio profile → **Studio details**, Studio page →
  **Studio website**, Guest page → **Spotlight page**, Plan and AI credits → **Plan and Spotlight credits**,
  Availability → **Booking capacity**, Gallery defaults → **New gallery setup** (settings are never called
  "default"), Price list → **Services and rates**, Billing and invoices → **Quotes and invoices**,
  Messages → **Message wording**. Google Drive, Packages and Data and privacy stay.
- Every item in the settings side list has a one-line tooltip (the main sidebar's pattern); the settings
  home keeps its summaries. Name and logo live in Studio details; the website and Spotlight pages say so
  in their descriptions.
- URLs stay the same, and the old names stay as search aliases, so bookmarks and habits still work.

## 2026-12-15: Sidebar moves at once, keeps its top, can collapse (owner request)

- **Instant switch.** A sidebar click marks the new item active and swaps the page area for the route
  skeleton (`RouteSkeleton`, the same one `(studio)/loading.tsx` shows) straight away; the page replaces it
  when it arrives. The per-link spinner is gone. Ctrl/⌘-click and middle-click still open a new tab.
- **Fixed top.** Studio Slate, the studio, the switcher and Search stay put; only the menu scrolls, between
  the fixed top and the fixed foot.
- **Studio Slate is visible.** The lockup moved from a faded line at the foot to the top of the sidebar,
  full strength, over a gold hairline (`border-champagne/30`).
- **Collapse.** The foot has Collapse: the desktop sidebar becomes a 4.5rem icon rail with a tooltip on
  every icon. The choice is kept in the browser (`slate.sidebar.collapsed`). Phones keep the sheet.

## 2026-12-15: Dark mode passes WCAG AA everywhere (owner request)

- shadcn's built-in `dark:` utilities (tabs, inputs, selects, badges, checkbox, buttons) were written for
  shadcn's own dark palette and overrode ours, e.g. dark text on the oxblood active chip. They are removed:
  tokens switch, classes don't.
- A white `bg-surface` pill inside an oxblood band now sets `text-ink`, so its buttons don't inherit the
  band's light text.
- antd placeholders and secondary text take `ink-muted` / `ink-soft` from the token map in both themes.
- Checked with an in-page scan of every studio page in both themes (text against its real background,
  gradients at their worst end): no text under 4.5:1 (3:1 for large text), disabled controls excepted.

## 2026-12-15: One date and time picker everywhere, shadcn on react-day-picker (owner choice)

- The owner chose the shadcn picker (react-day-picker, already installed) over antd's DatePicker, so no new
  library and no ADR change. antd stays limited to booking surfaces (ADR 0015).
- Every date and time field uses `DatePicker`, `TimePicker` or `DateTimePicker` (`components/shared`); the
  last native `type="date" | "time" | "datetime-local"` inputs (studio website hours, overheads, paid-on,
  new enquiry, client gallery shoot date, invitation maker, shot checklist) are replaced. Typing still works
  (DD/MM/YYYY, "5:30 pm").
- The calendar wears the system: 40px cells, today in blush with rani-deep text, the selected day on the CTA
  gradient with `shadow-cta`, ranges on `rani-subtle`, labels in `ink-muted`, disabled days struck through.
  A footer offers Today (when allowed) and Clear.
- The time list became three columns (hour, minute in 5s, am/pm) instead of 96 quarter-hour rows; picking a
  minute completes the time and closes it. Without a chosen half, 7–11 read as morning and 12–6 as
  afternoon, matching how typed times are read.

## 2026-12-16: Invitations become scrollable wedding websites (owner request)

- The owner asked for a full, scrollable, responsive invitation website where the studio can add and
  remove text and photos, with an optional RSVP form.
- The maker has four steps (Design, Details, Page, Share). Page is a list of sections the studio adds,
  reorders, edits and removes: text, photos (grid or one under another, up to 12 each, 36 per site),
  schedule, venue, countdown and RSVP. Schedule, venue, countdown and RSVP appear at most once.
- RSVP is optional: without an RSVP section the public reply endpoint returns 404, and an optional reply-by
  date closes replies at the end of that day in IST (409 `rsvp_closed`). Party size and note can be turned off.
- Guests see a full-screen cover, a sticky section menu (buttons that scroll, because hash-mode invites keep
  the design in the URL hash) and alternating bands. The renderer uses container queries, so the phone
  preview in the editor and the real page lay out the same way.
- Invitations published before sections open with their message, schedule, venue and RSVP turned into
  sections (`withSections`), so nothing already shared changes for guests.
- The invite keeps its own studio-chosen palette and faces (as before); the editor around it uses Studio
  Slate tokens only. The full-screen preview has a light title bar so its close button stays visible over
  dark designs.

## Help & FAQ (2026-12-24)

- **Help & FAQ with the team form beside it (2026-12-24, owner).** From 1280px the answers are on the left and "Write to the Studio Slate team" stays in view on the right; narrower screens put it under the answers. No chat panel on this page (tried and dropped the same day); the round chat button stays as on every page. Answers are topic pills over single questions; "Most asked" opens first, search covers every topic, and an answer links to the page it talks about when the person's role can open it. Ask Slate answers from the same text: after editing `features/help/faq.ts`, run `node scripts/export-assistant-help.mjs`.
