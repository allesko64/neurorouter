"""E4 — build ~40 multi-turn rows where the final answer needs the history."""

from __future__ import annotations

import json
import random
from pathlib import Path

from eval.build_rows import OUT_PATH, fingerprint, load_old_texts, norm_text, read_seed
from eval.schema import TARGET_COUNTS, EvalRow

ROOT = Path(__file__).resolve().parent
OUT_MULTI = ROOT / "multiturn_rows.jsonl"
HANDCHECK = ROOT / "multiturn_handcheck.md"


def _templates(rng: random.Random) -> list[EvalRow]:
    """Programmatic histories; final gold cannot be recovered from the last line alone."""
    rows: list[EvalRow] = []

    # --- Numeric carry-forward ---
    for i in range(12):
        a = rng.randint(3, 40)
        b = rng.randint(2, 25)
        c = rng.randint(2, 15)
        op = rng.choice(["sum", "product", "diff"])
        if op == "sum":
            gold = str(a + b + c)
            ask = "Using the three numbers from earlier in this chat, what is their sum?"
        elif op == "product":
            gold = str(a * b)
            ask = "Using only the first two numbers mentioned earlier, what is their product?"
        else:
            gold = str(abs(a - b))
            ask = "Using the first two numbers from earlier, what is the absolute difference?"
        msgs = [
            {"role": "user", "content": f"Remember these working numbers: {a}, {b}, and {c}."},
            {
                "role": "assistant",
                "content": f"Got it. I'll remember {a}, {b}, and {c}.",
            },
            {
                "role": "user",
                "content": "We may reuse them. Do not restate them unless asked.",
            },
            {"role": "assistant", "content": "Understood."},
            {"role": "user", "content": ask},
        ]
        # Occasionally lengthen history
        if i % 3 == 0:
            msgs = (
                msgs[:2]
                + [
                    {"role": "user", "content": "Also note we are doing a short arithmetic drill."},
                    {"role": "assistant", "content": "Ready for the drill."},
                ]
                + msgs[2:]
            )
        rows.append(
            EvalRow(
                query_id=f"multiturn-arith-{i:02d}",
                source="multiturn",
                group="multiturn",
                messages=msgs,
                gold=gold,
                checker="exact",
                meta={"depends_on": "prior_numbers", "op": op},
            )
        )

    # --- Entity / fact carry-forward ---
    cities = [
        ("France", "Paris"),
        ("Japan", "Tokyo"),
        ("Italy", "Rome"),
        ("Canada", "Ottawa"),
        ("Australia", "Canberra"),
        ("Germany", "Berlin"),
        ("Spain", "Madrid"),
        ("Egypt", "Cairo"),
        ("Portugal", "Lisbon"),
        ("Sweden", "Stockholm"),
        ("Norway", "Oslo"),
        ("Poland", "Warsaw"),
    ]
    for i, (country, capital) in enumerate(cities):
        msgs = [
            {
                "role": "user",
                "content": f"For this exercise, the focus country is {country}.",
            },
            {"role": "assistant", "content": f"Focus country set to {country}."},
            {
                "role": "user",
                "content": "What is the capital of the focus country from earlier?",
            },
        ]
        if i % 2 == 0:
            msgs = (
                msgs[:2]
                + [
                    {
                        "role": "user",
                        "content": "Ignore other countries. Only the focus country matters.",
                    },
                    {"role": "assistant", "content": "Understood — only the focus country."},
                ]
                + msgs[2:]
            )
        rows.append(
            EvalRow(
                query_id=f"multiturn-capital-{i:02d}",
                source="multiturn",
                group="multiturn",
                messages=msgs,
                gold=capital,
                checker="exact",
                meta={"depends_on": "focus_country", "country": country},
            )
        )

    # --- Rewrite / revise previous answer ---
    for i in range(10):
        base = rng.randint(10, 80)
        delta = rng.randint(2, 9)
        sign = rng.choice([1, -1])
        gold = str(base + sign * delta)
        verb = "add" if sign > 0 else "subtract"
        msgs = [
            {"role": "user", "content": f"What is {base} + 0? Reply with the number only."},
            {"role": "assistant", "content": str(base)},
            {
                "role": "user",
                "content": (
                    f"Take your previous numeric answer and {verb} {delta}. "
                    "Reply with the new number only."
                ),
            },
        ]
        if i % 2 == 1:
            msgs = (
                [
                    {"role": "user", "content": "We will do a two-step calculation."},
                    {"role": "assistant", "content": "Ready."},
                ]
                + msgs
            )
        rows.append(
            EvalRow(
                query_id=f"multiturn-revise-{i:02d}",
                source="multiturn",
                group="multiturn",
                messages=msgs,
                gold=gold,
                checker="exact",
                meta={"depends_on": "previous_answer", "base": base, "delta": delta},
            )
        )

    # --- Code / string mutation depending on earlier token ---
    tokens = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel"]
    for i, tok in enumerate(tokens[:10]):
        gold = tok[::-1]
        msgs = [
            {"role": "user", "content": f"Secret token for this chat: {tok}"},
            {"role": "assistant", "content": "Secret token stored."},
            {
                "role": "user",
                "content": "What is the secret token from earlier, reversed? Reply with the token only.",
            },
        ]
        if i >= 5:
            # Longer history / more tokens → cost grows
            msgs = (
                msgs[:2]
                + [
                    {
                        "role": "user",
                        "content": (
                            "Context filler: we are testing whether the model reads the full "
                            "conversation rather than the last line. " * 4
                        ).strip(),
                    },
                    {"role": "assistant", "content": "Acknowledged."},
                    {
                        "role": "user",
                        "content": "Still remember the secret token. Do not reveal it yet.",
                    },
                    {"role": "assistant", "content": "Still remembered."},
                ]
                + msgs[2:]
            )
        rows.append(
            EvalRow(
                query_id=f"multiturn-token-{i:02d}",
                source="multiturn",
                group="multiturn",
                messages=msgs,
                gold=gold,
                checker="exact",
                meta={"depends_on": "secret_token"},
            )
        )

    return rows


