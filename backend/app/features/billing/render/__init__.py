"""HTML templates turned into PDFs with WeasyPrint (ADR 0016).

Rendering never touches the network: the URL fetcher serves only the bundled fonts and `data:` URLs
built from images the caller has already loaded. Jinja autoescapes everything the studio typed.
"""

from __future__ import annotations

import base64
import os
import sys
from io import BytesIO
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

if sys.platform == "win32":  # the dev machine: Pango comes from MSYS2 (DEVELOPMENT_GUIDE.md)
    os.environ.setdefault("WEASYPRINT_DLL_DIRECTORIES", r"C:\msys64\ucrt64\bin")

FONTS_DIR = (Path(__file__).resolve().parents[3] / "assets" / "fonts").resolve()
_FONTS_URI = FONTS_DIR.as_uri()
_TEMPLATES = Path(__file__).resolve().parent / "templates"

env = Environment(
    loader=FileSystemLoader(_TEMPLATES),
    autoescape=select_autoescape(["html", "j2"], default=True),
    trim_blocks=True,
    lstrip_blocks=True,
)


def font_url(file_name: str) -> str:
    return f"{_FONTS_URI}/{file_name}"


def image_uri(data: bytes | None) -> str | None:
    """A data: URL for a PNG/JPEG/WebP the PDF may print; None when the bytes aren't a readable image."""
    if not data:
        return None
    try:
        from PIL import Image

        with Image.open(BytesIO(data)) as img:
            img.verify()
            fmt = (img.format or "").lower()
    except Exception:  # an unreadable image is left out, never breaks the document
        return None
    mime = {"png": "image/png", "jpeg": "image/jpeg", "webp": "image/webp"}.get(fmt)
    if not mime:
        return None
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


def _fetcher() -> Any:
    """A WeasyPrint fetcher that serves data: URLs and the bundled fonts, and refuses anything else."""
    from weasyprint.urls import URLFetcher

    class LocalOnly(URLFetcher):  # type: ignore[misc]
        def fetch(self, url: str, headers: Any = None) -> Any:
            if url.startswith("data:") or (url.startswith(_FONTS_URI + "/") and ".." not in url):
                return super().fetch(url, headers)
            raise ValueError("Documents may not load outside resources")

    return LocalOnly(allowed_protocols={"data", "file"})


def html_to_pdf(html: str) -> bytes:
    """The PDF of a document page; its <title> becomes the PDF title."""
    from weasyprint import HTML

    page = HTML(string=html, url_fetcher=_fetcher(), base_url=_FONTS_URI + "/")
    return bytes(page.write_pdf() or b"")


def render(template: str, **context: Any) -> str:
    return env.get_template(template).render(**context)
