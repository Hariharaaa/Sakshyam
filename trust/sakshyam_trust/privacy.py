"""Privacy at source: sensitive-category detection and name stripping.

Hard rules (SAKSHYAM_CONTEXT.md section 9):
- POCSO, domestic violence and any sexual offence: the note is dropped. No event, pin, headline, link or text is kept.
- All categories: names of accused, victims and relatives removed; no school or college names.
"""
import functools
import re

from . import CFG

_NAME = r"(?:[A-Z][a-z]+|[A-Z]\.)(?:\s+(?:[A-Z][a-z]+|[A-Z]\.))*"
_LIST = rf"{_NAME}(?:\s*\(\d{{1,3}}\))?(?:\s*(?:,|and)\s*{_NAME}(?:\s*\(\d{{1,3}}\))?)*"
_CUE = (r"(?:accused|identified as|arrested|nabbed|apprehended|detained|victim|S/o|D/o|W/o|son of|"
        r"daughter of|wife of|husband of|alias|r/o)")
_AFTER_CUE = re.compile(rf"\b{_CUE}[\s,:-]+(?:one\s+|two\s+persons\s+)?({_LIST})")
_WITH_AGE = re.compile(rf"({_NAME})\s*\(\d{{1,3}}\)")
_INSTITUTION = re.compile(r"\b(?:[A-Z][\w.&'-]*\s+){1,5}(?:School|College|University|Institute|Academy)\b")
_AGE = re.compile(r"\s*\(\d{1,3}\)|,?\s*aged\s+\d{1,3}")
# Capitalised words that follow cues but are not names.
_NOT_NAMES = {"The", "Two", "Three", "Four", "Five", "One", "Police", "Station", "Special", "Operations", "Team",
              "Case", "Under", "NDPS", "Act", "EAGLE", "SOT", *CFG["areas"]["commissionerates"],
              *CFG["areas"]["localities"]}


@functools.cache
def _keyword_rx(words: tuple[str, ...]) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(map(re.escape, words)) + ")")


def has_any(text: str, words) -> bool:
    """Keyword match at the start of a word: "raid" matches "raids" but not "afraid", "rape" not "grape"."""
    return bool(_keyword_rx(tuple(words)).search(text.lower()))


def is_sensitive(text: str) -> bool:
    return has_any(text, CFG["keywords"]["sensitive"])


def find_names(text: str) -> set[str]:
    """Person names that follow cue words ("accused", "S/o", ...) or carry an age "(27)".

    ponytail: regex heuristic tuned for Telangana press-note phrasing. It misses names with no cue and no age;
    the LLM prompt is the first line of defence, this is the second.
    """
    found = set()
    for m in _AFTER_CUE.finditer(text):
        for part in re.split(r"\s*(?:,|\band\b)\s*", _AGE.sub("", m.group(1))):
            found.add(part.strip())
    found.update(m.group(1) for m in _WITH_AGE.finditer(text))
    cleaned = set()
    for name in found:
        words = [w for w in name.split() if w not in _NOT_NAMES]
        if words:
            cleaned.add(" ".join(words))
    return cleaned


def scrub(text: str | None, names: set[str]) -> str | None:
    if not text:
        return text
    for name in sorted(names, key=len, reverse=True):
        text = text.replace(name, "[name removed]")
        for word in name.split():  # surnames or first names repeated alone
            if len(word) > 2 and not word.endswith("."):
                text = re.sub(rf"\b{re.escape(word)}\b", "[name removed]", text)
    text = _INSTITUTION.sub("[institution removed]", text)
    return _AGE.sub("", text)
