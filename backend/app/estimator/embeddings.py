from __future__ import annotations

from typing import Sequence

import numpy as np

_DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
_model = None


def get_embedder(model_name: str = _DEFAULT_MODEL):
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(model_name)
    return _model


def embed_texts(texts: Sequence[str], model_name: str = _DEFAULT_MODEL) -> np.ndarray:
    if texts is None:
        raise ValueError("texts is None")
    model = get_embedder(model_name)
    vectors = model.encode(
        list(texts),
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    arr = np.asarray(vectors, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[0] != len(texts):
        raise RuntimeError("embedding shape mismatch")
    return arr


def embed_one(text: str, model_name: str = _DEFAULT_MODEL) -> np.ndarray:
    return embed_texts([text], model_name=model_name)[0]
