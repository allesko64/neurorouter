from __future__ import annotations

import argparse
import asyncio
import json

from app.confidence.bank import RecordedBank
from bench.dataset import load_split
from bench.record import recorded_path
from bench.replay import tune_threshold
from bench.synthetic_extras import build_synthetic_extras, write_extras


async def _main(split: str) -> None:
    extras = recorded_path("extras.jsonl")
    if not extras.exists():
        rows_all = load_split("train") + load_split("final")
        write_extras(build_synthetic_extras(rows_all), extras)
    rows = load_split(split)
    bank = RecordedBank.load(recorded_path("tiers.jsonl"), extras)
    result = await tune_threshold(rows, bank=bank)
    print(json.dumps(result, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Tune confidence threshold via replay")
    parser.add_argument("--split", default="train")
    args = parser.parse_args()
    asyncio.run(_main(args.split))


if __name__ == "__main__":
    main()
