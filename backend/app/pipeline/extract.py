"""Stage 2: Extract. Owner: Harishram B (backend wires the call, cache and fallback).

Contract:
    extract(title: str, text: str, published_at: date | None) -> dict | None
Returns the fixed schema below, or None if the article is not a crime event.
Always check result["sensitive_category"]; the runner drops sensitive articles entirely.

Order: keyword pre-filter (cheap) -> Claude (structured output) -> validation -> rule-based fallback if
the LLM is disabled, fails, or refuses.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import date, timedelta

from ..config import categories, gazetteer, settings
from .privacy import is_sensitive_text, strip_names

log = logging.getLogger("sakshyam.extract")

CRIME_TYPES = ["narcotics", "theft_burglary", "chain_snatching", "cybercrime_fraud", "assault", "murder",
               "crimes_against_women", "organised_crime", "other"]

SCHEMA = {
    "type": "object",
    "properties": {
        "is_crime_event": {"type": "boolean"},
        "crime_type": {"type": "string", "enum": CRIME_TYPES},
        "kind": {"type": "string", "enum": ["incident", "enforcement"]},
        "summary": {"type": "string"},
        "incident_date": {"type": ["string", "null"]},
        "location_text": {"type": ["string", "null"]},
        "police_station_text": {"type": ["string", "null"]},
        "district_or_commissionerate": {"type": ["string", "null"]},
        "quantity_value": {"type": ["number", "null"]},
        "quantity_unit": {"type": ["string", "null"]},
        "attribution": {"type": "string", "enum": ["police_statement", "eyewitness", "social_media", "unspecified"]},
        "hedging": {"type": "boolean"},
        "denial": {"type": "boolean"},
        "method_time_of_day": {"type": ["string", "null"]},
        "method_target_type": {"type": ["string", "null"]},
        "method_vehicle": {"type": ["string", "null"]},
        "method_group_size": {"type": ["integer", "null"]},
        "sensitive_category": {"type": "boolean"},
    },
    "required": ["is_crime_event", "crime_type", "kind", "summary", "incident_date", "location_text",
                 "police_station_text", "district_or_commissionerate", "quantity_value", "quantity_unit",
                 "attribution", "hedging", "denial", "method_time_of_day", "method_target_type",
                 "method_vehicle", "method_group_size", "sensitive_category"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """You extract structured facts from Indian (Telangana) crime news for an area-level safety map.
