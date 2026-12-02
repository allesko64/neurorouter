from __future__ import annotations

import re
from collections import Counter
from typing import Sequence

import numpy as np

from app.estimator.embeddings import embed_texts


def normalize_answer(text: str) -> str:
    t = (text or "").strip().lower()
    t = re.sub(r"[`*]+", "", t)
    t = re.sub(r"\s+", " ", t)
    t = t.rstrip(" .;:")
    return t


def _pairwise_agreement(
    answers: Sequence[str],
    *,
    similarity_threshold: float,
) -> float:
    n = len(answers)
    if n == 0:
        return 0.0
    if n == 1:
        return 1.0

    norms = [normalize_answer(a) for a in answers]
    exact = Counter(norms)
    best_exact = max(exact.values()) / n
    if best_exact >= 1.0:
        return 1.0

    vectors = embed_texts(list(answers))
    sim = vectors @ vectors.T
    assigned = [-1] * n
    clusters: list[list[int]] = []
    for i in range(n):
        if assigned[i] >= 0:
            continue
        cid = len(clusters)
        cluster = [i]
        assigned[i] = cid
        for j in range(i + 1, n):
            if assigned[j] >= 0:
                continue
            if norms[i] == norms[j] or float(sim[i, j]) >= similarity_threshold:
                assigned[j] = cid
                cluster.append(j)
        clusters.append(cluster)
    best = max(len(c) for c in clusters) / n
    return float(max(best_exact, best))


def agreement_score(
    answers: Sequence[str],
    *,
    similarity_threshold: float = 0.85,
) -> float:
    cleaned = [a for a in answers if a is not None and str(a).strip()]
    if not cleaned:
        return 0.0
    return _pairwise_agreement(cleaned, similarity_threshold=similarity_threshold)


def majority_answer(
    answers: Sequence[str],
    *,
    similarity_threshold: float = 0.85,
) -> str:
    cleaned = [str(a).strip() for a in answers if a is not None and str(a).strip()]
    if not cleaned:
        return ""
    if len(cleaned) == 1:
        return cleaned[0]

    norms = [normalize_answer(a) for a in cleaned]
    counts = Counter(norms)
    top_norm, _ = counts.most_common(1)[0]
    for ans, norm in zip(cleaned, norms):
        if norm == top_norm:
            return ans

    vectors = embed_texts(cleaned)
    sim = vectors @ vectors.T
    best_i = 0
    best_score = -1.0
    for i in range(len(cleaned)):
        score = float(np.sum(sim[i] >= similarity_threshold))
        if score > best_score:
            best_score = score
            best_i = i
    return cleaned[best_i]
