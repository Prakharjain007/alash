"""Summarize assistant latency from Slate JSON logs.

Usage: uv run python scripts/assistant_latency.py path/to/api.jsonl
"""

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    measurements: dict[tuple[str, str, str, str], list[float]] = defaultdict(list)
    with args.log.open(encoding="utf-8-sig") as stream:
        for line in stream:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if not isinstance(record, dict):
                continue
            event = record.get("event")
            if event not in ("assistant_browser_timing", "assistant_server_timing"):
                continue
            for field in ("duration_ms", "first_token_ms", "sql_ms", "inference_ms", "queue_ms"):
                value = record.get(field)
                if isinstance(value, (int, float)) and math.isfinite(value):
                    key = (event, record.get("route", "unknown"), record.get("result", "ok"), field)
                    measurements[key].append(value)
    if not measurements:
        parser.exit(1, "No assistant timing events found. Use the API's JSON logs.\n")
    print("event route result metric count p50_ms p95_ms p99_ms")
    for (event, route, result, field), samples in sorted(measurements.items()):
        samples.sort()
        count = len(samples)
        p95 = samples[math.ceil(count * 0.95) - 1]
        p99 = samples[math.ceil(count * 0.99) - 1]
        print(
            f"{event} {route} {result} {field} {count} {statistics.median(samples):.1f} {p95:.1f} {p99:.1f}"
        )


if __name__ == "__main__":
    main()
