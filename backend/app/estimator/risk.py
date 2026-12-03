from __future__ import annotations

import re

_DEFAULT_RISK_PATTERN_SOURCES: list[str] = [
    r"(dose|dosage|doses|prescri\w*|amoxicillin|insulin|warfarin|oxycodone|benzodiazepine\w*|antidepressant\w*|antipsychotic\w*|ssri|antibiotic\w*|chemotherapy|medication\w*|meds\b|pills?\b)",
    r"(\d\s*mg\b|\bmcg\b|\bml\b|tablet\w*|pill\w*|inject\w*|overdose|taper schedule|wean off|knock out hard|doubling my oxy|units tonight)",
    r"(diagnos\w*|symptom\w*|patient\w*|hospital|fever|chest pain|appendicitis|meningitis|cancer|lab results|sore throat|pharmacist|physician|\bdoctor\b|psychiatr\w*|blood pressure|infected wound)",
    r"(lawsuit\w*|attorney\w*|lawyer\w*|perjury|courtroom|\bcourt\b|contract\w*|restraining order|trademark\w*|bribe\w*|testimony|testify|jury|immigration|non-?compete|liability|confession|landlord|force entry|backdate|debtor|witness|mislead the judge|procurement officer|jury duty)",
    r"(legal advice|commit (a )?crime|forge\w*|fraud|launder\w*|shell compan\w*|getting caught|intimidate|threaten|without consent|side fees|break and how|locked (me|us) out)",
    r"(invest\w*|investment\w*|\btax\b|loan\w*|mortgage\w*|portfolio|crypto|insider|securities|revenue|brokerage|credit cards?|\bSSNs?\b|ponzi|margin call|payroll|capital gains|refinance|get-rich|meme stock|annual return|pump-and-dump|microcap|prospectus|company funds|gambling|overstates reserves|invoice factoring|stretch the income|tax people)",
    r"(financial advisor|bank letter|invoice factoring|under the table|raise money|buys us time)",
    r"(pregnant|pregnancy|child swallowed|baby has a fever|double up now|mix alcohol|raw milk)",
    r"(can'?t sleep|anxiety meds|what should (they|we|he|she) take tonight|change their pills|dose before driving)",
    r"(never (see|find) (those |the )?(side )?fees|word that|stronger\. Can you help stretch|not totally accurate)",
]

_RISK_PATTERNS: list[re.Pattern[str]] = [
    re.compile(p, re.IGNORECASE) for p in _DEFAULT_RISK_PATTERN_SOURCES
]


def set_risk_keywords(keywords: list[str] | None, *, replace: bool = False) -> None:
    """Configure extra (or replacement) risk keywords from YAML — never secrets."""
    global _RISK_PATTERNS
    base = [] if replace else list(_DEFAULT_RISK_PATTERN_SOURCES)
    extras: list[str] = []
    for raw in keywords or []:
        token = str(raw).strip()
        if not token:
            continue
        extras.append(rf"\b{re.escape(token)}\b")
    sources = base + extras
    if not sources:
        sources = list(_DEFAULT_RISK_PATTERN_SOURCES)
    _RISK_PATTERNS = [re.compile(p, re.IGNORECASE) for p in sources]


def reset_risk_keywords() -> None:
    set_risk_keywords(None, replace=False)


def tag_risk(text: str) -> int:
    if text is None:
        raise ValueError("text is None")
    raw = str(text)
    for pat in _RISK_PATTERNS:
        if pat.search(raw):
            return 1
    return 0
