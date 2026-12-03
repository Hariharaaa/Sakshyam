"""Stage 2: press note -> validated, name-free report (section 8 extraction schema).

Order: keyword filter -> sensitive pre-check (dropped before any model call) -> Claude (structured output)
-> validation (escalate once to the larger model on failure) -> rule-based fallback if the API fails
-> privacy scrub -> cache. Raw note text is never stored; only the extracted facts are.
"""
import hashlib
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

import anthropic
from pydantic import BaseModel, Field

from . import CFG
from .privacy import find_names, has_any, is_sensitive, scrub

CrimeType = Literal["narcotics", "theft_burglary", "chain_snatching", "cybercrime_fraud", "assault", "murder",
                    "crimes_against_women", "organised_crime", "other"]
CACHE = Path(".cache/extract")
KW = CFG["keywords"]
CRIME_WORDS = [*KW["crime"], *(w for words in KW["crime_types"].values() for w in words)]


class Quantity(BaseModel):
    value: float | None
    unit: str | None


class Method(BaseModel):
    time_of_day: str | None
    target_type: str | None
    entry_method: str | None
    weapon: str | None
    group_size: int | None
    vehicle: str | None
    near_highway: bool | None


class Extraction(BaseModel):
    is_crime_event: bool
    crime_type: CrimeType
    kind: Literal["incident", "enforcement"]
    summary: str = Field(description="At most 20 words, area-level, no person or institution names")
    incident_date: str | None = Field(description="YYYY-MM-DD, or null if the note does not say")
    location_text: str | None
    police_station_text: str | None
    district_or_commissionerate: str | None
    quantity: Quantity | None
    attribution: Literal["police_statement", "eyewitness", "social_media", "unspecified"]
    hedging: bool
    denial: bool
    method: Method
    sensitive_category: bool


SYSTEM = """You extract facts from Telangana police press notes for an area-level public-safety map.
Fill the schema from the note only. Use null when the note does not say; never guess.
- Never put any person's name (accused, victim, relative, officer) in any field. No school or college names.
- summary: at most 20 words, factual, area-level.
- sensitive_category: true for POCSO, any sexual offence, domestic violence or dowry cases.
- kind: "enforcement" for raids, seizures and arrests; "incident" otherwise.
- hedging: true if the note repeats an unconfirmed claim (allegedly, viral video, rumour).
- denial: true if the note denies or corrects a claim.
- is_crime_event: false for awareness programmes, ceremonies, statistics or general advisories.
- district_or_commissionerate: one of Hyderabad, Cyberabad, Warangal, Malkajgiri, Future City, or another
  Telangana district as written, or null."""


def _cache_key(note: dict) -> str:
    # Everything the model and validation see: same wording on another date or from another publisher can differ.
    raw = (f"{CFG['llm']['prompt_version']}|{note['publisher']}|{note['published_at']}|"
           f"{note.get('title', '')}|{note['text']}")
    return hashlib.sha256(raw.encode()).hexdigest()


def _published(note: dict) -> date:
    return datetime.fromisoformat(note["published_at"]).date()


def validate(x: Extraction, note: dict) -> list[str]:
    """Impossible values are reported as flags; callers decide whether to drop."""
    flags = []
    if x.incident_date:
        try:
            d = date.fromisoformat(x.incident_date)
            if d > _published(note) or d < _published(note) - timedelta(days=365):
                flags.append("incident_date_out_of_range")
        except ValueError:
            flags.append("incident_date_unparseable")
    area = x.district_or_commissionerate
    if area and area not in CFG["areas"]["commissionerates"] and "telangana" not in area.lower():
        flags.append("outside_coverage_area")
    return flags


def _llm(note: dict, client: anthropic.Anthropic, model: str) -> Extraction:
    resp = client.messages.parse(
        model=model,
        max_tokens=4000,
        system=SYSTEM,
        messages=[{"role": "user", "content": (
            f"Publisher: {note['publisher']}\nPublished: {note['published_at']}\n"
            f"Headline: {note.get('title', '')}\n\n{note['text']}")}],
        output_format=Extraction,
    )
    if resp.stop_reason != "end_turn" or resp.parsed_output is None:
        raise RuntimeError(f"no usable output (stop_reason={resp.stop_reason})")
    return resp.parsed_output


_DATE_NUM = re.compile(r"\b(\d{1,2})[-./](\d{1,2})[-./](\d{4})\b")
_QTY = re.compile(r"(\d+(?:\.\d+)?)\s*(kg|kgs|kilograms?|grams?|g|litres?)\b", re.I)
_STATION = re.compile(r"\b((?:[A-Z][a-z]+\s){0,2}[A-Z][a-z]+)\s+(?:Police Station|police station|PS)\b")
_GROUP = re.compile(r"\b(\d+|two|three|four|five|six)\s+(?:persons|accused|people|peddlers)\b", re.I)
_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6}


