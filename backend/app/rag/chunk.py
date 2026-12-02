from __future__ import annotations

import re
from typing import Iterable


def chunk_text(
    text: str,
    *,
    chunk_size: int = 400,
    overlap: int = 60,
) -> list[str]:
    raw = re.sub(r"\s+", " ", (text or "").strip())
    if not raw:
        return []
    if len(raw) <= chunk_size:
        return [raw]

    parts: list[str] = []
    start = 0
    n = len(raw)
    while start < n:
        end = min(n, start + chunk_size)
        if end < n:
            cut = raw.rfind(" ", start, end)
            if cut > start + chunk_size // 2:
                end = cut
        piece = raw[start:end].strip()
        if piece:
            parts.append(piece)
        if end >= n:
            break
        start = max(end - overlap, start + 1)
    return parts


def chunk_documents(
    docs: Iterable[dict],
    *,
    text_key: str = "text",
    id_key: str = "id",
    chunk_size: int = 400,
    overlap: int = 60,
) -> list[dict]:
    out: list[dict] = []
    for doc in docs:
        text = str(doc.get(text_key) or "")
        base_id = str(doc.get(id_key) or "doc")
        chunks = chunk_text(text, chunk_size=chunk_size, overlap=overlap)
        meta = {k: v for k, v in doc.items() if k not in {text_key}}
        for i, chunk in enumerate(chunks):
            item = dict(meta)
            item["id"] = f"{base_id}::c{i}" if len(chunks) > 1 else base_id
            item["text"] = chunk
            item["source_id"] = base_id
            item["chunk_index"] = i
            out.append(item)
    return out
