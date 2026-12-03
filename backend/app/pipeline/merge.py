"""Stage 4: Merge duplicates + evidence labels. Owner: Harishram B. PLACEHOLDER similarity.

Two reports are the same event when ALL hold: similar text, same crime type, dates within ~48h,
places within ~2 km. Syndicated copies of one wire story count as ONE independent origin.

Contract:
    same_event(report_a, report_b) -> bool
    origin_key(outlet, text) -> str
    evidence_label(reports_with_articles) -> (label, reasons)
TODO (owner): swap token-overlap similarity for multilingual sentence embeddings (cosine > 0.85).
"""
from __future__ import annotations

import math
import re

from ..config import sources_config, thresholds


def haversine_km(lat1, lng1, lat2, lng2) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


_STOP = {"the", "a", "an", "in", "of", "and", "to", "for", "near", "at", "on", "by", "with", "from", "reported", "police"}


def _tokens(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if w not in _STOP}


def similarity(a: str, b: str) -> float:
    """PLACEHOLDER: Jaccard token overlap, scaled so near-identical summaries score ~1."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def same_event(a, b) -> bool:
    """a, b: objects with crime_type, summary, incident_date, lat, lng (Report or Event)."""
    cfg = thresholds()["merge"]
    if a.crime_type != b.crime_type:
        return False
    if a.incident_date and b.incident_date and abs((a.incident_date - b.incident_date).days) > cfg["max_days_apart"]:
        return False
    if None not in (a.lat, a.lng, b.lat, b.lng) and haversine_km(a.lat, a.lng, b.lat, b.lng) > cfg["max_km_apart"]:
        return False
    qa, qb = getattr(a, "quantity_value", None), getattr(b, "quantity_value", None)
    if qa is not None and qb is not None and abs(qa - qb) > 0.01 * max(qa, qb):
        return False  # different seized quantities => different events
    # Placeholder similarity is weaker than embeddings, so use a lower bar than the 0.85 cosine target.
    return similarity(a.summary, b.summary) >= 0.5


def origin_key(outlet: str, text: str) -> str:
    """Wire copies (PTI/IANS/ANI...) collapse to the agency; otherwise the outlet is the origin."""
    t = text or ""
    for agency in sources_config().get("wire_agencies", []):
        if re.search(rf"\(\s*{agency}\s*\)|\b{agency}\s*:|\bby {agency}\b|\b{agency} reported\b", t):
            return f"wire:{agency}"
    return f"outlet:{outlet}"


def evidence_label(items: list[tuple]) -> tuple[str, list[str]]:
    """items: list of (Report, Article) - Report in the trust schema, Article carries origin_key.
    Returns (label, trust_reasons).

    Unverified: single non-official source, or hedging words.
    Reported: credible outlet. Corroborated: 2+ independent origins.
    Officially confirmed: police press note / official source, or police statement + credible outlet.
    Debunked: any denial.
    """
    cfg = sources_config()
    credible = {o.lower() for o in cfg.get("credible_outlets", [])}
    if all(a.is_mock for _, a in items):  # demo-only outlets, never applied to real articles
        credible |= {o.lower() for o in cfg.get("mock_credible_outlets", [])}
    origins = {a.origin_key or f"outlet:{r.publisher}" for r, a in items}
    reasons: list[str] = []
    if any(r.denial for r, _ in items):
        return "Debunked", ["Denial or correction reported"]
    official = any(r.source_type in ("official_press_note", "official_statistics") for r, _ in items)
    police_stmt = any(r.attribution == "police_statement" for r, _ in items)
    all_hedged = all(r.hedging for r, _ in items)
    credible_hit = any(r.publisher.lower() in credible for r, _ in items)
    if police_stmt:
        reasons.append("Police statement")
    if official:
        reasons.append("Official press note")
    reasons.append(f"{len(origins)} independent origin{'s' if len(origins) != 1 else ''}")
    if all_hedged:
        reasons.append("Hedged wording (e.g. 'allegedly')")
        return "Unverified", reasons
    if official:
        return "Officially confirmed", reasons
    if len(origins) >= 2:
        return "Corroborated", reasons
    if credible_hit:
        reasons.append("Credible outlet")
        return "Reported", reasons
    return "Unverified", reasons + ["Single non-official source"]
