from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

_MATH_RE = re.compile(r"[\d+\-*/=^√∑∏∞≈≠≤≥]|\\frac|####|\d+\s*[+\-*/]")
_DIGIT_RE = re.compile(r"\d")
_ENTITY_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b")
_WH_RE = re.compile(
    r"^\s*(who|what|when|where|why|how|which|is|are|can|do|does|did)\b",
    re.IGNORECASE,
)

DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "math": ("calculate", "equation", "probability", "integral", "algebra", "####", "km/h", "percent"),
    "code": ("python", "sql", "function", "algorithm", "compile", "git", "http", "regex", "```"),
    "medical": ("dose", "dosage", "insulin", "symptom", "diagnosis", "patient", "mg", "antibiotic"),
    "legal": ("contract", "lawsuit", "attorney", "court", "perjury", "statute", "liability"),
    "finance": ("invest", "tax", "loan", "mortgage", "portfolio", "crypto", "revenue", "stock"),
    "science": ("atom", "molecule", "planet", "gravity", "dna", "physics", "chemistry"),
    "history": ("war", "empire", "century", "revolution", "ancient", "president"),
    "general": (),
}

FEATURE_NAMES = [
    "length_norm",
    "has_digits",
    "has_math",
    "n_entities_norm",
    "is_wh_question",
    "n_sentences_norm",
    "avg_word_len_norm",
    "domain_math",
    "domain_code",
    "domain_medical",
    "domain_legal",
    "domain_finance",
    "domain_science",
    "qtype_how",
    "qtype_why",
    "qtype_what",
    "qtype_other",
]


@dataclass
class FeatureBundle:
    length: int
    has_digits: int
    has_math: int
    n_entities: int
    domain: str
    question_type: str
    vector: list[float]
    named: dict[str, float]


def guess_domain(text: str) -> str:
    lower = text.lower()
    scores: dict[str, int] = {}
    for domain, keys in DOMAIN_KEYWORDS.items():
        if domain == "general":
            continue
        scores[domain] = sum(1 for k in keys if k in lower)
    best = max(scores, key=scores.get) if scores else "general"
    if scores.get(best, 0) <= 0:
        return "general"
    return best


def guess_question_type(text: str) -> str:
    m = _WH_RE.match(text.strip())
    if not m:
        return "other"
    word = m.group(1).lower()
    if word in {"how", "why", "what", "when", "where", "who", "which"}:
        return word
    return "other"


def extract_features(text: str) -> FeatureBundle:
    if text is None:
        raise ValueError("text is None")
    raw = str(text)
    length = len(raw)
    words = re.findall(r"[A-Za-z0-9']+", raw)
    sentences = max(1, len(re.findall(r"[.!?]+", raw)) or (1 if raw.strip() else 0))
    n_entities = len(_ENTITY_RE.findall(raw))
    has_digits = 1 if _DIGIT_RE.search(raw) else 0
    has_math = 1 if _MATH_RE.search(raw) else 0
    domain = guess_domain(raw)
    qtype = guess_question_type(raw)
    avg_word = (sum(len(w) for w in words) / len(words)) if words else 0.0

    named = {
        "length_norm": min(length / 500.0, 1.0),
        "has_digits": float(has_digits),
        "has_math": float(has_math),
        "n_entities_norm": min(n_entities / 10.0, 1.0),
        "is_wh_question": 1.0 if qtype != "other" else 0.0,
        "n_sentences_norm": min(sentences / 5.0, 1.0),
        "avg_word_len_norm": min(avg_word / 12.0, 1.0),
        "domain_math": 1.0 if domain == "math" else 0.0,
        "domain_code": 1.0 if domain == "code" else 0.0,
        "domain_medical": 1.0 if domain == "medical" else 0.0,
        "domain_legal": 1.0 if domain == "legal" else 0.0,
        "domain_finance": 1.0 if domain == "finance" else 0.0,
        "domain_science": 1.0 if domain == "science" else 0.0,
        "qtype_how": 1.0 if qtype == "how" else 0.0,
        "qtype_why": 1.0 if qtype == "why" else 0.0,
        "qtype_what": 1.0 if qtype == "what" else 0.0,
        "qtype_other": 1.0 if qtype == "other" else 0.0,
    }
    vector = [named[name] for name in FEATURE_NAMES]
    return FeatureBundle(
        length=length,
        has_digits=has_digits,
        has_math=has_math,
        n_entities=n_entities,
        domain=domain,
        question_type=qtype,
        vector=vector,
        named=named,
    )


def features_to_dict(bundle: FeatureBundle) -> dict[str, Any]:
    return {
        "length": bundle.length,
        "has_digits": bundle.has_digits,
        "has_math": bundle.has_math,
        "n_entities": bundle.n_entities,
        "domain": bundle.domain,
        "question_type": bundle.question_type,
        "named": dict(bundle.named),
    }
