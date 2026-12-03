"""Train a custom difficulty classifier from CSV (Phase 16.6)."""

from __future__ import annotations

import csv
from pathlib import Path


def load_training_csv(path: Path) -> tuple[list[str], list[int]]:
    """CSV columns: prompt|text, and small_correct|label|hard.

    - small_correct: yes/true/1 → label 0 (easy); no/false/0 → label 1 (hard)
    - hard / label: 1 means hard
    """
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"empty CSV: {path}")
        fields = {name.lower(): name for name in reader.fieldnames}
        prompt_key = fields.get("prompt") or fields.get("text") or fields.get("query")
        if not prompt_key:
            raise ValueError("CSV needs a prompt/text column")

        label_mode = "hard"
        if "small_correct" in fields:
            label_key = fields["small_correct"]
            label_mode = "small_correct"
        elif "hard" in fields:
            label_key = fields["hard"]
        elif "label" in fields:
            label_key = fields["label"]
        else:
            raise ValueError(
                "CSV needs small_correct (yes/no) or hard/label (0/1) column"
            )

        texts: list[str] = []
        labels: list[int] = []
        for row in reader:
            text = (row.get(prompt_key) or "").strip()
            if not text:
                continue
            raw = row.get(label_key)
            token = (raw or "").strip().lower()
            if label_mode == "small_correct":
                if token in {"yes", "y", "true", "1", "correct"}:
                    hard = 0
                elif token in {"no", "n", "false", "0", "incorrect", "wrong"}:
                    hard = 1
                else:
                    raise ValueError(f"bad small_correct value: {raw!r}")
            else:
                if token in {"1", "true", "yes", "y", "hard"}:
                    hard = 1
                elif token in {"0", "false", "no", "n", "easy"}:
                    hard = 0
                else:
                    raise ValueError(f"bad hard/label value: {raw!r}")
            texts.append(text)
            labels.append(hard)

    if len(texts) < 8:
        raise ValueError(f"need at least 8 labeled rows, got {len(texts)}")
    return texts, labels


def train_from_csv(
    csv_path: Path,
    *,
    out_path: Path,
) -> dict:
    from neuroroute._compat import ensure_backend_on_path

    ensure_backend_on_path()
    from app.estimator.classifier import train_difficulty_classifier

    texts, labels = load_training_csv(csv_path)
    _model, report = train_difficulty_classifier(
        texts, labels, model_path=out_path
    )
    return {
        "n": report.n,
        "n_hard": report.n_hard,
        "holdout_acc": report.holdout_acc,
        "majority_acc": report.majority_acc,
        "path": report.path,
    }
