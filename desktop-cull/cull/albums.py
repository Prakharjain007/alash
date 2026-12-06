"""Match submitted picks to local sources and build album pages."""

import csv
import re
from pathlib import Path

from PIL import Image, ImageOps

from cull import develop, exporter, slate_web


def match(catalog, booking_id, photos):
    rows = {row["id"]: dict(row) for row in catalog.q("SELECT id, rel, raw_rel FROM photos")}
    prior = {}
    for item in catalog.get("gallery_export", {}).get("manifest", []):
        if catalog.get(slate_web.receipt_key(booking_id, item), {}).get("done"):
            path = Path(item["path"])
            name = re.sub(r"[^A-Za-z0-9._\- ]+", "_", path.name)[:255]
            prior.setdefault((f"Slate Cull · {path.parent.name}", name), []).append(item["id"])

    root = catalog.folder.resolve()
    output = []
    for photo in photos:
        receipt = catalog.get(f"slate_photo:{slate_web.ORIGIN}:{booking_id}:{photo['id']}")
        candidates = prior.get((photo["folder"], photo["filename"]), [])
        if receipt:
            row = rows.get(receipt["id"])
            if row and receipt.get("rel") and row["rel"] != receipt["rel"]:
                row = None
        else:
            row = rows.get(candidates[0]) if len(candidates) == 1 else None
        sources = []
        if row:
            for relative in dict.fromkeys((row["rel"], row["raw_rel"])):
                if relative:
                    source = (root / relative).resolve()
                    if source.is_relative_to(root) and source.is_file():
                        sources.append(source)
        output.append((photo, sources))
    return output


def export(catalog, matched, layout):
    if not any(sources for _, sources in matched):
        raise ValueError("No submitted picks match readable originals in this event.")
    dest = exporter._new_export_dir(catalog.folder / "Album picks", catalog.folder, True)
    pages = []
    missing = []
    with (dest / "selection.csv").open("w", newline="", encoding="utf-8") as report:
        writer = csv.writer(report)
        writer.writerow(["Order", "Gallery photo", "Originals copied"])
        for number, (photo, sources) in enumerate(matched, 1):
            copied = []
            for source in sources:
                target = dest / "Originals" / f"{number:04d}-{source.name}"
                try:
                    exporter._copy(source, target)
                    copied.append(target)
                except OSError:
                    missing.append(source.name)
            if copied:
                pages.append(copied[0])
            elif not sources:
                missing.append(photo["filename"])
            writer.writerow([number, photo["filename"], ", ".join(path.name for path in copied)])
    if layout:
        spread_dir = dest / "Pages"
        spread_dir.mkdir()
        slots = 1 if layout == "single" else 2
        proof = dest / "Album proof.partial.pdf"
        for offset in range(0, len(pages), slots):
            batch = pages[offset:offset + slots]
            canvas = Image.new("RGB", (3600, 2400), "white")
            width = 3360 if len(batch) == 1 else 1620
            for col, path in enumerate(batch):
                try:
                    image = ImageOps.contain(develop.load_original(path), (width, 2160))
                except (OSError, RuntimeError, ValueError):
                    missing.append(path.name)
                    continue
                x = 120 + col * 1740 + (width - image.width) // 2
                canvas.paste(image, (x, (canvas.height - image.height) // 2))
            spread = spread_dir / f"{offset // slots + 1:04d}.jpg"
            canvas.save(spread, quality=95, dpi=(300, 300))
            # shortcut: fixed 12 by 8 inch proofs, add paper sizes and bleed with a lab export workflow.
            canvas.save(proof, "PDF", append=offset > 0, dpi=(300, 300))
        if pages:
            proof.replace(dest / "Album proof.pdf")
    return {"folder": str(dest), "matched": len(pages), "missing": missing}
