from pathlib import Path
import io

from PIL import Image
import pytest

from benchmark_musiq import benchmark, image_bytes, read_labels


def test_converts_non_rgb_and_respects_max_edge(tmp_path: Path) -> None:
    path = tmp_path / "frame.tiff"
    Image.new("RGBA", (100, 40), (100, 30, 200, 120)).save(path)

    with Image.open(io.BytesIO(image_bytes(path, 50))) as output:
        assert output.format == "JPEG"
        assert output.mode == "RGB"
        assert output.size == (50, 20)


def test_reports_coverage_and_pairwise_ranking_without_photo_names(tmp_path: Path) -> None:
    first = tmp_path / "first.jpg"
    second = tmp_path / "second.jpg"
    Image.new("RGB", (20, 20), "white").save(first)
    Image.new("RGB", (20, 20), "black").save(second)
    annotations = tmp_path / "labels.csv"
    annotations.write_text(
        "path,group,preferred,essential\nfirst.jpg,one,1,1\nsecond.jpg,one,0,0\nmissing.jpg,two,1,0\n",
        encoding="utf-8",
    )

    def fake_model(encoded: bytes) -> float:
        with Image.open(io.BytesIO(encoded)) as image:
            return 8.0 if image.getpixel((0, 0))[0] > 100 else 2.0

    result = benchmark(tmp_path, read_labels(tmp_path, annotations), fake_model, None)
    assert result["scored"] == 2
    assert result["labelled"] == 3
    assert result["preferred_groups"] == 2
    assert result["top_rank_correct_groups"] == 1
    assert result["failed_scores"] == {"FileNotFoundError": 1}
    assert "essential_auto_suggested" not in result


def test_rejects_paths_outside_event(tmp_path: Path) -> None:
    annotations = tmp_path / "labels.csv"
    annotations.write_text(
        "path,group,preferred,essential\n../outside.jpg,one,1,1\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="resolve inside"):
        read_labels(tmp_path, annotations)
