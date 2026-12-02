"""Sample eval rows into eval/rows.jsonl (E2).

Usage (from repo root):
  PYTHONPATH=. python -m eval.build_rows
"""

from __future__ import annotations

import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from eval.loaders import load_aime, load_bbh, load_humaneval, load_simpleqa
from eval.schema import MAX_PROMPT_CHARS, TARGET_COUNTS, EvalRow, prompt_len

ROOT = Path(__file__).resolve().parent
SEED_PATH = ROOT / "seed.txt"
OUT_PATH = ROOT / "rows.jsonl"
OLD_DATASETS = ROOT.parent / "backend" / "bench" / "datasets"

_WS = re.compile(r"\s+")
_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)


def read_seed() -> int:
    return int(SEED_PATH.read_text(encoding="utf-8").strip())


def norm_text(text: str) -> str:
    t = text.strip().lower()
    t = _PUNCT.sub(" ", t)
    t = _WS.sub(" ", t).strip()
    return t


def fingerprint(text: str) -> str:
    return hashlib.sha1(norm_text(text).encode("utf-8")).hexdigest()


def load_old_texts() -> set[str]:
    exact: set[str] = set()
    if not OLD_DATASETS.exists():
        return exact
    for path in OLD_DATASETS.glob("*.jsonl"):
        if path.name.startswith("_"):
            continue
        with path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                text = str(obj.get("text") or "")
                if not text:
                    continue
                exact.add(norm_text(text))
                # Also index first 12 tokens for near-copy detection.
                toks = norm_text(text).split()
                if len(toks) >= 8:
                    exact.add(" ".join(toks[:12]))
    return exact


def too_similar_to_old(text: str, old_exact: set[str]) -> bool:
    n = norm_text(text)
    if n in old_exact:
        return True
    toks = n.split()
    if len(toks) >= 8 and " ".join(toks[:12]) in old_exact:
        return True
    return False


def filter_candidates(
    rows: list[EvalRow],
    *,
    old_exact: set[str],
) -> list[EvalRow]:
    kept: list[EvalRow] = []
    seen_fp: set[str] = set()
    for row in rows:
        if prompt_len(row) > MAX_PROMPT_CHARS:
            continue
        if row.gold is None or row.gold == "" or row.gold == {}:
            continue
        q = row.question_text()
        fp = fingerprint(q)
        if fp in seen_fp:
            continue
        if too_similar_to_old(q, old_exact):
            continue
        seen_fp.add(fp)
        kept.append(row)
    return kept


def sample_group(
    rows: list[EvalRow],
    n: int,
    rng: random.Random,
) -> list[EvalRow]:
    if len(rows) < n:
        raise RuntimeError(f"need {n} rows, only {len(rows)} after filtering")
    # Stratify BBH by task when possible.
    by_key: dict[str, list[EvalRow]] = defaultdict(list)
    for r in rows:
        key = str((r.meta or {}).get("bbh_task") or r.source)
        by_key[key].append(r)
    for key in by_key:
        rng.shuffle(by_key[key])

    keys = sorted(by_key)
    picked: list[EvalRow] = []
    # Round-robin so each BBH task / source appears.
    while len(picked) < n:
        progressed = False
        for key in keys:
            if len(picked) >= n:
                break
            if by_key[key]:
                picked.append(by_key[key].pop())
                progressed = True
        if not progressed:
            break
    if len(picked) < n:
        raise RuntimeError(f"undersampled: got {len(picked)} < {n}")
    rng.shuffle(picked)
    return picked[:n]


def build(seed: int | None = None) -> list[EvalRow]:
    seed = read_seed() if seed is None else seed
    rng = random.Random(seed)
    old_exact = load_old_texts()

    pools = {
        "logic": filter_candidates(load_bbh(), old_exact=old_exact),
        "maths": filter_candidates(load_aime(), old_exact=old_exact),
        "code": filter_candidates(load_humaneval(), old_exact=old_exact),
        "facts": filter_candidates(load_simpleqa(), old_exact=old_exact),
    }

    selected: list[EvalRow] = []
    for group, target in TARGET_COUNTS.items():
        if group == "multiturn":
            continue  # E4
        selected.extend(sample_group(pools[group], target, rng))

    selected.sort(key=lambda r: r.query_id)
    return selected


def write_rows(rows: list[EvalRow], path: Path = OUT_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row.to_dict(), ensure_ascii=False) + "\n")
    return path


def main() -> None:
    seed = read_seed()
    rows = build(seed)
    path = write_rows(rows)
    counts = Counter(r.group for r in rows)
    print(f"seed={seed}")
    print(f"wrote {len(rows)} rows -> {path}")
    print(dict(counts))
    print("note: multiturn rows added in E4")


if __name__ == "__main__":
    main()