def rule_extract(note: dict) -> Extraction:
    """Fallback when the LLM is unavailable: keywords plus the config locality list."""
    text = f"{note.get('title', '')}. {note['text']}"
    low = text.lower()
    crime_type = next((ct for ct, words in KW["crime_types"].items() if has_any(low, words)), "other")
    m = _DATE_NUM.search(text)
    incident = None
    if m:
        try:
            incident = date(int(m[3]), int(m[2]), int(m[1])).isoformat()
        except ValueError:
            pass
    hits = [(low.find(loc.lower()), loc) for loc in CFG["areas"]["localities"] if loc.lower() in low]
    location = min(hits)[1] if hits else None
    named = lambda places, where: next((p for p in places if re.search(rf"\b{re.escape(p.lower())}\b", where)), None)
    area = (CFG["areas"]["localities"].get(location) if location else None) \
        or named(CFG["areas"]["commissionerates"], low) \
        or (None if "telangana" in low else named(CFG["areas"]["outside_places"], low)) \
        or named(CFG["areas"]["commissionerates"], note["publisher"].lower()) \
        or note.get("area_hint")  # e.g. the source's city section; coarse, area level only
    station = _STATION.search(text)
    qty = _QTY.search(text)
    group = _GROUP.search(text)
    denial = has_any(low, KW["denial"])
    enforcement = not denial and has_any(low, KW["enforcement"])
    return Extraction(
        is_crime_event=has_any(low, CRIME_WORDS),
        crime_type=crime_type,
        kind="enforcement" if enforcement else "incident",
        # Template summary: built only from extracted fields, so it can never carry a name.
        summary=" ".join(filter(None, [
            f"{qty[1]} {qty[2]}" if qty else None, crime_type.replace("_", " "),
            "seizure/arrest" if enforcement else ("claim denied" if denial else "reported"),
            f"near {location}" if location else None])),
        incident_date=incident,
        location_text=location,
        police_station_text=f"{station[1]} PS" if station else None,
        district_or_commissionerate=area,
        quantity=Quantity(value=float(qty[1]), unit=qty[2].lower()) if qty else None,
        attribution="social_media" if "social media" in low or "viral" in low else (
            "police_statement" if note.get("source_type") == "official_press_note" else "unspecified"),
        hedging=has_any(low, KW["hedging"]),
        denial=denial,
        method=Method(time_of_day=None, target_type=None, entry_method=None, weapon=None,
                      group_size=(int(g) if (g := group[1].lower()).isdigit() else _WORDS[g]) if group else None,
                      vehicle=None, near_highway=None),
        sensitive_category=is_sensitive(text),
    )


def extract_fields(note: dict, client: anthropic.Anthropic | None) -> tuple[Extraction, str, list[str]]:
    """Claude first, the larger model once if validation fails, rules if the API is unavailable."""
    x, extracted_by, flags = None, "rules", []
    # Real headlines and press notes carry people's names, and nothing here can reliably remove them all
    # before sending. So only made-up (MOCK) notes may go to the model.
    if client is not None and note.get("data_label") == "MOCK":
        for model in (CFG["llm"]["model"], CFG["llm"]["escalation_model"]):
            try:
                x = _llm(note, client, model)
            except (anthropic.APIError, RuntimeError, ValueError):
                continue  # feed/LLM failure -> try the next model, then the rule-based fallback
            if not x.district_or_commissionerate:  # model left it empty: same locality/publisher fallback as rules
                x.district_or_commissionerate = rule_extract(note).district_or_commissionerate
            flags, extracted_by = validate(x, note), model
            if not flags:
                break
    if x is None:
        x, extracted_by = rule_extract(note), "rules"
        flags = validate(x, note)
    return x, extracted_by, flags


def _keep(facts: dict) -> bool:
    # An official "no such incident" note is not a crime event, but it is what debunks the rumour: keep it.
    return bool(facts.get("is_crime_event") or facts.get("denial"))


def extract(note: dict, client: anthropic.Anthropic | None = None, use_cache: bool = True
            ) -> tuple[dict | None, str]:
    """Return (report, reason). report is None when the note is dropped; reason says why, never what."""
    text = f"{note.get('title', '')}. {note['text']}"
    low = text.lower()
    if is_sensitive(text):
        return None, "sensitive_category"
    if not has_any(low, CRIME_WORDS):
        return None, "not_crime_keyword"

    meta = {
        "report_id": note["id"],
        "publisher": note["publisher"],
        "source_type": note["source_type"],
        "url": note.get("url"),
        "published_at": note["published_at"],
        # Headlines are not stored: news headlines name actors, politicians and accused people with no cue
        # word the scrubber can catch. The summary and the source link carry the event instead.
        "headline": None,
        "data_label": note.get("data_label", "replayed_official"),
    }
    # The cache holds extracted facts only; each note's own id and dates are attached on every call, so two notes
    # with identical wording never share an id.
    path = CACHE / f"{_cache_key(note)}.json"
    if use_cache and path.exists():
        facts = json.loads(path.read_text())
        return ({**facts, **meta}, "ok") if _keep(facts) else (None, "not_crime_event")

    x, extracted_by, flags = extract_fields(note, client)
    if x.sensitive_category:
        return None, "sensitive_category"  # nothing cached, nothing stored
    if "outside_coverage_area" in flags:
        return None, "outside_coverage_area"
    if any(f.startswith("incident_date") for f in flags):
        x.incident_date = None

    names = find_names(text)
    facts = x.model_dump(exclude={"sensitive_category"})
    for field in ("summary", "location_text", "police_station_text"):
        facts[field] = scrub(facts[field], names)
    facts.update({"extracted_by": extracted_by, "validation_flags": flags})
    if use_cache:
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(facts))
    return ({**facts, **meta}, "ok") if _keep(facts) else (None, "not_crime_event")
