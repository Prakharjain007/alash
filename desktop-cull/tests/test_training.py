"""The training tool on generated events (no real photos)."""

from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

from PIL import ImageFilter

from cull import scoring
from tests.test_engine import save, scene

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import train_taste  # noqa: E402


def make_event(root: Path, scenes: int = 10) -> tuple[Path, Path]:
    """Bursts of three; the photographer delivered the sharp frame of each (one renamed, as edits are)."""
    orig, done = root / "all", root / "delivered"
    t0 = datetime(2026, 12, 5, 10, 0, 0)
    for s in range(scenes):
        base = scene(100 + s)
        for k in range(3):
            frame = base.rotate(k * 0.3)
            if k != 1:
                frame = frame.filter(ImageFilter.GaussianBlur(2 + k))
            save(frame, orig / f"IMG_{s}{k}.jpg", t0 + timedelta(minutes=s * 3, seconds=k), "Body A", "111")
        target = done / (f"IMG_{s}1.jpg" if s else "Couple_final.jpg")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(orig / f"IMG_{s}1.jpg", target)
    return orig, done


def test_paired_measures_and_installs_head(tmp_path: Path, monkeypatch) -> None:
    orig, done = make_event(tmp_path / "W01")
    monkeypatch.setattr(train_taste, "MIN_DELIVERED", 5)
    monkeypatch.setattr(scoring, "HEAD_FILE", tmp_path / "head.json")
    report = train_taste.cmd_paired([(orig, done)], tmp_path / "work", install=True)
    ev = report["events"]["E1"]
    assert ev["match"]["delivered_files"] == 10 and ev["match"]["unmatched"] == 0
    assert ev["match"]["by_name"] == 9 and ev["match"]["by_time"] + ev["match"]["by_picture"] == 1
    base = ev["baseline"]
    assert base["delivered"] == 10 and base["contested_bursts"] == 10
    assert base["best_frame_top1_pct"] == 100.0 and base["wrongly_rejected_pct"] == 0.0
    assert "head" in report and "cross_checked_baseline" in report["head"]
    if report["head"]["installed"]:
        head = json.loads((tmp_path / "head.json").read_text())
        assert head["features"] == scoring.FEATURES and 0 < head["blend"] <= 1
    # Nothing was written into the event folder.
    assert not (orig / ".studioslate-cull").exists()


def test_installed_head_changes_ranking(tmp_path: Path, monkeypatch) -> None:
    orig, _ = make_event(tmp_path / "W02", scenes=3)
    from cull.catalog import Catalog

    cat = train_taste.analyse(orig, "E1", tmp_path / "work")
    n = len(scoring.FEATURES)
    # The head can prefer soft frames in its scores. Quality flags still govern keeper priority.
    w = [0.0] * (2 * n)
    w[n + scoring.FEATURES.index("sharp")] = -5.0
    head = {"features": scoring.FEATURES, "w": w, "b": 0.0, "mu": [0.0] * (2 * n), "sd": [1.0] * (2 * n), "blend": 1.0}
    res = scoring.compute(cat, "balanced", head=head, use_taste=False)
    winners = [p for p, r in res.items() if r["rank"] == 0]
    sharp = {p for p, r in res.items() if Path(cat.q("SELECT rel FROM photos WHERE id=?", (p,))[0]["rel"]).stem.endswith("1")}
    assert set(winners) == sharp
    for winner in winners:
        alternatives = [row for row in res.values() if row["burst"] == res[winner]["burst"]
                        and "blurred" in row["buckets"]]
        assert alternatives and max(row["score"] for row in alternatives) > res[winner]["score"]
    assert isinstance(cat, Catalog)


def test_keepers_mode_reports_numbers_only(tmp_path: Path) -> None:
    root = tmp_path / "data"
    make_event(root / "Some Couple", scenes=2)
    report = train_taste.cmd_keepers(root, tmp_path / "work")
    assert list(report["events"]) == ["E1"]
    text = json.dumps(report)
    assert "Some Couple" not in text and "IMG_" not in text
    assert report["total"]["photos"] == 8  # 6 originals + 2 delivered copies
