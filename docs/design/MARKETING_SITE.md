# Marketing site v3: the app palette in light and dark bands (owner brief 2026-11-17)

The public site (`src/app/(marketing)`) is professional, minimal and clean. It sells four things and
says each thing once. It uses the app's own Oxblood Editorial Luxury palette:
- Light bands: the pages are the light workspace.
- Dark bands: the hero, the closing call to action and the footer use the dark oxblood of the sidebar.

v3 replaced v2 (Marigold Night, 2026-11-16), which the owner found childish and repetitive.
- Removed from v2: the thread/film-strip hero, the pinned dashboard zoom, the read-along text, cartoon illustrations, glossy icon chips, coloured glows, the jaali pattern, pointer tilt, 27 feature cards and pages, and the "every plan includes" block that appeared on several pages.
- The owner briefly tried a navy palette, then chose the app palette the same day.

## Palette (role tokens in `globals.css`, switched by `.tone-dark`)

Marketing components use role tokens that are real CSS variables (a plain `@theme`, not `inline`). A
band with `.tone-dark` switches them. Every value is an app token.

| Token | Light (pages) | Dark (`.tone-dark` bands) |
|---|---|---|
| `canvas` | paper #FAF5F6 | oxblood #351019 |
| `canvas-raised` | parchment #F3E9EC | oxblood-hover #65283D |
| `canvas-high` (cards) | surface #FFFFFF | oxblood-hover |
| `canvas-line` | line #DDD2C3 | burgundy #713F49 |
| `fg` / `fg-soft` / `fg-muted` | ink / ink-soft / ink-muted | paper at 100 / 78 / 64% |
| `accent` / `accent-hover` | oxblood / oxblood-hover | champagne #B69A70 / lighter |

Rules:
- The accent is the primary button and the only highlight.
- No gradients except the brand gradient (oxblood → oxblood-hover) on dark bands and the primary button; no glows, gloss or coloured cards.
- Cards are surface panels with a hairline border and the card shadow.

## Type

Cormorant Garamond for headings at 20px and up, Inter for everything else. No all-caps labels and no
one-word accents.

## Shared blocks (`src/components/marketing/`)

- `section.tsx`: `PageHero`, `MarketingSection`, `SectionLabel`, and `ctaPrimary` (sand pill) and
  `ctaSecondary` (outline pill).
- `glass.tsx` / `glass-panel.tsx`: quiet panels with a faint fill and a hairline border.
- `glass-icon.tsx`: a hairline icon tile.
- `patterns.tsx`: a faint dot or line grid.
- `frames.tsx`: browser and phone chrome for real screenshots or drawn screens.
- `motion.tsx`: `MotionRoot` and `EASE_OUT` only. Motion answers clicks (accordions, demos), never
  the scroll.

## What each page says (say it once)

| Page | Owns | Does not repeat |
|---|---|---|
| `/` | Hero on oxblood with real screenshots and the couple line art; "what it saves" infographics; one section per focus feature with a See it / Try it switch (the demos live here only); links to the two audience pages | Comparisons, prices, FAQ |
| `/features` | The four focus features as cards with custom infographics; every other feature once, in accordion tables | Feature detail, prices |
| `/features/{face-search, photo-selection, quotations, event-dates}` | Three blocks with product visuals, then previous/next. The "Try it" link goes to the feature's section on Home | The demo, the supporting-features table |
| `/for-studios` | What each role gets (owner, manager, photographer/editor, freelance crew) with real screenshots; business benefits; your data | Feature-by-feature detail |
| `/for-guests` | The family's album selection and the guest selfie flow as steps; privacy promises | Studio-side features |
| `/why-studio-slate` | The usual way against Studio Slate, stage by stage; the tool-type comparison as accordion tables; running costs | Feature lists |
| `/pricing` | Plans from the API, limits compared, face-search packs, billing questions | Feature lists |
| `/faq` | Topic rail and one-open-at-a-time questions (no search): photos and Drive, galleries, privacy, team | Billing questions (link to `/pricing#billing`) |

Interaction rules (owner, 2026-11-17):
- Cards lift on hover (`lift` utility) and lean towards the pointer (`PointerTilt`). Nothing moves on scroll.
- Accordions open smoothly: `<details class="acc" name="…">` (exclusive) or `FaqAccordion` (one open).
- Colour bands do not alternate. Oxblood is used only for the page heroes, the closing call-to-action panel and the footer; everything else is ivory.
- Semantic colours (success, info, warning, danger) bring contrast to infographics.
- No photographs: the couple and mandap are line art (`wedding-art.tsx`). Real app screenshots are used wherever a screen shows no photos.
- Features opens a hover submenu in the header; clicking it goes to /features.

The focus features are AI face search, photo selection, the quotation maker and event dates (owner
decision 2026-11-17). Smaller features never get a card or a page; they are rows in
`features/marketing/features/more-features.ts`.

## Rules carried over

- Never hardcode prices; they come from `getPlanCatalogue()`.
- Never name competitors.
- Never show wedding photos: photo-led screens are drawn in code with plain tiles.
- No invented numbers, reviews or logos.
- Every claim maps to a Built row in `docs/FEATURE_MAP.md`.
- One h1 per page.
- Contrast ≥ 4.5:1 for text.
- 44px touch targets.
- No horizontal page scroll at 375px.
