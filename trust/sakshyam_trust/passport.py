"""Stage 6: Alert Passport. Every candidate alert runs every check; a failed check holds the alert.

The Passport never approves anything. Its best outcome is "needs_review": a person decides (stage 7).
Check adaptations for official-only data (agreed 2026-11-28): origins = distinct official publishers;
break-the-alert removes the biggest event and the biggest police unit (and the biggest news outlet, which is
a no-op until news sources are added); the crackdown share is compared with the area's own usual share.
"""
import math
from collections import Counter
from datetime import date, datetime, timedelta

from . import CFG

P = CFG["passport"]
SENSITIVE = {"pocso", "domestic_violence", "sexual_offence"}
COUNTS = {"Reported", "Corroborated", "Officially confirmed"}  # Unverified and Debunked never count


def poisson_sf(k: int, lam: float) -> float:
    """P(X >= k | lambda). Same formula as Guru's detector."""
    if k <= 0:
        return 1.0
    if lam <= 0:
        return 0.0
    # Add up whichever side is away from the mean. The first term uses logarithms, because
    # exp(-lam) alone becomes 0 near 750, which used to return 1.0 for every count.
    upper = k > lam
    i = k if upper else k - 1
    term = total = math.exp(i * math.log(lam) - lam - math.lgamma(i + 1))
    while term > total * 1e-17 and (upper or i > 0):
        if upper:
            i += 1
            term *= lam / i
        else:
            term *= i / lam
            i -= 1
        total += term
    return min(1.0, total) if upper else max(0.0, 1.0 - total)


def eligible(events: list[dict]) -> list[dict]:
    return [e for e in events if e["evidence_label"] in COUNTS]


def _check(name, status, detail):
    return {"check": name, "status": status, "detail": detail}


def _without_news_outlet(events: list[dict], outlet: str) -> int:
    """How many events still stand without this news outlet (Guru's rule). An event stands if the outlet
    never reported it, an official source also did, or two or more independent origins remain possible.
    With one origin, the other news outlets may be copies of the removed one."""
    def stands(e):
        names = {s["outlet"] for s in e["sources"]}
        return (outlet not in {s["outlet"] for s in e["sources"] if s["source_type"] == "news"}
                or any(s["source_type"] != "news" for s in e["sources"])
                or (e.get("independent_origins", 1) >= 2 and len(names) >= 2))
    return sum(map(stands, events))