Rules:
- Never include any personal name (accused, victim, relative, witness) or any school or college name. Refer to people generically ("two men", "a peddler").
- summary: one short neutral line, at most 15 words, no names.
- kind = "enforcement" for raids, seizures, arrests, busts; "incident" for a crime that happened.
- sensitive_category = true if the article is about a sexual offence, POCSO / crimes against children, or domestic violence.
- hedging = true if the claim rests on words like "allegedly", "viral video claims", "rumour", "unconfirmed".
- denial = true if police or officials deny or correct an earlier claim.
- incident_date as YYYY-MM-DD if stated or clearly implied, else null. Do not guess.
- location_text: the most specific place named (locality), police_station_text: the police station if named.
- is_crime_event = false for opinion pieces, court verdicts on old cases, statistics roundups or non-crime news."""

_cache: dict[str, dict | None] = {}  # in-process cache keyed by content hash (add DB/Redis cache later)


def _key(title: str, text: str) -> str:
    return hashlib.sha256(f"{title}\n{text}".encode()).hexdigest()


def keyword_prefilter(title: str, text: str) -> bool:
    """True if the article might be about crime. Cheap; runs before any LLM call."""
    t = f"{title} {text}".lower()
    cats = categories()
    words = [w for ws in cats["categories"].values() for w in ws] + cats["enforcement_words"]
    words += [w for ws in cats.get("sensitive", {}).values() for w in ws]
    # Whole words (plus common endings), so "cyber" never matches "Cyberabad" and "held" needs to be a word.
    return any(re.search(rf"\b{re.escape(w.lower())}(s|es|ed|ing)?\b", t) for w in words)


# ---------------------------------------------------------------- rule-based fallback
def _first_match(t: str, words: list[str]) -> bool:
    return any(re.search(rf"\b{re.escape(w.lower())}\b", t) for w in words)


def extract_rules(title: str, text: str, published_at: date | None) -> dict | None:
    t = f"{title} {text}".lower()
    cats = categories()
    if is_sensitive_text(t):
        return {**_empty(), "is_crime_event": True, "sensitive_category": True}
    crime_type = None
    for ct, words in cats["categories"].items():
        if words and _first_match(t, words):
            crime_type = ct
            break
    if not crime_type:
        return None
    kind = "enforcement" if _first_match(t, cats["enforcement_words"]) else "incident"
    loc, station, district = None, None, None
    gz = gazetteer()
    for loc_entry in gz.get("localities", []):
        if any(re.search(rf"\b{re.escape(a)}\b", t) for a in loc_entry["aliases"]):
            loc, station, district = loc_entry["name"], loc_entry["police_station"], loc_entry["commissionerate"]
            break
    if not district:
        for name, aliases in gz.get("district_aliases", {}).items():
            if any(re.search(rf"\b{re.escape(a)}\b", t) for a in aliases):
                district = name
                break
    qty = re.search(r"(\d+(?:\.\d+)?)\s*(kg|kgs|kilograms|g|grams|litres|liters)\b", t)
    # Name-free template summary: "<qty> <substance/topic> <action> near <place>"
    topic = next((w for w in cats["categories"][crime_type] if re.search(rf"\b{re.escape(w)}\b", t)), crime_type.replace("_", " "))
    action = ("seized" if re.search(r"\bseiz", t) else "arrests" if re.search(r"\barrest|\bnabbed|\bheld\b", t)
              else "raid" if "raid" in t else "enforcement action" if kind == "enforcement" else "reported")
    parts = [f"{qty.group(1)} {qty.group(2)}" if qty else None, topic, action, f"near {loc}" if loc else None]
    summary = " ".join(p for p in parts if p)
    summary = summary[0].upper() + summary[1:]
    return {
        **_empty(),
        "is_crime_event": True, "crime_type": crime_type, "kind": kind, "summary": summary,
        "incident_date": published_at.isoformat() if published_at else None,
        "location_text": loc, "police_station_text": station, "district_or_commissionerate": district,
        "quantity_value": float(qty.group(1)) if qty else None, "quantity_unit": qty.group(2) if qty else None,
        "attribution": "police_statement" if re.search(r"\bpolice (said|stated|informed)\b", t) else "unspecified",
        "hedging": _first_match(t, cats["hedging_words"]),
        "denial": _first_match(t, cats["denial_words"]),
    }


def _empty() -> dict:
    return {k: None for k in SCHEMA["properties"]} | {
        "is_crime_event": False, "crime_type": "other", "kind": "incident", "summary": "",
        "attribution": "unspecified", "hedging": False, "denial": False, "sensitive_category": False,
    }


# ---------------------------------------------------------------- LLM (Claude)
_client = None


def _get_client():
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic()
    return _client


def extract_llm(title: str, text: str) -> dict | None:
    import anthropic

    client = _get_client()
    try:
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=2000,
            system=SYSTEM_PROMPT,
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
            messages=[{"role": "user", "content": f"Headline: {title}\n\nText: {text[:6000]}"}],
        )
    except (anthropic.RateLimitError, anthropic.APIConnectionError, anthropic.APIStatusError) as e:
        log.warning("LLM extraction failed (%s); using rule fallback", type(e).__name__)
        return None
    if response.stop_reason in ("refusal", "max_tokens"):
        log.warning("LLM stop_reason=%s; using rule fallback", response.stop_reason)
        return None
    block = next((b for b in response.content if b.type == "text"), None)
    if block is None:
        return None
    try:
        return json.loads(block.text)
    except json.JSONDecodeError:
        return None


# ---------------------------------------------------------------- validation
def validate(d: dict, published_at: date | None) -> dict:
    """Reject or fix impossible values. Never trust the model blindly."""
    today = date.today()
    if d.get("incident_date"):
        try:
            dt = date.fromisoformat(d["incident_date"])
            if dt > today + timedelta(days=1) or (published_at and dt > published_at + timedelta(days=1)):
                d["incident_date"] = published_at.isoformat() if published_at else None
        except ValueError:
            d["incident_date"] = published_at.isoformat() if published_at else None
    elif published_at:
        d["incident_date"] = published_at.isoformat()
    if d.get("crime_type") not in CRIME_TYPES:
        d["crime_type"] = "other"
    d["summary"] = strip_names(d.get("summary") or "")[:300]
    for k in ("location_text", "police_station_text"):
        if d.get(k):
            d[k] = strip_names(d[k])[:200]
    return d


def extract(title: str, text: str, published_at: date | None) -> tuple[dict | None, str]:
    """Returns (result, extractor_name). result None => not a crime event."""
    if not keyword_prefilter(title, text):
        return None, "prefilter"
    if is_sensitive_text(f"{title} {text}"):
        return {**_empty(), "is_crime_event": True, "sensitive_category": True}, "prefilter"
    k = _key(title, text)
    if k in _cache:
        return _cache[k], "cache"
    result, used = None, "rules"
    if settings.llm_enabled:
        result = extract_llm(title, text)
        used = "llm" if result is not None else "rules"
    if result is None:
        result = extract_rules(title, text, published_at)
    if result and not result.get("is_crime_event"):
        result = None
    if result and not result.get("sensitive_category"):
        result = validate(result, published_at)
    _cache[k] = result
    return result, used
