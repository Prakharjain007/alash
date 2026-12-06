# Plan: document templates and the quote page

Status: plan, 2026-12-06. Nothing is built yet. It is based on `wedza-template-study.md`; the renderer
decision is ADR 0016 (proposed). Every layout, preset name, colour and word here is our own. None of
Wedza's template names, layouts or wording may be reused (the study lists them, so check against it).

## Goal
- A studio picks a good-looking design for its quotation in one click, then makes it its own (colour,
  fonts, shapes, sections, words, photos) without breaking it.
- The same design carries over to invoices and receipts, and to the quote link the family opens on their
  phone (the "quote page").
- The preview is always the real PDF. A sent version never changes its look.

## 1. Design model: a template is data

A design is one JSON object (`DocumentDesign`). It is stored:
- on each quotation version, inside `QuoteContent.layout`, frozen on send;
- as the studio default per document type: `studios.quote_layout_default` (exists) and a new
  `invoice_design_default`.

```text
DocumentDesign
  preset        "sindoor" | … | "custom"   which preset it started from (for the picker only)
  layout        one of 8 page layouts (below)
  palette       { brand: "#hex", scheme: light | tinted | deep | ivory | contrast }
                 + resolved tokens: accent, accent_deep, tint, wash, ink, ink_soft, paper
  type          { heading: font id, body: font id, heading_case: as_typed | capitals,
                  names_italic: bool, scale: small | regular | large }
  shape         { table: lines | boxed | striped | open, total: solid | outline | bar,
                  corners: square | soft | round, spacing: compact | regular | airy,
                  rules: none | thin | double, ornament: none | divider | monogram }
  sections      existing: order, hidden, headings, blocks, program_columns, show_* switches
  words         existing: title_text, closing_note, headings; new: greeting, thank_you
  page          existing: page_size, margins, logo position
  photos        quote only: cover photo (optional)
```

Rules:
- **Resolved tokens are saved, not only the preset name**, so a sent version keeps its look if a preset
  changes later.
- **The palette comes from one colour.** The studio picks one brand colour, and the server makes five
  schemes from it in OKLCH/HSL (light pages with a coloured header, soft tints all the way through, a deep
  header with light pages, ivory with the colour as an accent, high contrast). Every text and background
  pair is checked to **at least 4.5:1** and nudged lighter or darker until it passes. Studios can still
  edit any token, and the check runs again on save.
- Existing `accent` names (espresso, oxblood…) become starting brand colours. Old `style: classic |
  compact` maps to layout `desk` with `spacing: regular | compact`, and `font: sans | serif` maps to a
  font pair. Old saved layouts are upgraded on read; no data migration is needed.

## 2. Eight layouts of our own

The body is the same everywhere: programs by function, deliverables, complimentary, price block, add-ons,
notes, payment policy, terms, the studio's own blocks, signature, footer. A layout decides the **header,
the first page and where the key figures sit**. These suit an Indian wedding quote:

| Layout | Idea | Best for |
|---|---|---|
| `desk` | Logo and studio details on one side, document title and meta on the other, a thin rule | the safe default; invoices |
| `crest` | Centred monogram of the couple's initials, names large in the heading font, the studio below | wedding quotes |
| `cover` | Page 1 is a cover: couple's names, dates, studio, optional cover photo; content starts on page 2 | premium quotes |
| `band` | Full-width colour band holding logo, title and number; meta in a strip under it | bold, modern |
| `margin` | A tinted column down the left of page 1 holding dates, contacts and the total | detailed multi-function quotes |
| `letter` | Opens like a letter ("Dear …,"), the intro as a paragraph, signed at the end | personal, warm |
| `summary` | A strip of key figures first (total, advance, balance, event dates), then the detail | invoices, receipts |
| `compact` | Small type, boxed tables, everything on as few pages as possible | long lists, printing |

## 3. Presets: about 24 to start

3 per layout, each a palette + type + shape setting. Names come from Indian textiles, spices and places,
so they sound like weddings and not like software, for example: Sindoor, Kesar, Mehndi, Haldi, Chandni,
Jharokha, Haveli, Banarasi, Pashmina, Kohl, Neem, Indigo Print, Monsoon, Rangoli, Sandal, Jaali… Groups in
the picker: **Wedding**, **Modern**, **Minimal**, **Formal**.

Fonts bundled (all OFL): Cormorant Garamond and Inter (already ours), Playfair Display, Marcellus, Cinzel,
DM Serif Display, Jost, Manrope, plus two script faces for the couple's names (e.g. Great Vibes,
Alex Brush). That's 10 families, subset into each PDF.

Every preset gets a **thumbnail** (PNG of page 1 with sample data). A script renders them, they are
committed under `frontend/public/document-templates/`, and they are re-run when a preset changes.

## 4. Renderer (ADR 0016)

```text
backend/app/features/billing/render/
  __init__.py        render_pdf(kind, data, design) -> bytes; render_html(...) for tests
  design.py          DocumentDesign, presets, palette generator, contrast check, upgrade from v2
  fonts.py           font ids -> bundled files, @font-face CSS
  fetcher.py         url_fetcher: bundled assets and in-memory images only
  templates/
    base.css         tokens -> CSS variables, @page, page numbers, footer
    parts/           header_*.html.j2 per layout, programs, price, add_ons, terms, signature…
    quotation.html.j2  invoice.html.j2  receipt.html.j2  order.html.j2
backend/app/assets/fonts/   TTF files + OFL licence texts
```

