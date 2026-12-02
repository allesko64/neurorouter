from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from bench.baselines import baselines_from_recorded, save_baselines
from bench.dataset import load_queries
from bench.oracle import print_oracle_stats, build_oracle
from bench.record import record_tiers, recorded_path, load_recorded
from bench.runner import run_benchmark
from bench.strategies import always_large, always_small

ALL_PATH = Path(__file__).resolve().parent / "datasets" / "all.jsonl"


def _load(limit: int | None, group: str | None = None):
    rows = load_queries(ALL_PATH)
    if group:
        rows = [r for r in rows if r.group == group]
    if limit is not None:
        rows = rows[:limit]
    return rows


async def cmd_record(args: argparse.Namespace) -> None:
    rows = _load(args.limit, args.group)
    out = recorded_path(args.out)
    tiers = tuple(args.tiers) if args.tiers else ("small", "medium", "large")
    print(f"Recording {len(rows)} queries × {len(tiers)} tiers {tiers} → {out}")
    if args.group:
        print(f"(filter group={args.group})")
    print("(resume-safe; cache on; concurrency=1)")
    path = await record_tiers(
        rows,
        path=out,
        tiers=tiers,
        concurrency=args.concurrency,
        use_cache=not args.no_cache,
    )
    recs = load_recorded(path)
    print(f"Done. {len(recs)} records in {path}")


async def cmd_smoke(args: argparse.Namespace) -> None:
    rows = _load(args.limit or 10, args.group)
    print(f"Smoke always-small / always-large on {len(rows)} rows")
    s_sum, _ = await run_benchmark(
        "always_small", always_small, rows, concurrency=1
    )
    l_sum, _ = await run_benchmark(
        "always_large", always_large, rows, concurrency=1
    )
    print(json.dumps({"always_small": s_sum.to_dict(), "always_large": l_sum.to_dict()}, indent=2))


def cmd_baselines(args: argparse.Namespace) -> None:
    rows = _load(args.limit, args.group)
    path = recorded_path(args.out)
    payload = baselines_from_recorded(rows, recorded_path=path)
    out = save_baselines(payload)
    print(json.dumps(payload, indent=2))
    print(f"\nSaved {out}")
    oracle = build_oracle(rows, load_recorded(path))
    print_oracle_stats(oracle)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="bench.run_phase3")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("record", help="Record small/medium/large for each query")
    r.add_argument("--limit", type=int, default=None)
    r.add_argument("--group", default=None, help="Only this group (e.g. mid)")
    r.add_argument(
        "--tiers",
        nargs="+",
        default=None,
        help="Subset of tiers to record (default: small medium large)",
    )
    r.add_argument("--out", default="tiers.jsonl")
    r.add_argument("--concurrency", type=int, default=1)
    r.add_argument("--no-cache", action="store_true")

    s = sub.add_parser("smoke", help="Live always-small/large on N rows")
    s.add_argument("--limit", type=int, default=10)
    s.add_argument("--group", default=None)

    b = sub.add_parser("baselines", help="Compute baselines.json from recordings")
    b.add_argument("--limit", type=int, default=None)
    b.add_argument("--group", default=None)
    b.add_argument("--out", default="tiers.jsonl")

    args = p.parse_args(argv)
    if args.cmd == "record":
        asyncio.run(cmd_record(args))
    elif args.cmd == "smoke":
        asyncio.run(cmd_smoke(args))
    elif args.cmd == "baselines":
        cmd_baselines(args)
    else:
        p.error(f"unknown cmd {args.cmd}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
