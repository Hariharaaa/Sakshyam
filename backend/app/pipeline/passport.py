"""Stage 6: Alert Passport - OFFLINE STAND-IN. Owner: Harishram B (real version: sakshyam_trust,
POST /trust/passport). Output uses the trust pipeline's format so the API treats both the same:

    {"passport_status": "held" | "needs_review", "flags": [...],
     "checks": [{"check": "origin", "status": "pass" | "fail" | "flag", "detail": "..."}, ...]}

A failed check holds the alert. Officer review is NOT a check here; it lives in the `reviews` table.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone

from ..config import sensitive_categories, thresholds
from .detect import poisson_sf

COUNTABLE = {"Reported", "Corroborated", "Officially confirmed"}  # Unverified/Debunked never count


def _check(name: str, status: str, detail: str) -> dict:
    return {"check": name, "status": status, "detail": detail}


def run_passport(candidate: dict, events: list, area_article_counts: dict, usual_enforcement_share: float | None,
                 now: datetime | None = None) -> dict:
    cfg = thresholds()
    det, pcfg = cfg["detection"], cfg["passport"]
    now = now or datetime.now(timezone.utc)
    lam = candidate["expected"]
    checks, flags = [], []

    # 1. Origin
    origins = Counter(o for e in events for o in (e.origin_publishers or []))
    labels = Counter(e.evidence_label for e in events)
    checks.append(_check("origin", "pass" if len(origins) >= 2 else "fail",
                         f"{len(origins)} independent origin(s) across {len(events)} events; labels {dict(labels)}"))

    # 2. Break-the-alert: without the biggest source, then without the biggest event
    by_origin = Counter(o for e in events for o in set(e.origin_publishers or []))
    still_sig, details = True, []
    if by_origin:
        top, _ = by_origin.most_common(1)[0]
        remaining = sum(1 for e in events if set(e.origin_publishers or []) - {top})
        p1 = poisson_sf(remaining, lam)
        details.append(f"without top source '{top}': {remaining} events, p={p1:.4f}")
        still_sig &= remaining >= det["min_events"] and p1 < det["p_value_threshold"]
    if events:
        p2 = poisson_sf(len(events) - 1, lam)
        details.append(f"without biggest event: {len(events) - 1} events, p={p2:.4f}")
        still_sig &= p2 < det["p_value_threshold"]
    checks.append(_check("break_the_alert", "pass" if still_sig else "fail", "; ".join(details)))

    # 3. Crime or crackdown (heuristic)
    share = sum(1 for e in events if e.is_enforcement_only) / len(events) if events else 0
    usual = usual_enforcement_share if usual_enforcement_share is not None else pcfg["crackdown_usual_share"]
    flagged = share >= pcfg["crackdown_enforcement_share"] and share > usual
    if flagged:
        flags.append("possible_crackdown")
    checks.append(_check("crime_or_crackdown", "flag" if flagged else "pass",
                         f"enforcement share {share:.0%} vs usual {usual:.0%}"
                         + (" - may reflect a police drive or media attention (heuristic, not proof)" if flagged else "")))

    # 4. Coverage
    weekly = area_article_counts.get("weekly_avg", 0)
    low = weekly < pcfg["coverage_min_articles_per_week"]
    if low:
        flags.append("low_data")
    checks.append(_check("coverage", "flag" if low else "pass",
                         f"{weekly:.1f} records/week in this area" + (" - low data, not 'safe'" if low else "")))

    # 5. Freshness and corrections
    newest = max((e.latest_published_at for e in events if e.latest_published_at), default=None)
    if newest is not None and newest.tzinfo is None:
        newest = newest.replace(tzinfo=timezone.utc)
    stale = newest is None or (now - newest) > timedelta(days=pcfg["freshness_max_days"])
    denials = sum(1 for e in events if e.has_denial or e.evidence_label == "Debunked")
    checks.append(_check("freshness_and_corrections", "fail" if (stale or denials) else "pass",
                         (f"newest supporting report {newest:%Y-%m-%d}" if newest else "no dated reports")
                         + f"; {denials} denial(s) or correction(s)"))

    # 6. Audience
    sensitive = candidate["crime_type"] in sensitive_categories()
    checks.append(_check("audience", "fail" if sensitive else "pass",
                         "sensitive category: never alerts" if sensitive
                         else "police view at station level; public view only after approval, coarse area, calm wording"))

    held = any(c["status"] == "fail" for c in checks)
    return {"passport_status": "held" if held else "needs_review", "flags": flags, "checks": checks}
