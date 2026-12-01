"""Synthetic benchmark. This measures the pipeline, with no real photo data."""
import argparse
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image

from engine import scan


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=250)
    n = parser.parse_args().count
    if n < 1:
        parser.error("--count must be positive")
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        rng = np.random.default_rng(42)
        for i in range(min(n, 20)):
            image = rng.integers(0, 256, (1000, 1500, 3), np.uint8)
            Image.fromarray(image).save(folder / f"{i}.jpg", quality=85)
        for i in range(20, n):
            (folder / f"{i}.jpg").write_bytes((folder / f"{i % 20}.jpg").read_bytes())
        start = time.perf_counter()
        photos, errors = scan(folder, lambda *_: None, lambda: False)
        elapsed = time.perf_counter() - start
        print(f"{len(photos)} scored, {len(errors)} errors, {elapsed:.2f} s, {len(photos)/elapsed:.1f} photos/s")


if __name__ == "__main__":
    main()
