import json
from pathlib import Path

from cull.ingest import ingest


def test_later_card_import_retains_earlier_verification(tmp_path):
    first_card, later_card = tmp_path / "first-card", tmp_path / "later-card"
    first_card.mkdir()
    later_card.mkdir()
    (first_card / "first.jpg").write_bytes(b"first photo")
    (later_card / "later.jpg").write_bytes(b"later photo")
    event, backup = tmp_path / "event", tmp_path / "backup"

    assert ingest(first_card, event, backup, "Day 1").copied == 1
    assert ingest(later_card, event, backup, "Day 1").copied == 1
    repeated = ingest(later_card, event, backup, "Day 1")
    assert (repeated.copied, repeated.skipped, repeated.failed) == (0, 1, [])

    for base in (event, backup):
        root = base / "Day 1"
        manifest = json.loads((root / "import-manifest.json").read_text(encoding="utf-8"))
        assert [entry["file"] for entry in manifest["files"]] == ["first.jpg", "later.jpg"]
        assert (root / "first.jpg").read_bytes() == b"first photo"


def test_manifest_failure_preserves_copy_report_and_backup_manifest(tmp_path, monkeypatch):
    card, event, backup = tmp_path / "card", tmp_path / "event", tmp_path / "backup"
    card.mkdir()
    (card / "frame.jpg").write_bytes(b"photo")
    event_manifest = event / "Day 1" / "import-manifest.json"
    replace = Path.replace

    def fail_event_manifest(self, target):
        if target == event_manifest:
            raise OSError("simulated full drive")
        return replace(self, target)

    monkeypatch.setattr(Path, "replace", fail_event_manifest)
    report = ingest(card, event, backup, "Day 1")

    assert (report.copied, report.skipped, report.bytes) == (1, 0, 5)
    assert len(report.failed) == 1 and "simulated full drive" in report.failed[0]
    assert (event / "Day 1" / "frame.jpg").read_bytes() == b"photo"
    assert (backup / "Day 1" / "import-manifest.json").is_file()
    assert not list(event.rglob("*.partial"))
