"""Match the couple's submitted album picks to local originals and copy them out."""

import csv
import re
from pathlib import Path

from cull import exporter, slate_web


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


def export(catalog, matched):
    if not any(sources for _, sources in matched):
        raise ValueError("No submitted picks match readable originals in this event.")
    dest = exporter._new_export_dir(catalog.folder / "Album picks", catalog.folder, True)
    found = 0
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
                found += 1
            elif not sources:
                missing.append(photo["filename"])
            writer.writerow([number, photo["filename"], ", ".join(path.name for path in copied)])
    return {"folder": str(dest), "matched": found, "missing": missing}
