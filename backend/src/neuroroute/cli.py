"""CLI: neuroroute init | serve | bench | train (Phase 16.4–16.6)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from importlib import resources
from pathlib import Path


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="neuroroute",
        description="NeuroRoute — route each request to the right model tier.",
    )
    sub = parser.add_subparsers(dest="command")

    init = sub.add_parser("init", help="Write a starter neuroroute.yaml")
    init.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing neuroroute.yaml",
    )
    init.add_argument(
        "--path",
        default="neuroroute.yaml",
        help="Output path (default: ./neuroroute.yaml)",
    )

    serve = sub.add_parser(
        "serve",
        help="Run OpenAI-compatible server (POST /v1/chat/completions)",
    )
    serve.add_argument(
        "--config",
        "-c",
        default="neuroroute.yaml",
        help="Path to neuroroute.yaml",
    )
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8080)
    serve.add_argument("--reload", action="store_true")

    bench = sub.add_parser("bench", help="Run prompts from a CSV test set")
    bench.add_argument("csv", help="CSV with a prompt/text column")
    bench.add_argument(
        "--config",
        "-c",
        default="neuroroute.yaml",
        help="Path to neuroroute.yaml",
    )
    bench.add_argument(
        "--out",
        "-o",
        default="bench_results.jsonl",
        help="JSONL output path",
    )
    bench.add_argument("--budget", type=float, default=None)
    bench.add_argument("--limit", type=int, default=None)

    train = sub.add_parser(
        "train",
        help="Retrain difficulty classifier from labeled CSV",
    )
    train.add_argument(
        "csv",
        help="CSV with prompt + small_correct (yes/no) or hard (0/1)",
    )
    train.add_argument(
        "--out",
        default="artifacts/difficulty_clf.joblib",
        help="Output classifier path",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "init":
        return _cmd_init(args)
    if args.command == "serve":
        return _cmd_serve(args)
    if args.command == "bench":
        return _cmd_bench(args)
    if args.command == "train":
        return _cmd_train(args)

    parser.error(f"unknown command: {args.command}")
    return 2


def _cmd_init(args: argparse.Namespace) -> int:
    dest = Path(args.path).expanduser()
    if dest.exists() and not args.force:
        print(f"already exists: {dest} (use --force to overwrite)", file=sys.stderr)
        return 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        template = resources.files("neuroroute").joinpath(
            "templates/neuroroute.yaml"
        )
        data = template.read_text(encoding="utf-8")
    except Exception:
        # Fallback when package data is missing
        fallback = (
            Path(__file__).resolve().parent / "templates" / "neuroroute.yaml"
        )
        data = fallback.read_text(encoding="utf-8")
    dest.write_text(data, encoding="utf-8")
    print(f"wrote {dest.resolve()}")
    print("Next: set API keys in the env vars named by api_key_env, then:")
    print(f"  neuroroute serve --config {dest}")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    config_path = Path(args.config).expanduser()
    if not config_path.exists():
        print(f"config not found: {config_path}", file=sys.stderr)
        print("hint: run `neuroroute init` first", file=sys.stderr)
        return 1

    try:
        import uvicorn
    except ImportError:
        print(
            "Missing server deps. Install with: pip install 'neuroroute[server]'",
            file=sys.stderr,
        )
        return 1

    from neuroroute.openai_server import create_openai_app
    from neuroroute.router import NeuroRoute

    router = NeuroRoute.from_config(config_path)
    app = create_openai_app(router=router)

    print(
        f"NeuroRoute OpenAI server on http://{args.host}:{args.port}\n"
        f"  POST /v1/chat/completions  model=neuroroute|neuroroute-budget-0.3\n"
        f"  POST /feedback             request_id + rating good|bad\n"
        f"  config: {config_path.resolve()}"
    )
    uvicorn.run(app, host=args.host, port=int(args.port), reload=bool(args.reload))
    return 0


def _cmd_bench(args: argparse.Namespace) -> int:
    from neuroroute.bench import run_bench_async, write_jsonl
    from neuroroute.router import NeuroRoute

    config_path = Path(args.config).expanduser()
    csv_path = Path(args.csv).expanduser()
    out_path = Path(args.out).expanduser()
    if not config_path.exists():
        print(f"config not found: {config_path}", file=sys.stderr)
        return 1
    if not csv_path.exists():
        print(f"csv not found: {csv_path}", file=sys.stderr)
        return 1

    router = NeuroRoute.from_config(config_path)
    rows = asyncio.run(
        run_bench_async(
            router,
            csv_path,
            budget=args.budget,
            limit=args.limit,
        )
    )
    write_jsonl(out_path, rows)
    mean_cost = sum(r["cost"] for r in rows) / max(len(rows), 1)
    print(json.dumps({"n": len(rows), "mean_cost": mean_cost, "out": str(out_path)}))
    return 0


def _cmd_train(args: argparse.Namespace) -> int:
    from neuroroute.train_cli import train_from_csv

    csv_path = Path(args.csv).expanduser()
    out_path = Path(args.out).expanduser()
    if not csv_path.exists():
        print(f"csv not found: {csv_path}", file=sys.stderr)
        return 1
    try:
        report = train_from_csv(csv_path, out_path=out_path)
    except Exception as exc:
        print(f"train failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    print(
        f"Load it via classifier_path: {out_path} in neuroroute.yaml",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
