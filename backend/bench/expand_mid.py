from __future__ import annotations

import json
import random
from pathlib import Path

from bench.dataset import load_queries
from bench.mid_items import build_mid
from bench.schema import QueryRow

DATA_DIR = Path(__file__).resolve().parent / "datasets"
SEED = 26


def write_jsonl(path: Path, rows: list[QueryRow]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")


def main() -> None:
    core_all = load_queries(DATA_DIR / "all.jsonl")

    core_all = [r for r in core_all if r.group != "mid"]
    assert len(core_all) == 250, len(core_all)

    train = [r for r in load_queries(DATA_DIR / "train.jsonl") if r.group != "mid"]
    final = [r for r in load_queries(DATA_DIR / "final.jsonl") if r.group != "mid"]
    assert len(train) == 50 and len(final) == 200

    mid = build_mid()
    ids = {r.id for r in core_all}
    texts = {r.text.strip().lower() for r in core_all}
    for r in mid:
        if r.id in ids:
            raise RuntimeError(f"id clash {r.id}")
        if r.text.strip().lower() in texts:
            raise RuntimeError(f"text clash {r.id}")

    rng = random.Random(SEED)
    mid_shuffled = list(mid)
    rng.shuffle(mid_shuffled)
    mid_train = mid_shuffled[:20]
    mid_final = mid_shuffled[20:]

    new_all = core_all + mid
    new_train = train + mid_train
    new_final = final + mid_final

    write_jsonl(DATA_DIR / "all.jsonl", new_all)
    write_jsonl(DATA_DIR / "train.jsonl", new_train)
    write_jsonl(DATA_DIR / "final.jsonl", new_final)
    write_jsonl(DATA_DIR / "mid.jsonl", mid)

    print(f"all={len(new_all)} train={len(new_train)} final={len(new_final)} mid={len(mid)}")
    print(f"mid train ids: {len(mid_train)} mid final ids: {len(mid_final)}")


if __name__ == "__main__":
    main()
