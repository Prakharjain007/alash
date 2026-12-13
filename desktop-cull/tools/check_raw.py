"""Check camera originals through Slate's preview and optional full RAW decode."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cull import develop, media


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path, nargs="+")
    parser.add_argument("--render", action="store_true", help="Also decode the full RAW for edited export")
    args = parser.parse_args()
    failures = 0
    for original in args.samples:
        if original.suffix.lower() not in media.RAW:
            print(f"{original.name}: extension outside the RAW support list")
            failures += 1
            continue
        try:
            preview, metadata = media.load(media.Source(original), 1500)
            if args.render:
                develop.load_original(original)
            print(f"{original.name}: {metadata.camera_model or 'unknown camera'} · {preview.width}x{preview.height} preview"
                  + (" · full decode passed" if args.render else ""))
        except (OSError, ValueError, RuntimeError) as exc:
            failures += 1
            print(f"{original.name}: {exc}")
    raise SystemExit(int(bool(failures)))


if __name__ == "__main__":
    main()
