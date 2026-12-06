# Wedza invoice, quote and portfolio-quote templates: how they are built

Studied 2026-12-06 in the owner's own Wedza partner account (read only, nothing saved). Purpose: learn
**how** a template system is built so Studio Slate can make its own. We do not copy Wedza's names,
colours, layouts or wording (CLAUDE.md: never copy a competitor's visual design).

## 1. The big idea: a template is a bundle of settings, not a hand-drawn page

Both builders work the same way. A "template" is a saved set of a few choices: a layout, two fonts,
a handful of colours and some shape options. The studio picks one, then can change any of those choices.
The 56 PDF templates come from about 56 layouts, but most of the variety comes from the colours and fonts.

That's the main lesson. We need a **small set of strong layouts + a design token set**, not 56 separate
pages.

## 2. Invoice and quote PDF builder

### Builder screen
- Preview of the real document on the left (the same HTML that renders the PDF), with Fit / Zoom.
- Switch between Invoice and Quote, a sample Download, and a Full view.
- Five steps on the right: **Design** (pick a template) · **Business** (logo, name, address, GSTIN/PAN,
  UPI, bank) · **Show/hide** · **Words** · **Style** (build your own).
- Clicking a field in Show/hide or Words highlights it in the preview. That's a nice touch.
- The PDF is rendered from HTML (the server uses a PDF view with web fonts: Inter, Manrope, Space Grotesk,
  Playfair, Cormorant, DM Serif, plus DejaVu/Free fonts).

### What one template stores (the style token set)
| Group | Settings |
|---|---|
| Layout | 1 of ~56 page structures (Cards, Letterhead, Banner, Side panel, Split header, Minimal, Receipt, Stripe, Gradient, Dark header, Tiles, Swiss, Frame, Statement, Elegant, Ledger-like, Ticket, Postcard, Memo, Gazette, Register…) |
| Type | body font, heading font, heading size, heading weight, heading case (as typed / capitals), heading italic, label case, body style, base size |
| Colour | 7 colours: main, deep, light, tint, text, soft text, paper |
| Shapes | header (logo left / right / centred / colour band), top box (plain / outline / solid / soft), services table (lines / boxed / striped / minimal), total bar (solid / outline / gradient), corner radius 0–24 px, spacing (compact / regular / airy) |
| Sections | order and on/off for: Dates and status · From and to · Services · Total and thank you · How to pay · Payment schedule · Terms |

### Show/hide fields (about 35)
- Business: logo, name, partner line, address, phone, email, GST, PAN, extra line (website/Instagram)
- Client: name, "Client" line, phone, address
- Top: dates-and-status box, number, issue date, event date, status
- Services: day headings, option/time/tax notes, what's included, qty column, listed (struck) price column
- Totals: before tax/tax/charges, discount, paid and balance, thank-you note, "view online" link
- Payment: bank, UPI, schedule, terms · Footer: footer note, page numbers

### The 56 templates, by design idea
Grouped by the idea behind them (the UI groups them as Luxury 13 / Modern 15 / Creative 15 / Classic 13):

- **Luxury / editorial (serif, airy, thin rules, cream or black paper):** centred monogram + gold rules;
  cream paper + bronze; black page + gold numbers; espresso paper + copper; navy crest in a gold frame;
  double rules with columns; wine header + italic name; right-aligned letterhead + large italic client.
  Pattern: Cormorant/Playfair headings, an outlined total, 0 radius, airy spacing, one metallic accent.
- **Modern / software (sans, tight grid, big amount):** Swiss with a huge amount and hairlines; "software"
  layout with the amount due up front; giant brand name over a heavy rule; tiles like a dashboard;
  numbered sections 01–03; dark side panel of details; key–value strip. Pattern: Inter/Space Grotesk,
  a solid total, small radius, one saturated accent.
- **Creative / playful:** ticket with a tear-off stub; postcard with a stamp; Polaroid-framed logo; confetti
  colour strip; diagonal colour block; two-colour blocks; gradient bar; ribbon title. Pattern: one
  physical metaphor per template, rounded cards, zebra tables.
- **Classic / formal:** letterhead, framed bill, statement (labels left), receipt in typewriter type,
  register form with dotted lines, ledger paper with a red margin, memo (To/From/Re), newspaper masthead,
  sentence-style "chancery", rubber-stamp status, spreadsheet-style header table. Pattern: Times/serif or
  condensed sans, boxed tables, compact spacing.

Every template shows the same content blocks; only the presentation changes. Line items are grouped by
**function date + name**, each item shows the option, the time, the tax note, "what's included" ticks, the
quantity, a struck **listed** price and the agreed amount. The totals block lists the listed price, the
discount, the amount before tax, the tax, the total, then paid and balance. The payment schedule shows a
status for each instalment.

### Money model
Classic is free and carries the Wedza footer; every other template and the Style builder costs a monthly
fee ("All access"). We don't need this: white label is already ours.

## 3. Portfolio quote (a quote website)

A quote opens as a one-page website, not a PDF, and has a Download quote button for the PDF.

### Sections (in order)
1. **Welcome / cover:** studio logo + name, Download quote, a small "Welcome" line, the couple's names
   (optionally in a script font), a tagline, chips for the date (+N more days), a countdown ("60 days to go")
   and the quote number, and a Scroll cue. Optional cover photo. Some templates add a monogram (A & K) and an
   ornament divider.
2. **Gallery** (optional): up to 6 named albums (Haldi, Wedding…), 8 photos each, album tabs and a
   lightbox.
3. **About us** (optional): heading, text, photo.
4. **The quote:** number, issued date, prepared for; per function a dated card with services,
   price and what's included; a calendar-tile "Dates" list (FEB 3 Haldi & Mehendi); the total; Download.
5. **Reviews** (optional): from the studio's website.
6. **Thank you:** message + **Accept quote / Reject quote** (reject asks for an optional reason and moves
   the lead to Lost).
- A sticky bottom bar with the quote number, total and Accept quote appears after the cover and hides at the
  Accept buttons.
- Sections fade in on scroll; the preview turns that off.

### Template = 7 layout switches + fonts
| Switch | Options |
|---|---|
| Cover (hero) | full photo · editorial (magazine) · split (side by side) · stack (photo above) · framed |
| Photo shape | rectangle · arch |
| Gallery | editorial · uniform grid · masonry · polaroid · film strip |
| Quote block | card · paper |
| Ornaments | on / off (monogram, dividers) |
| Numbered sections | on / off |
| Capital labels | on / off |
| Script font | Great Vibes / Pinyon Script / Parisienne |
| Body font | Inter / Jost |

10 templates are 10 combinations of these switches plus default colours (e.g. "framed + arch + editorial
gallery + paper + ornaments" = Indian-wedding style; "editorial + uniform + numbers + capitals" = magazine).

### Customisation tabs
- **Colours:** template · heading font (10: Cormorant, Playfair, Bodoni, Cinzel, Italiana, Marcellus,
  DM Serif, Jost, Anton, Inter, each with its own weight and letter-spacing) · "Names in script" switch ·
  section colours.
  - **AI colours:** pick one main colour (8 swatches or any) → 6 generated schemes computed in HSL from
    that one hue: Classic (dark cover + thank-you, light pages), Bold (main colour on cover), Soft (tints all
    through), Night (dark pages, light accent), Ivory (cream pages, colour as accent), Duo (colour + its
    complementary hue).
  - **Each section:** background, text and accent colour for each of the 6 sections, plus show/hide for the
    optional ones.
  - Text colour is picked automatically from the background brightness (light text on dark backgrounds).
- **Photos:** a default cover photo, an About us photo, up to 6 named albums × 8 photos (upload
  JPG/PNG/WebP up to 8 MB). For each quote (from the lead): its own cover and its own photos that replace the albums, plus a
  personal note.
- **Words:** welcome line (40), tagline (120), gallery heading, About us heading + text (1500), reviews
  heading, thank-you heading + message (400). Character limits on each.
- A "Use for every quote" switch, with a per-quote override.
- Live preview in an iframe, updated by `postMessage` with no reload; desktop and phone preview; Open.
- Price: ₹99 for 30 days.

## 4. Is a portfolio quote better than a PDF?

For **selling**, yes. It opens from WhatsApp on a phone, shows the studio's own photos, puts the couple's
names on the cover, counts down to the day and has a one-tap Accept. A PDF can't do any of that.
For **records**, no. GST invoices, printing and forwarding still need the PDF. Best: the portfolio page
is the quote link, with Download PDF on it; invoices stay PDF-first. Our share link already has accept /
ask for changes, so the portfolio quote is a themed version of it.

## 4a. Portfolio quote: each template's styling and structure

Each template is a setting for every switch plus a default colour set. Seen by toggling templates in the
builder's own preview.

| Template | Cover | Photo shape | Gallery | Quote block | Extras | Heading font | Colour idea |
|---|---|---|---|---|---|---|---|
| Ivory gold | full (soft radial glow behind names) | rectangle | editorial mosaic | card | none | Cormorant | dark cover and thank-you, cream pages, one gold accent |
| Noir editorial | editorial: giant names at bottom left, magazine style | rectangle | uniform 4:5 grid, slight greyscale | card | numbered sections, capitals | Bodoni | black and near-black, pale cream accent |
| Blush romance | split: text left, 4:5 photo right with an offset outline | arch | masonry (3 columns) | card | script names | Playfair + script | blush pages, rose accent, deep plum thank-you |
| Sage garden | stack: wide photo with a text card overlapping it | rectangle | polaroid (white frames, ±2° tilt) | card | script names | Cormorant + script | sage green on pale greens |
| Royal maroon | framed: photo in a double frame with a monogram overlapping | arch | editorial mosaic | paper | ornaments (kicker with lines, inset border on every section, monogram circle) | Cinzel + script | deep maroon, gold ornaments, cream pages |
| Midnight champagne | full | rectangle | film strip (dark band with sprocket holes, scrolls sideways) | card | ornaments, capitals | Italiana | navy night, champagne accent |
| Pure minimal | stack | rectangle | uniform grid | card | numbered sections, capitals | Jost | black on white, no accent colour |
| Terracotta sun | split | rectangle | film strip | card | numbered sections | DM Serif | warm sand pages, terracotta accent, brown gallery band |
| Vogue mono | editorial | rectangle | masonry | card | numbered sections, capitals | Anton (condensed) | black and white, one red accent |
| Lavender dream | framed | arch | polaroid | paper | script names | Marcellus + script | pale lilac pages, violet accent |

How the parts look:
- **Quote "card":** two columns. The left column lists the services, grouped by function. The right side
  panel holds the dates as month/day tiles, the total and Download. **Quote "paper":** a single centred
  column with a "Quotation" heading, an ornament and a thin inner outline, like a printed sheet.
- **Thank-you:** a big script or serif heading, then Accept (filled pill in the accent colour) and Reject
  (outline).
- Ornaments and the script font are what make a template feel "Indian wedding". Numbered sections and
  capitals make it feel "magazine".

## 4b. Invoice/quote PDF: each of the 56 templates

All 56 share the same body: day rows (date · function), each item with option/time/tax note, ✓ included
items, qty, a struck listed price and the amount; a totals block (listed, discount, before tax, tax, total,
paid, balance); a payment schedule table with statuses; terms; footer. Only the **header**, **type**,
**colour** and the **shape of the table and total** change. Notes are ours, in our own words.

### Luxury (13): serif, airy, thin rules, one metallic or jewel accent
| Key | Header structure | Look |
|---|---|---|
| ivory_gold | centred monogram box, studio name in spaced capitals, gold rule | italic client name, outlined gold total |
| atelier | name left, large italic document title top right, labels-left meta | cream paper, bronze |
| noir | as atelier but on a black page | gold figures, gold outlined total |
| edition | giant serif document title with a full stop, "for / by" columns in italics | green rule |
| quartz | studio name right in spaced capitals, client large on the left | pale, quiet |
| royal | navy header band with a gold inner frame and a crest | centred italic client, serif capitals for item names |
| marble | centred name, a 4-column meta strip between double rules | grey and black |
| velvet | wine header band, italic name | pink client panel with a left bar, solid wine total |
| champagne | stacked meta in a left column beside a vertical gold rule | warm gold |
| ember | espresso page, framed crest box | copper accent |
| heritage | centred seal, business left / client right, meta strip | solid maroon total |
| opal | the whole header in one soft rounded lavender card | rounded, soft |
| sterling | right-aligned letterhead | large italic sapphire client |

### Modern (15): sans, tight grid, one saturated accent, solid total
| Key | Header structure | Look |
|---|---|---|
| onyx | black header band | rose total |
| mosaic | meta in coloured tiles + from/to cards | indigo |
| swiss | dense small grid, hairlines | red, outlined total |
| monolith | huge bold studio name over a heavy rule | orange strip and total |
| linear | document title + key–value list | purple |
| index | big 01 / 02 numbered columns | green |
| slate | one slim bar, compact | navy, striped table |
| vector | giant pale document title, 3-column grid | sky blue |
| kinetic | a bar of coloured chips for the meta | orange |
| metric | ruled strip of large figures (total, paid, balance) | teal |
| blueprint | dashed boxes, monospace labels | blue |
| console | dark code-style header with key: value lines | green on dark |
| nova | big client left, dark detail panel right | violet |
| axis | split by a vertical rule, dark table header | red |
| pulse | thin pink top line, tinted meta strip | pink |

### Creative (15): one physical idea or bold colour block each, rounded, striped tables
| Key | Header structure | Look |
|---|---|---|
| marigold | full-width colour band with logo and number, meta strip under it | orange, tinted day rows, solid total |
| emerald | coloured block on the left with the studio name, meta right | green, solid total |
| midnight | logo left, solid colour meta block right | navy, solid total |
| blush | centred monogram, a meta strip with a left accent bar, two tinted from/to cards | pink, serif |
| aurora | gradient line along the top | pink→violet gradient total |
| prism | a gradient card with the client's name very large | pink→violet |
| duo | header split into two colour blocks (number on one, logo on the other) | orange + navy |
| confetti | multi-colour strip across the top | pink accent, tinted meta, solid total |
| postcard | "Dear <client>," greeting in serif, stamp box top right, address lines | outlined total |
| ticket | client card left, a stub box right with the number and dates (dashed edge) | indigo, solid total |
| polaroid | logo in a framed square, serif name | peach/coral, solid total |
| sunrise | full-width gradient band with centred logo and name | orange gradient |
| collage | three blocks: number tile, dark name tile, client tile | navy + blue |
| ribbon | a "document title" ribbon tab top left | teal |
| bloom | centred round monogram, italic serif name, rounded meta pills | soft rose, centred client |

### Classic (13): formal paper forms, boxed tables, compact
| Key | Header structure | Look |
|---|---|---|
| classic | logo + name left, number right, meta row, from/to boxes | red accent, solid total (the free one) |
| royal_plum | centred monogram and serif name, serif document title right | plum, thin rules |
| monochrome | name and big document title in capitals | black only, every label in capitals |
| typewriter | centred, all monospace, receipt-like | black, a "part paid" chip in colour |
| frame | centred logo, title between double rules, boxed meta grid | mint/teal, everything in boxes |
| ledger | one long ruled line of meta under the name | black total bar, ledger feel |
| register | form fields with labels and underlines, outlined title box | navy, form-like |
| gazette | newspaper masthead: big serif name between rules, small date line | red, solid total |
| bookkeeper | name left, number chip right, boxed meta | green, solid total |
| memo | huge title, then TO / FROM / DATE / RE lines | yellow accent, outlined total |
| chancery | a sentence instead of a meta grid ("Billed to … order dated …") | serif, italic title |
| stamp | status written as a rubber stamp (outlined, slightly rotated) | red |
| tabular | black header table holding all the meta | mustard, spreadsheet feel |

### What the 56 teach us
- About 10 **header patterns** produce most of the variety: centred monogram, letterhead (left/right), colour
  band, split blocks, side panel, meta tiles/strip, big title, greeting letter, form fields, masthead.
- After that, everything is tokens: serif or sans, capitals or not, one accent colour, an outlined or solid
  or gradient total, and a lined, boxed, striped or minimal table.
- A physical idea (ticket, postcard, stamp, memo, ledger) is the cheapest way to make a template memorable.
  It needs only a small header change.

## 5. What we take (principles, not designs)

1. **A template is data.** Store `{layout, fonts, colours, shapes, sections, words}` as JSON per studio
   (we already have `QuoteLayout` and `quote_layout_default`); templates are just presets.
2. **One renderer for preview and PDF.** HTML templates turned into PDFs, so the live preview is the PDF.
   ReportLab can't do web fonts or rich layouts. Switching the renderer is a stack change and needs the
   owner's OK.
3. **Few layouts, many looks.** About 8–10 layouts of our own, each with 2–3 presets → 20–30 templates.
4. **One-colour schemes.** Generate whole palettes from one brand colour in HSL, with automatic text
   contrast (check ≥ 4.5:1, which Wedza doesn't).
5. **Per-section control** with show/hide, reorder, and words with character limits.
6. **Highlight the field in the preview** when it's edited.
7. **Photos:** a cover, an About photo and named albums, picked from the studio's **own Studio Slate
   galleries** (we already host them, which Wedza removed) as well as uploads; per-quote overrides.
8. **Portfolio quote:** cover with names/monogram/countdown, gallery, about, the quote by function,
   reviews, thank-you with Accept / Ask for changes, a sticky total bar, light on 4G.

What we do better and keep: GST fields on every design, quote versions, packages, white label, design
tokens with contrast checks.