def run_passport(alert: dict, events: list[dict], history: dict, as_of: date | None = None) -> dict:
    """alert: {alert_id, area, crime_type, week_start, baseline}. events: all events in that area and week.
    history: {usual_enforcement_share, usual_weekly_records, usual_records_per_event} from earlier
    weeks only (no look-ahead)."""
    lam, p_max = alert["baseline"], CFG["detect"]["p_threshold"]
    ok = eligible(events)
    as_of = as_of or date.fromisoformat(alert["week_start"]) + timedelta(days=6)
    p_value = poisson_sf(len(ok), lam)
    checks = []

    # Origin
    publishers = sorted({p for e in ok for p in e["origin_publishers"]})
    unverified = sum(e["evidence_label"] == "Unverified" for e in events)
    checks.append(_check("origin", "pass" if len(publishers) >= P["min_origins"] else "fail",
                         f"{len(publishers)} independent origin(s): {', '.join(publishers) or 'none'}; "
                         f"{unverified} unverified report(s) not counted"))

    # Break-the-alert
    trials = [("biggest event", len(ok) - 1)]
    units = Counter(e["police_station"] for e in ok if e["police_station"])
    if units:
        unit, n = units.most_common(1)[0]
        trials.append((f"biggest police unit ({unit}, {n} events)", len(ok) - n))
    outlets = sorted({s["outlet"] for e in ok for s in e["sources"] if s["source_type"] == "news"})
    if outlets:
        outlet = min(outlets, key=lambda o: _without_news_outlet(ok, o))
        trials.append((f"most damaging news outlet ({outlet})", _without_news_outlet(ok, outlet)))
    results = [(label, k, poisson_sf(k, lam)) for label, k in trials]
    broken = [r for r in results if r[2] >= p_max]
    checks.append(_check("break_the_alert", "fail" if broken else "pass", "; ".join(
        f"without {label}: {k} events, p={p:.4f}" for label, k, p in results)))

    # Crime or crackdown (heuristic, stated as such)
    share = sum(e["kind"] == "enforcement" for e in ok) / len(ok) if ok else 0.0
    usual = history.get("usual_enforcement_share", 0.5)
    # Attention = records per event (more write-ups of each event), not records per week, which rises with any
    # real surge and would flag every alert.
    records = sum(e["report_count"] for e in events)
    per_event = records / len(events) if events else 0.0
    usual_per_event = history.get("usual_records_per_event", 1.0)
    spike = per_event >= P["volume_spike_ratio"] * usual_per_event
    drive = share - usual >= P["crackdown_share_jump"]
    checks.append(_check("crime_or_crackdown", "flag" if (drive or spike) else "pass",
                         f"enforcement share {share:.0%} vs usual {usual:.0%}; {per_event:.1f} records per event "
                         f"vs usual {usual_per_event:.1f}" + (". May reflect a police drive or media attention "
                                                              "(heuristic, not proof)" if drive or spike else "")))
    usual_vol = history.get("usual_weekly_records", 0.0)

    # Coverage
    low = usual_vol < P["low_data_min_weekly"]
    detail = f"usual {usual_vol:.1f} records/week"
    articles = history.get("article_coverage")  # Guru's article-volume check, when counts were supplied
    if articles:
        detail += f"; article volume: {articles['reason']}"
        low = low or articles["status"] == "low_data"
    else:
        detail += "; article volume not checked (no weekly article counts supplied)"
    checks.append(_check("coverage", "flag" if low else "pass", detail + (": low data, not safe" if low else "")))

    # Freshness and corrections
    newest = max((datetime.fromisoformat(e["latest_published_at"]).date() for e in ok), default=None)
    stale = newest is None or (as_of - newest).days > P["max_age_days"]
    denials = [e for e in events if e["has_denial"] or e["evidence_label"] == "Debunked"]
    checks.append(_check("freshness_and_corrections", "fail" if stale or denials else "pass",
                         f"newest supporting report {newest or 'none'} (replay date {as_of}); "
                         f"{len(denials)} denial(s) or correction(s) in this area and week"))

    # Police area (information only: it never holds or releases an alert)
    support = history.get("police_area_support")
    if support:
        checks.append(_check("police_area", "pass" if support["supported"] == support["of"] else "flag",
                             f"at replay time, {support['supported']} of {support['of']} counted events had this "
                             "police area supported by an official station list or a confirmed place; any others "
                             "take it from the note, the pipeline's locality list or the news section"))

    # Audience
    sensitive = alert["crime_type"] in SENSITIVE
    checks.append(_check("audience", "fail" if sensitive else "pass",
                         "sensitive category: never alerts" if sensitive else
                         "police view at station level; public view only after approval, coarse area, calm wording"))

    held = any(c["status"] == "fail" for c in checks)
    return {
        "alert_id": alert["alert_id"],
        "area": alert["area"],
        "crime_type": alert["crime_type"],
        "week_start": alert["week_start"],
        "observed": len(ok),
        "baseline": round(lam, 3),
        "p_value": p_value,
        "event_ids": [e["event_id"] for e in events],
        "history": history,  # stored so a re-run (POST /trust/passport) gets the same inputs back
        "as_of": as_of.isoformat(),
        "passport_status": "held" if held else "needs_review",
        "flags": [c["check"] for c in checks if c["status"] == "flag"],
        "checks": checks,
        "review": {"status": "pending", "note": "A person must approve, reject or hold, with a reason."},
    }
