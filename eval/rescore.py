"""E7.4 — re-score saved answers with the current scorers (no API calls)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from eval.schema import EvalRow
from eval.scoring import score

ROOT = Path(__file__).resolve().parent
ROWS = ROOT / "rows.jsonl"
RECORDED = ROOT.parent / "backend" / "bench" / "recorded"


def load_rows() -> dict[str, EvalRow]:
    out: dict[str, EvalRow] = {}
    with ROWS.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = EvalRow.from_dict(json.loads(line))
            out[row.query_id] = row
    return out


def rescore_file(path: Path, rows: dict[str, EvalRow]) -> tuple[int, int]:
    records = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    changed = 0
    for rec in records:
        row = rows.get(rec["query_id"])
        if row is None:
            continue
        if rec.get("error"):
            new_score = 0.0
        else:
            new_score = float(score(row, rec.get("answer") or ""))
        if float(rec.get("score") or 0.0) != new_score:
            changed += 1
        rec["score"] = new_score
    bak = path.with_suffix(path.suffix + ".pre_e7bak")
    if not bak.exists():
        bak.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    with path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return changed, len(records)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument(
        "--files",
        nargs="*",
        default=["eval_tiers.jsonl", "eval_extras.jsonl"],
    )
    args = p.parse_args()
    rows = load_rows()
    for name in args.files:
        path = RECORDED / name
        changed, n = rescore_file(path, rows)
        print(f"{path.name}: rescored {n}, changed {changed}")


if __name__ == "__main__":
    main()
