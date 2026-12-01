import csv
from pathlib import Path
import shutil

from engine import RAW


def export_picks(photos, source, destination):
    source = source.resolve()
    destination = destination.resolve()
    if destination.is_relative_to(source):
        raise ValueError("Choose an export folder outside the source folder.")
    destination.mkdir(parents=True, exist_ok=True)
    copied = failed = 0
    with (destination / "studio-slate-picks.csv").open("x", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["Relative path", "Status"])
        selected = {photo.path for photo in photos if photo.pick}
        jpeg_keys = {(path.parent, path.stem.casefold()) for path in selected
                     if path.suffix.lower() in {".jpg", ".jpeg"}}
        for directory in {parent for parent, _ in jpeg_keys}:
            selected.update(
                path for path in directory.iterdir()
                if path.suffix.lower() in RAW and (directory, path.stem.casefold()) in jpeg_keys
                and path.is_file() and not path.is_symlink()
            )
        for path in sorted(selected):
            relative = path.relative_to(source)
            target = destination / relative
            try:
                if not target.parent.resolve().is_relative_to(destination):
                    raise OSError("Output path escapes the export folder.")
                target.parent.mkdir(parents=True, exist_ok=True)
                with path.open("rb") as original, target.open("xb") as copy:
                    try:
                        shutil.copyfileobj(original, copy)
                    except OSError:
                        copy.close()
                        target.unlink()
                        raise
            except OSError as exc:
                failed += 1
                writer.writerow([safe_cell(relative.as_posix()), safe_cell(str(exc))])
            else:
                copied += 1
                writer.writerow([safe_cell(relative.as_posix()), "Copied"])

    return copied, failed


def safe_cell(value):
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value
