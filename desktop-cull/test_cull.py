import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from engine import Photo, Scorer, group_bursts, scan
from export import export_picks


class CullingTests(unittest.TestCase):
    def test_burst_prefers_high_score_and_keeps_unrelated_frames(self):
        photos = [
            Photo(Path("a.jpg"), 0, 0, 3, 0, 0, 0),
            Photo(Path("b.jpg"), 1, 1, 5, 0, 0, 0),
            Photo(Path("c.jpg"), 1, 0xFFFFFFFFFFFFFFFF, 1, 0, 0, 0),
            Photo(Path("d.jpg"), 8, 0, 1, 0, 0, 0),
        ]
        result = group_bursts(photos)
        self.assertEqual([p.pick for p in result], [False, True, True, True])
        self.assertEqual([p.group for p in result], [1, 1, 2, 3])

    def test_scan_export_and_cancel(self):
        with tempfile.TemporaryDirectory() as name:
            base = Path(name)
            source = base / "source"
            source.mkdir()
            detail = np.random.default_rng(42).integers(0, 256, (512, 640), np.uint8)
            best = source / "sharp.jpg"
            Image.fromarray(detail).save(best)
            Image.fromarray(cv2.GaussianBlur(detail, (17, 17), 0)).save(source / "soft.jpg")
            (source / "broken.jpg").write_bytes(b"invalid")
            (source / "unreadable.nef").write_bytes(b"invalid")
            scorer = Scorer()
            self.assertGreater(scorer.analyze(best).focus, scorer.analyze(source / "soft.jpg").focus)
            photos, errors = scan(source, lambda *_: None, lambda: False)
            self.assertEqual(len(photos), 2)
            self.assertEqual(len(errors), 2)
            before = best.read_bytes()
            with self.assertRaises(ValueError):
                export_picks(photos, source, source / "nested")
            photos[0].pick = True
            companion = photos[0].path.with_suffix(".CR3")
            companion.write_bytes(b"camera original")
            output = base / "export"
            export_picks(photos, source, output)
            self.assertEqual((output / photos[0].path.name).read_bytes(), photos[0].path.read_bytes())
            self.assertEqual((output / companion.name).read_bytes(), b"camera original")
            self.assertEqual(best.read_bytes(), before)
            self.assertEqual(scan(source, lambda *_: None, lambda: True)[0], [])


if __name__ == "__main__":
    unittest.main()
