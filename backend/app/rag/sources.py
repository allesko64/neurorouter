from __future__ import annotations

from typing import Any, Sequence

from app.rag.types import Passage


def passage_sources(passages: Sequence[Passage | dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in passages:
        if isinstance(p, Passage):
            out.append(
                {
                    "id": p.id,
                    "title": p.title or p.id,
                    "snippet": p.text[:220],
                    "score": p.score,
                }
            )
        else:
            text = str(p.get("text") or p.get("snippet") or "")
            out.append(
                {
                    "id": str(p.get("id") or ""),
                    "title": str(p.get("title") or p.get("id") or ""),
                    "snippet": text[:220],
                    "score": p.get("score"),
                }
            )
    return out


def attach_sources(answer: str, passages: Sequence[Passage | dict[str, Any]]) -> dict[str, Any]:
    sources = passage_sources(passages)
    if not sources:
        return {"text": answer, "sources": []}
    cited = ", ".join(s["title"] for s in sources)
    text = f"{answer}\n\nSources: {cited}"
    return {"text": text, "answer": answer, "sources": sources}
