from __future__ import annotations

import json
from pathlib import Path

from app.models.config import get_config
from bench.dataset import load_queries
from bench.record import load_recorded, recorded_path
from bench.scoring import score_answer

DATA_DIR = Path(__file__).resolve().parent / "datasets"


def main() -> None:
    cfg = get_config(reload=True)
    rows_by_id = {r.id: r for r in load_queries(DATA_DIR / "all.jsonl")}
    path = recorded_path()
    recs = load_recorded(path)
    if not recs:
        raise SystemExit(f"no records at {path}")

    updated: list[dict] = []
    score_changes = 0
    cost_changes = 0
    missing_query = 0

    for rec in recs:
        qid = rec["query_id"]
        row = rows_by_id.get(qid)
        if row is None:
            missing_query += 1
            updated.append(rec)
            continue

        tier = rec["tier"]
        tier_cfg = cfg.get_tier(tier)
        tokens_in = int(rec.get("tokens_in") or 0)
        tokens_out = int(rec.get("tokens_out") or 0)
        new_cost = tier_cfg.cost_usd(tokens_in, tokens_out)
        if abs(float(rec.get("cost_usd") or 0.0) - new_cost) > 1e-12:
            cost_changes += 1

        answer = rec.get("answer") or ""
        if rec.get("error") and not answer:
            new_score = 0.0
        else:
            new_score = score_answer(row, answer)
        if abs(float(rec.get("score") or 0.0) - new_score) > 1e-12:
            score_changes += 1

        rec = dict(rec)
        rec["score"] = new_score
        rec["cost_usd"] = new_cost
        updated.append(rec)


    backup = path.with_suffix(".jsonl.bak")
    backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    with path.open("w", encoding="utf-8") as f:
        for rec in updated:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"records: {len(updated)}")
    print(f"score changes: {score_changes}")
    print(f"cost changes: {cost_changes}")
    print(f"missing query rows: {missing_query}")
    print(f"backup: {backup}")
    print(f"wrote: {path}")


if __name__ == "__main__":
    main()