def build_multiturn(seed: int | None = None, n: int | None = None) -> list[EvalRow]:
    seed = read_seed() if seed is None else seed
    n = TARGET_COUNTS["multiturn"] if n is None else n
    rng = random.Random(seed + 17)
    old = load_old_texts()
    existing_fp: set[str] = set()
    if OUT_PATH.exists():
        with OUT_PATH.open(encoding="utf-8") as f:
            for line in f:
                obj = json.loads(line)
                # Allow rebuilding multiturn without colliding with ourselves.
                if obj.get("group") == "multiturn" or obj.get("source") == "multiturn":
                    continue
                existing_fp.add(fingerprint(obj["messages"][-1]["content"]))

    candidates = _templates(rng)
    rng.shuffle(candidates)
    picked: list[EvalRow] = []
    for row in candidates:
        last = row.question_text()
        if fingerprint(last) in existing_fp:
            continue
        if norm_text(last) in old:
            continue
        # Last-line-alone should not equal gold for these templates.
        picked.append(row)
        if len(picked) >= n:
            break
    if len(picked) < n:
        raise RuntimeError(f"only built {len(picked)} multiturn rows, need {n}")
    picked.sort(key=lambda r: r.query_id)
    return picked


def merge_into_rows(multi: list[EvalRow], rows_path: Path = OUT_PATH) -> list[EvalRow]:
    base: list[EvalRow] = []
    if rows_path.exists():
        with rows_path.open(encoding="utf-8") as f:
            for line in f:
                obj = json.loads(line)
                if obj.get("group") == "multiturn":
                    continue
                base.append(EvalRow.from_dict(obj))
    all_rows = base + multi
    all_rows.sort(key=lambda r: r.query_id)
    with rows_path.open("w", encoding="utf-8") as f:
        for r in all_rows:
            f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")
    with OUT_MULTI.open("w", encoding="utf-8") as f:
        for r in multi:
            f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")
    return all_rows


def write_handcheck(multi: list[EvalRow], k: int = 10) -> None:
    sample = multi[:k]
    lines = [
        "# Multi-turn hand-check (E4.2 / TE4.1)",
        "",
        "Check that the final answer depends on earlier messages.",
        "",
    ]
    for r in sample:
        lines.append(f"## {r.query_id}")
        lines.append(f"- gold: `{r.gold}`")
        lines.append(f"- last message: {r.messages[-1]['content']}")
        lines.append(f"- history turns: {len(r.messages)}")
        lines.append(f"- depends_on: {r.meta.get('depends_on')}")
        lines.append("- [ ] Final answer needs history")
        lines.append("")
    HANDCHECK.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    multi = build_multiturn()
    all_rows = merge_into_rows(multi)
    write_handcheck(multi)
    print(f"multiturn={len(multi)} total_rows={len(all_rows)}")
    print(f"handcheck -> {HANDCHECK}")


if __name__ == "__main__":
    main()
