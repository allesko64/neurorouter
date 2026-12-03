"""Parse OpenAI `model` field into NeuroRoute mode + budget."""

from __future__ import annotations


def parse_model_id(
    model: str | None,
    *,
    default_budget: float = 1.0,
) -> tuple[str, float]:
    """Return (mode_label, budget).

    Examples:
      neuroroute              -> ("neuroroute", default_budget)
      neuroroute-budget-0.3   -> ("neuroroute", 0.3)
    """
    raw = (model or "neuroroute").strip()
    key = raw.lower()

    if key in {"neuroroute", "neuro", "neuroroute-auto"}:
        return "neuroroute", float(default_budget)

    prefix = "neuroroute-budget-"
    if key.startswith(prefix):
        token = key[len(prefix) :].strip()
        try:
            budget = float(token)
        except ValueError as exc:
            raise ValueError(
                f"invalid budget in model id {model!r}; "
                "expected neuroroute-budget-0.3"
            ) from exc
        if not 0.0 <= budget <= 1.0:
            raise ValueError("budget must be in [0, 1]")
        return "neuroroute", budget

    raise ValueError(
        f"unsupported model {model!r}; use 'neuroroute' or "
        "'neuroroute-budget-<0-1>'"
    )


def extract_user_prompt(messages: list[dict] | None) -> str:
    if not messages:
        raise ValueError("messages must be a non-empty list")
    for item in reversed(messages):
        if not isinstance(item, dict):
            continue
        if str(item.get("role", "")).lower() != "user":
            continue
        content = item.get("content")
        if isinstance(content, str) and content.strip():
            return content.strip()
        if isinstance(content, list):
            parts: list[str] = []
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    parts.append(str(block.get("text") or ""))
                elif isinstance(block, str):
                    parts.append(block)
            joined = "\n".join(p for p in parts if p.strip()).strip()
            if joined:
                return joined
    raise ValueError("no user message found in messages")
