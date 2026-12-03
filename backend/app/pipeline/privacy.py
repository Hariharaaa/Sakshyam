"""Privacy at source (hard requirement, section 9). Owner: Harishram B.

- Sensitive categories (POCSO, domestic violence, any sexual offence) are detected and the article is
  DROPPED entirely: no event, pin, headline, link or stored text.
- Names of accused, victims and relatives are never stored. Summaries are built without names.
"""
from __future__ import annotations

import re

from ..config import categories


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower())


# Headlines rarely say "POCSO" or "domestic violence". These co-occurrence rules catch the usual wording.
# They deliberately over-drop: losing a borderline story is acceptable, storing a protected one is not.
_CHILD = r"\b(minor|minors|child|children|girl|girls|boy|boys|infant|toddler|student|students|schoolgirl|schoolboy|\d{1,2}[- ]?(year|yr)s?[- ]old)\b"
_SEXUAL_OR_ABUSE = r"\b(sexual\w*|assault\w*|abus\w*|molest\w*|rap(e|ed|es|ing)|harass\w*|pocso|lewd|obscen\w*|groom\w*)\b"
_SPOUSE = r"\b(husband|wife|spouse|in-laws|in laws|mother-in-law|father-in-law|dowry|marital|married woman)\b"
_VIOLENCE = r"\b(murder\w*|kill\w*|attack\w*|assault\w*|beat\w*|harass\w*|torture\w*|abus\w*|suicide|burn\w*|stabb?\w*|strangl\w*)\b"


def is_sensitive_text(text: str) -> bool:
    """Cheap check used at ingest (before anything is stored) and at extraction."""
    t = _norm(text)
    for words in categories().get("sensitive", {}).values():
        for w in words:
            if re.search(rf"\b{re.escape(w.lower())}\b", t):
                return True
    if re.search(_CHILD, t) and re.search(_SEXUAL_OR_ABUSE, t):
        return True  # crimes against children -> POCSO protected view only
    if re.search(_SPOUSE, t) and re.search(_VIOLENCE, t):
        return True  # domestic violence -> protected view only
    return _trust_says_sensitive(text)


def _trust_says_sensitive(text: str) -> bool:
    """Also apply the trust team's own check (sakshyam_trust.privacy.is_sensitive), as agreed: a record is
    dropped if EITHER check flags it. If the package is not installed, our checks above still apply."""
    try:
        from sakshyam_trust.privacy import is_sensitive
    except Exception:
        return False
    return bool(is_sensitive(text or ""))


# Honorifics / patterns that usually precede a personal name in Indian crime reporting.
_NAME_PATTERNS = [
    r"\b(?:Mr|Mrs|Ms|Dr|Sri|Smt|Shri)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*",
    r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\s*(?:,\s*)?(?:aged\s+)?\(\d{1,2}\)",   # "Ramesh Kumar (32)"
    r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?,\s*\d{1,2},",                         # "Ramesh Kumar, 32,"
    r"\b(?:alias|@)\s+[A-Z][a-z]+",
]


def strip_names(text: str) -> str:
    """Best-effort removal of personal names from free text. The LLM is also told to omit names."""
    out = text or ""
    for p in _NAME_PATTERNS:
        out = re.sub(p, "[name removed]", out)
    return out
