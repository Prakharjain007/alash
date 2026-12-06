"""Render every document template with sample data: PNG thumbnails for the template picker, and
optionally the PDFs for a closer look.

    uv run python scripts/render_document_templates.py            # thumbnails into the frontend
    uv run python scripts/render_document_templates.py --pdf out  # also write the PDFs to out/

Re-run it whenever a preset or the quotation template changes, and commit the PNGs.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

THUMBS = ROOT.parent / "frontend" / "public" / "document-templates"


def main() -> None:
    import pypdfium2 as pdfium

    from app.features.billing.render.design import TEMPLATES
    from app.features.billing.render.quotation import quotation_pdf
    from app.features.billing.render.sample import sample_quote

    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, help="also write each PDF into this folder")
    parser.add_argument("--only", help="one template id")
    parser.add_argument("--width", type=int, default=480, help="thumbnail width in pixels")
    args = parser.parse_args()
    THUMBS.mkdir(parents=True, exist_ok=True)
    if args.pdf:
        args.pdf.mkdir(parents=True, exist_ok=True)

    for t in TEMPLATES:
        if args.only and t.id != args.only:
            continue
        started = time.perf_counter()
        data = quotation_pdf(sample_quote(t.design))
        took = time.perf_counter() - started
        if args.pdf:
            (args.pdf / f"{t.id}.pdf").write_bytes(data)
        doc = pdfium.PdfDocument(data)
        page = doc[0]
        scale = args.width / page.get_width()
        page.render(scale=scale).to_pil().convert("RGB").save(THUMBS / f"{t.id}.png", optimize=True)
        print(f"{t.id:14} {len(doc)} pages  {took * 1000:5.0f} ms")


if __name__ == "__main__":
    main()
