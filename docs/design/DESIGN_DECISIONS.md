# Design decisions

Newest first. Add an entry whenever a token, component or pattern changes, with the reason.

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