- `documents.py` keeps building `QuoteData` / `InvoiceData`. Only the last call changes, from
  `pdf.quotation_pdf(d)` to `render.render_pdf("quotation", d, design)`.
- Runs in `anyio.to_thread` with a semaphore (2 at a time on the beta box). An LRU cache keyed on a hash
  of the data and design serves repeated preview requests.
- Tests:
  - a golden test per layout × document type: the HTML is snapshot-tested, and the PDF is checked for
    page count, text present and fonts embedded;
  - the contrast check runs over every preset × scheme;
  - the existing billing tests keep passing, because the same data comes out.
- `pdf.py` (ReportLab) is deleted once invoices, receipts and the order sheet have moved (step D).

## 5. Builder UI (quotation maker and invoice design)

The quotation maker keeps its big window with the live PDF on the left. The right-hand Design panel
becomes:

1. **Templates:** thumbnail grid with group tabs. Picking one replaces only the look (layout, palette,
   type, shape), never the content, section order or words.
2. **Colours:** one brand-colour picker (the studio's logo colour suggested first), the five generated
   schemes as swatches, then "Edit colours" for single tokens. A contrast warning shows inline.
3. **Fonts:** heading and body pickers (each option shown in its own face), capitals and italic switches,
   size.
4. **Layout and shapes:** layout, table, total, corners, spacing, rules, ornament.
5. **Sections:** today's order, show/hide and studio blocks (kept as is).
6. **Words:** document title, headings, greeting, closing and thank-you lines, with character limits.
7. **Photos:** cover photo for the `cover` and `crest` layouts, chosen from the studio's page photos and
   its own galleries (web copies only), or uploaded.

The other controls:
- "Use as default for new quotations" (exists). "Reset to template".
- Invoices get the same panel, minus photos. GST fields can't be hidden on a tax invoice.

The app UI itself stays Oxblood Editorial Luxury. Only the document is themed. Like client-gallery themes,
documents count as **studio content**. A `DESIGN_DECISIONS.md` entry says so and fences the extra fonts and
palettes to documents and the quote page.

## 6. The quote page (`/q/[token]`)

Today it shows the title, Download PDF and Accept / Ask for changes. It becomes a themed one-page site
that uses the **same design tokens** as the PDF:

1. **Cover:** couple's names (script optional), dates, a countdown to the first function, studio logo,
   optional cover photo; cover style follows the layout (photo, crest or plain).
2. **Our work** (optional): up to 12 photos from the studio's public page (already uploaded and stored)
   or picked from its galleries, grid or strip, lazy-loaded through signed image URLs.
3. **About the studio** (optional): from the studio page.
4. **The quote:** each function as a dated card with what's covered, the deliverables, the price block
   and add-ons, then Download PDF.
5. **Kind words** (optional): the reviews already collected on the studio page.
6. **Thank you:** Accept / Ask for changes (existing flow), and a sticky bar with the total and Accept
   on phones.

Constraints:
- **Light on 4G:**
  - fonts loaded only on this route, at most 2 families;
  - images in 400 px and 2048 px web copies, with lazy loading;
  - no animation library; respect reduced motion.
- **Photos of past couples are shown to a prospect.** The photo picker says that the studio confirms it
  has the couples' permission.
- **Who gets it:** whether the quote page is on every plan, a paid extra or part of a higher plan is a
  config flag (`entitlements`), never hardcoded (pricing isn't decided).

## 7. Order of work

| Step | What | Done when |
|---|---|---|
| A. Spike (1–2 days) | WeasyPrint + Pango on Windows and in the Docker image; render today's quotation as HTML (`desk`) with Inter and Cormorant; measure time and memory | owner accepts ADR 0016 from the result |
| B. Quotation renderer | design model, palette and contrast, fonts, 8 layouts, ~24 presets, upgrade of old layouts, golden tests | every existing quotation renders; billing tests pass |
| C. Builder UI | template grid, colours, fonts, shapes, words, photos; thumbnails script; default per studio | checked in the browser at 1366/768/375 |
| D. Invoices, receipts, order sheet | the same renderer and panel; invoice presets; delete ReportLab | `pdf.py` gone, tests pass |
| E. Quote page | themed `/q/[token]` sections, photo picker, sticky bar, entitlement flag | works on a low-end Android profile over 4G (Lighthouse mobile) |

A → B → C is the critical path. D and E can run in parallel after B. Each step ends with ruff, mypy, pytest,
typecheck, lint and unit tests; Playwright only at the end of C and E.

## 8. Decisions still needed from the owner
1. **Accept ADR 0016** (WeasyPrint) after the spike, or prefer headless Chromium.
2. **Quote page access:** on every plan, a paid extra or a higher plan (only a flag now).
3. **Preset names and groups:** happy with Indian textile and spice names?
4. **Old sent quotations** are re-drawn in the closest new design (same words and amounts). OK, or freeze
   the old PDFs as files in R2 at cut-over?
