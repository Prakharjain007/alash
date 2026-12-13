"""Isolated parser process for bounded PDF, Word, and plain text extraction."""

import io
import json
import sys
from contextlib import closing
from xml.etree import ElementTree
from zipfile import ZipFile

import pypdfium2

MAX_BYTES = 3 * 1024 * 1024
MAX_TEXT = 12_000
MAX_PAGES = 8
WORD_PARAGRAPH = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"
WORD_TEXT = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"


def extract(data: bytes, kind: str) -> tuple[list[str], bool]:
    if kind == ".pdf" and data.startswith(b"%PDF-"):
        remaining = MAX_TEXT
        with pypdfium2.PdfDocument(data) as pdf:
            pages = []
            for i in range(min(len(pdf), MAX_PAGES)):
                with closing(pdf[i]) as page, closing(page.get_textpage()) as text_page:
                    length = text_page.count_chars()
                    if length > remaining:
                        pages.append(text_page.get_text_range(0, remaining))
                        return pages, True
                    text = text_page.get_text_range().strip() if length else ""
                    pages.append(text[:remaining])
                    remaining -= len(pages[-1])
                    if remaining == 0:
                        return pages, True
            return pages, len(pdf) > MAX_PAGES
    if kind == ".docx":
        with ZipFile(io.BytesIO(data)) as archive:
            document = archive.getinfo("word/document.xml")
            if document.file_size > 512_000:
                raise ValueError("Word document is too complex")
            with archive.open(document) as file:
                xml = file.read(512_001).decode("utf-8-sig")
            if "<!" in xml:
                raise ValueError("Unsupported XML")
            # ZIP members are read by exact name and never unpacked onto the host.
            root = ElementTree.fromstring(xml)  # noqa: S314
            value = "\n".join(
                "".join(node.text or "" for node in p.iter(WORD_TEXT)) for p in root.iter(WORD_PARAGRAPH)
            )
    elif kind in (".txt", ".md"):
        value = data.decode("utf-8-sig")
        if "\x00" in value:
            raise ValueError("Binary file")
    else:
        raise ValueError("Unsupported file")
    return [value[:MAX_TEXT]], len(value) > MAX_TEXT


def main() -> None:
    if sys.platform != "win32":
        import resource

        memory = 512 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
    data = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Document too large")
    pages, truncated = extract(data, sys.argv[1])
    sys.stdout.write(
        json.dumps({"pages": [page.replace("\x00", "") for page in pages], "truncated": truncated})
    )


if __name__ == "__main__":
    main()
