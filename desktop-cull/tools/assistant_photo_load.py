"""Run real photo-quality work on generated frames during the assistant load test."""

import cv2
import numpy as np

from cull.quality import measure


def main() -> None:
    rng = np.random.default_rng(412)
    frame = rng.integers(0, 256, size=(1200, 1600), dtype=np.uint8)
    cv2.setNumThreads(2)
    print("running", flush=True)
    while True:
        measure(frame, [[400, 300, 180, 220]], (1600, 1200))
        frame = np.roll(frame, 1, axis=1)


if __name__ == "__main__":
    main()
