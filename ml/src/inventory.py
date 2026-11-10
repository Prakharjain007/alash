"""Count what is inside a photo archive WITHOUT opening any image or printing any name.

  python inventory.py "D:/Archive"

Prints only numbers: file types and sizes, folder depth, JPEG+RAW pairs, photos per event (events shown as E001...).
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

RAW = {".cr2", ".cr3", ".nef", ".nrw", ".arw", ".srf", ".dng", ".raf", ".orf", ".rw2", ".pef", ".srw", ".x3f", ".3fr"}
IMG = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif"}
VID = {".mp4", ".mov", ".avi", ".mts", ".m2ts", ".mkv"}

root = Path(sys.argv[1])
by_ext, size_ext = Counter(), Counter()
depth_of_photos = Counter()
per_top = defaultdict(lambda: Counter())
stems = defaultdict(set)
other = 0
for p in root.rglob("*"):
    if not p.is_file():
        continue
    ext = p.suffix.lower()
    kind = "raw" if ext in RAW else "img" if ext in IMG else "video" if ext in VID else None
    if kind is None:
        other += 1
        continue
    rel = p.relative_to(root).parts
    by_ext[ext] += 1
    size_ext[ext] += p.stat().st_size
    if kind != "video":
        depth_of_photos[len(rel) - 1] += 1
        top = rel[0] if len(rel) > 1 else "(root)"
        per_top[top][kind] += 1
        stems[(str(p.parent), p.stem.lower())].add(kind)

gb = lambda b: b / 1e9
total = sum(size_ext.values())
print(f"Total media: {sum(by_ext.values()):,} files, {gb(total):.1f} GB  (other files: {other:,})\n")
print("By type:")
for ext, n in by_ext.most_common():
    print(f"  {ext:6s} {n:8,} files  {gb(size_ext[ext]):8.1f} GB")
pairs = sum(1 for k in stems.values() if {"raw", "img"} <= k)
raw_only = sum(1 for k in stems.values() if k == {"raw"})
print(f"\nSame shot as JPEG+RAW: {pairs:,}   RAW only: {raw_only:,}")
print("\nFolder depth of photos below the given folder (0 = directly inside):")
for d, n in sorted(depth_of_photos.items()):
    print(f"  depth {d}: {n:,} photos")
print(f"\nTop-level folders: {len(per_top)}  (shown anonymised, largest first)")
for i, (top, c) in enumerate(sorted(per_top.items(), key=lambda kv: -sum(kv[1].values())), 1):
    print(f"  E{i:03d}: jpeg/png {c['img']:7,}   raw {c['raw']:7,}")
