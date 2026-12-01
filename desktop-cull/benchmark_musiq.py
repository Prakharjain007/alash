"""Rank labelled photos locally with Google MUSIQ AVA v1.

Use a locally extracted, trusted SavedModel from the official model card:
https://www.kaggle.com/models/google/musiq/TensorFlow2/ava/1
The published serving_default takes scalar JPEG/PNG bytes and scores 1–10.
TensorFlow is optional and only imported for this standalone benchmark.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import time
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps

from evaluate_accuracy import evaluate

MODEL_SOURCE = "https://www.kaggle.com/models/google/musiq/TensorFlow2/ava/1"
COLUMNS = {"path", "group", "preferred", "essential"}


def read_labels(event: Path, labels_file: Path) -> list[dict[str, str]]:
    with labels_file.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not COLUMNS.issubset(reader.fieldnames or []):
            raise ValueError("Expected path, group, preferred and essential columns.")
        labels = list(reader)

    seen: set[Path] = set()
    if not labels:
        raise ValueError("At least one labelled frame is required.")
    for row in labels:
        value = row.get("path")
        if (not value or not row.get("group") or any(row.get(k) not in {"0", "1"}
                                                   for k in ("preferred", "essential"))):
            raise ValueError("Use event-relative paths, nonempty groups and 0 or 1 labels.")
        relative = Path(value)
        full_path = (event / relative).resolve()
        if relative.is_absolute() or not full_path.is_relative_to(event) or full_path in seen:
            raise ValueError("Paths must be unique and resolve inside the event folder.")
        seen.add(full_path)
    return labels


def image_bytes(path: Path, max_edge: int | None) -> bytes:
    with Image.open(path) as image:
        if (image.format in {"JPEG", "PNG"} and image.mode == "RGB"
                and image.getexif().get(274, 1) == 1
                and (max_edge is None or max(image.size) <= max_edge)):
            return path.read_bytes()
        oriented = ImageOps.exif_transpose(image)
        if max_edge is not None:
            oriented.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
        with io.BytesIO() as output:
            oriented.convert("RGB").save(output, format="JPEG", quality=95)
            return output.getvalue()


def load_predictor(model: Path):
    if not (model / "saved_model.pb").is_file():
        raise ValueError("Provide the locally extracted MUSIQ AVA SavedModel directory.")
    try:
        import tensorflow as tf
    except ImportError as exc:
        raise ValueError("Install TensorFlow in a separate benchmark environment with Pillow.") from exc

    signature = tf.saved_model.load(str(model)).signatures.get("serving_default")
    if signature is None or len(signature.structured_outputs) != 1:
        raise ValueError("Expected the MUSIQ AVA serving_default signature with one score output.")
    positional, named = signature.structured_input_signature
    specs = tuple(positional) + tuple(named.values())
    if len(specs) != 1 or specs[0].dtype != tf.string or specs[0].shape.rank not in {0, None}:
        raise ValueError("Expected the MUSIQ AVA signature to accept scalar image bytes.")
    input_name = next(iter(named), None)

    def predict(encoded: bytes) -> float:
        image = tf.constant(encoded, dtype=tf.string)
        try:
            output = signature(**{input_name: image}) if input_name else signature(image)
        except tf.errors.InvalidArgumentError as exc:
            raise ValueError("The model could not score this image.") from exc
        score = float(next(iter(output.values())).numpy().item())
        if not math.isfinite(score) or not 1 <= score <= 10:
            raise RuntimeError("The model returned a value outside the MUSIQ AVA score range 1–10.")
        return score

    return predict


def benchmark(event: Path, labels: list[dict[str, str]], predict, max_edge: int | None) -> dict:
    started = time.perf_counter()
    predictions = {}
    failures = Counter()
    for row in labels:
        name = row["path"]
        try:
            path = (event / name).resolve()
            if not path.is_relative_to(event):
                raise ValueError("Photo path no longer resolves within the event folder.")
            score = predict(image_bytes(path, max_edge))
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            failures[type(exc).__name__] += 1
        else:
            predictions[name] = {"score": score}

    result = evaluate(labels, predictions)
    # AVA produces aesthetic scores. Ground-truth groups are only for rank evaluation.
    result.pop("essential_auto_suggested")
    return {
        "model": "Google MUSIQ AVA v1", "model_source": MODEL_SOURCE,
        "max_edge": max_edge, "elapsed_seconds": round(time.perf_counter() - started, 3),
        "failed_scores": dict(failures), **result,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("event", type=Path, help="Folder containing labelled photos")
    parser.add_argument("labels", type=Path, help="CSV in evaluate_accuracy.py format")
    parser.add_argument("--model", required=True, type=Path, help="Local MUSIQ AVA v1 SavedModel")
    parser.add_argument("--max-edge", type=int, help="Optional input downscale for memory-constrained runs")
    args = parser.parse_args()
    if args.max_edge is not None and args.max_edge < 1:
        parser.error("--max-edge must be positive.")
    event = args.event.resolve()
    if not event.is_dir():
        parser.error("The event folder does not exist.")
    try:
        labels = read_labels(event, args.labels)
        predict = load_predictor(args.model)
        result = benchmark(event, labels, predict, args.max_edge)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0 if result["scored"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
