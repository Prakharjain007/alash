"""Aggregate provider token usage without persisting a second copy of the conversation."""

import argparse
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument(
        "--rates", type=Path, help="JSON provider/model keys with input and output USD per million tokens"
    )
    args = parser.parse_args()
    rates = json.loads(args.rates.read_text(encoding="utf-8")) if args.rates else {}
    usage = defaultdict(lambda: [0, 0, 0])
    with args.log.open(encoding="utf-8-sig") as stream:
        for line in stream:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if (
                not isinstance(row, dict)
                or row.get("event") != "assistant_server_timing"
                or not row.get("model_calls")
            ):
                continue
            if not all(row.get(key) for key in ("studio_id", "conversation_id", "provider", "model")):
                continue
            model = f"{row['provider']}/{row['model']}"
            for conversation in ("*", row["conversation_id"]):
                totals = usage[row["studio_id"], conversation, model]
                for index, key in enumerate(("model_calls", "input_tokens", "output_tokens")):
                    totals[index] += row.get(key, 0)
    print("studio conversation model calls input_tokens output_tokens estimated_usd")
    for (studio, conversation, model), (calls, incoming, outgoing) in sorted(usage.items()):
        rate = rates.get(model)
        cost = (
            None
            if rate is None
            else (incoming * Decimal(str(rate["input"])) + outgoing * Decimal(str(rate["output"])))
            / 1_000_000
        )
        print(
            studio,
            conversation,
            model,
            calls,
            incoming,
            outgoing,
            f"{cost:.6f}" if cost is not None else "unpriced",
        )


if __name__ == "__main__":
    main()
