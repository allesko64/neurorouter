from __future__ import annotations

import argparse
import json
from pathlib import Path

from bench.record import recorded_path


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument(
        "--tiers",
        nargs="+",
        default=["small", "medium", "large"],
        help="Tier names to strip",
    )
    p.add_argument("--out", default="tiers.jsonl")
    args = p.parse_args()

    path = recorded_path(args.out)
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if rec.get("tier") not in args.tiers:
                rows.append(rec)

    bak = path.with_suffix(".jsonl.pre_rerecord.bak")
    bak.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    with path.open("w", encoding="utf-8") as f:
        for rec in rows:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"kept {len(rows)} rows; stripped tiers={args.tiers}")
    print(f"backup: {bak}")


if __name__ == "__main__":
    main()
