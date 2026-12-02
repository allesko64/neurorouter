from __future__ import annotations

from typing import Sequence

import numpy as np

# Same MiniLM family as before; fastembed serves the ONNX build (~90MB).
_DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
_model = None


def get_embedder(model_name: str = _DEFAULT_MODEL):
    global _model
    if _model is None:
        from fastembed import TextEmbedding

        # Keep threads low so free-tier RAM stays predictable.
        _model = TextEmbedding(model_name=model_name, threads=1)
    return _model


def embed_texts(texts: Sequence[str], model_name: str = _DEFAULT_MODEL) -> np.ndarray:
    if texts is None:
        raise ValueError("texts is None")
    model = get_embedder(model_name)
    vectors = list(model.embed(list(texts), batch_size=32, parallel=None))
    arr = np.asarray(vectors, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[0] != len(texts):
        raise RuntimeError("embedding shape mismatch")
    # Match prior sentence-transformers normalize_embeddings=True behaviour.
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms = np.maximum(norms, 1e-12)
    return arr / norms


def embed_one(text: str, model_name: str = _DEFAULT_MODEL) -> np.ndarray:
    return embed_texts([text], model_name=model_name)[0]
