# ADR 0016 — Billing documents rendered from HTML templates (WeasyPrint), replacing ReportLab

**Status:** Accepted (2026-12-06). The owner chose WeasyPrint over headless Chromium. CLAUDE.md's stack
table has a "Documents" row for it. Quotations use it now. Since 2026-12-06 an invoice can use any template
too (`render/invoice.py`); the classic ReportLab invoice stays the default until the studio picks one.
Each invoice stores the look it was first issued with (`invoices.look`), so a later template change
never reprints invoices a family already has. Receipts (in their invoice's look) and booking sheets
(in the studio's current look) use the templates too (`render/sheets.py`); studios on the classic
invoice keep the classic ReportLab receipt and sheet.

## Context
Quotations, invoices, receipts and the order sheet are drawn with ReportLab in
`backend/app/features/billing/pdf.py` (about 1,450 lines of hand-placed tables). It offers two looks
(classic, compact), two fonts (Helvetica, Times) and one accent colour. The owner wants a proper template
system: about 24 designs, the studio's own colours and fonts, and a quote web page that matches the PDF
(study: `docs/research/wedza-template-study.md`, plan: `docs/research/document-templates-plan.md`).

ReportLab can't do that at a sensible cost. Every layout is Python code, the fonts are the PDF base 14
(no Cormorant, no script faces, weak ₹ support), and the design can't be shared with the web page.

## Decision
- Every billing document becomes **one Jinja2 HTML template per layout plus a CSS file driven by design
  tokens** (CSS custom properties). Python fills the template from the same `QuoteData` / `InvoiceData`
  dataclasses used today, so `documents.py` barely changes.
- **WeasyPrint** turns the HTML into the PDF, in the API process (preview) and the worker (sending), in a
  thread with a small concurrency limit.
- **The preview stays the real PDF.** The builder keeps showing the server-rendered PDF in its iframe, so
  what the studio sees is exactly what the client gets.
- **Fonts are bundled** (OFL-licensed TTF files in `backend/app/assets/fonts/`, about 8 families) and
  WeasyPrint subsets them into each PDF. No font is fetched from the internet.
- **No network while rendering.** A custom `url_fetcher` serves only bundled fonts, bundled CSS and
  images the caller has already loaded as bytes (logo, signature, cover photo); anything else fails. Jinja
  autoescaping is on; colours are validated hex; studio text never becomes markup.
- A sent version freezes its **resolved design tokens**, not just a preset name, so later changes to a
  preset don't change documents already sent.

## Alternatives considered
- **Headless Chromium (Playwright) printing to PDF.** It renders exactly what a browser shows and handles
  every CSS feature. But it adds a ~300 MB browser to the image, 150–300 MB of memory per instance on a
  free 24 GB ARM box shared with Postgres, a process to supervise, and a browser to keep patched. We don't
  need JavaScript or full CSS grid in a printed page. Kept as the fallback if WeasyPrint's CSS support
  blocks a layout.
- **Keep ReportLab and add layouts in Python.** No new dependency, but every design is hundreds of lines
  of table code, web fonts stay out of reach and the web quote page can't share the design.
- **A paid PDF API (DocRaptor, PDFShift…).** Monthly fees per document and client data leaving our
  servers. Against "cost first".

## Trade-offs
- **System libraries.** WeasyPrint needs Pango (and HarfBuzz/fontconfig). The Docker image adds
  `libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0` (about 40 MB). On the Windows dev machine it needs
  the MSYS2 Pango package once; `DEVELOPMENT_GUIDE.md` gets the steps.
- **CSS subset.** Flexbox and paged media (`@page`, page numbers, running footers) work well; CSS grid is
  partial. Our layouts are designed for what WeasyPrint supports, and each has a golden test.
- **Speed.** Roughly 0.2–0.6 s for a 2–3 page quote, a bit slower than ReportLab. The builder already
  waits 500 ms after the last change, and identical requests can be served from a short cache keyed on the
  content hash.
- **Old documents look different.** Sent versions keep their content but are re-drawn by the new
  renderer (they were always rendered on demand). Old `classic` / `compact` layouts map to the closest new
  design so they stay recognisable; the amounts and words are unchanged.

## Revisit when
- A layout we want needs CSS WeasyPrint can't do → move that renderer to headless Chromium behind the same
  `render_pdf(html)` function.
- PDF rendering takes a noticeable share of CPU on the beta server → move all rendering to the worker and
  cache sent versions in R2.
