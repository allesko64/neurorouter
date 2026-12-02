from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.estimator.embeddings import embed_texts
from app.estimator.features import FEATURE_NAMES, extract_features

DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parents[2] / "artifacts" / "difficulty_clf.joblib"
)


@dataclass
class TrainReport:
    n: int
    n_hard: int
    holdout_acc: float
    majority_acc: float
    path: str


@dataclass
class DifficultyModel:
    pipeline: Any
    feature_names: list[str]
    embed_dim: int
    embed_model: str

    def predict_proba(self, text: str) -> tuple[float, list[dict[str, Any]]]:
        feats = extract_features(text)
        emb = embed_texts([text], model_name=self.embed_model)[0]
        x = np.concatenate([emb, np.asarray(feats.vector, dtype=np.float64)])
        proba = float(self.pipeline.predict_proba(x.reshape(1, -1))[0, 1])
        top = _top_feature_contributions(self, feats.named, emb)
        return proba, top


def _top_feature_contributions(
    model: DifficultyModel,
    named: dict[str, float],
    emb: np.ndarray,
    k: int = 5,
) -> list[dict[str, Any]]:
    clf = model.pipeline.named_steps["clf"]
    scaler = model.pipeline.named_steps["scaler"]
    coefs = np.asarray(clf.coef_[0], dtype=np.float64)
    x = np.concatenate([emb, np.asarray([named[n] for n in FEATURE_NAMES], dtype=np.float64)])
    x_scaled = scaler.transform(x.reshape(1, -1))[0]
    contribs: list[dict[str, Any]] = []
    offset = model.embed_dim
    for i, name in enumerate(FEATURE_NAMES):
        idx = offset + i
        score = float(coefs[idx] * x_scaled[idx])
        contribs.append(
            {
                "name": name,
                "value": float(named[name]),
                "contribution": score,
            }
        )
    emb_score = float(np.dot(coefs[: model.embed_dim], x_scaled[: model.embed_dim]))
    contribs.append(
        {
            "name": "embedding",
            "value": 1.0,
            "contribution": emb_score,
        }
    )
    contribs.sort(key=lambda d: abs(d["contribution"]), reverse=True)
    return contribs[:k]


def build_matrix(
    texts: Sequence[str],
    embed_model: str = "sentence-transformers/all-MiniLM-L6-v2",
) -> tuple[np.ndarray, list[dict[str, float]]]:
    embs = embed_texts(texts, model_name=embed_model)
    rows = []
    named_list = []
    for text, emb in zip(texts, embs):
        feats = extract_features(text)
        rows.append(np.concatenate([emb, np.asarray(feats.vector, dtype=np.float64)]))
        named_list.append(feats.named)
    return np.vstack(rows), named_list


def train_difficulty_classifier(
    texts: Sequence[str],
    labels: Sequence[int],
    *,
    embed_model: str = "sentence-transformers/all-MiniLM-L6-v2",
    model_path: str | Path | None = None,
    random_state: int = 26,
) -> tuple[DifficultyModel, TrainReport]:
    if len(texts) != len(labels):
        raise ValueError("texts/labels length mismatch")
    if len(texts) < 8:
        raise ValueError("need more training rows")

    y = np.asarray(labels, dtype=np.int64)
    X, _ = build_matrix(texts, embed_model=embed_model)
    embed_dim = X.shape[1] - len(FEATURE_NAMES)

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.25,
        random_state=random_state,
        stratify=y if len(set(y.tolist())) > 1 and min(np.bincount(y)) >= 2 else None,
    )

    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "clf",
                LogisticRegression(
                    max_iter=2000,
                    class_weight="balanced",
                    random_state=random_state,
                ),
            ),
        ]
    )
    pipe.fit(X_train, y_train)
    holdout_acc = float((pipe.predict(X_test) == y_test).mean()) if len(y_test) else 0.0
    majority = int(np.bincount(y_train).argmax())
    majority_acc = float((y_test == majority).mean()) if len(y_test) else 0.0

    pipe.fit(X, y)
    model = DifficultyModel(
        pipeline=pipe,
        feature_names=list(FEATURE_NAMES),
        embed_dim=embed_dim,
        embed_model=embed_model,
    )
    path = Path(model_path) if model_path else DEFAULT_MODEL_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "pipeline": model.pipeline,
            "feature_names": model.feature_names,
            "embed_dim": model.embed_dim,
            "embed_model": model.embed_model,
        },
        path,
    )
    report = TrainReport(
        n=len(texts),
        n_hard=int(y.sum()),
        holdout_acc=holdout_acc,
        majority_acc=majority_acc,
        path=str(path),
    )
    return model, report


def load_difficulty_classifier(path: str | Path | None = None) -> DifficultyModel:
    model_path = Path(path) if path else DEFAULT_MODEL_PATH
    if not model_path.exists():
        raise FileNotFoundError(f"missing difficulty model: {model_path}")
    payload = joblib.load(model_path)
    return DifficultyModel(
        pipeline=payload["pipeline"],
        feature_names=list(payload["feature_names"]),
        embed_dim=int(payload["embed_dim"]),
        embed_model=str(payload["embed_model"]),
    )
