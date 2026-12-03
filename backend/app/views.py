"""Police view vs public view. Privacy rules are enforced HERE, server side, not in the frontend.

public: coarse location (H3 res 6 centre, commissionerate only), no police station, no method fields,
        approved + published alerts only, calm wording.
police: station-level detail, every alert status (held alerts marked, not hidden).
Both:   sensitive categories never appear as events or alerts.
"""
from __future__ import annotations

from typing import Literal

import h3
from fastapi import HTTPException, Query

from .config import sensitive_categories, thresholds
from .geo import commissionerate_of, enrich
from .models import DATA_LABELS, Alert, Event

View = Literal["police", "public"]
CHECK_TITLES = {"origin": "Origin", "break_the_alert": "Break-the-alert", "crime_or_crackdown": "Crime or crackdown",
                "coverage": "Coverage", "freshness_and_corrections": "Freshness and corrections",
                "audience": "Audience", "review": "Review"}


def view_param(view: View = Query("public", description="police | public (prototype toggle; real auth is roadmap)")) -> str:
    return view


def require_police(view: str) -> None:
    if view != "police":
        raise HTTPException(403, "police view only")


def label_text(data_label: str | None) -> str:
    return DATA_LABELS.get(data_label or "", data_label or "")


def _coarse(lat, lng):
    if lat is None or lng is None:
        return None, None, None
    cell = h3.latlng_to_cell(lat, lng, thresholds()["h3"]["public_resolution"])
    clat, clng = h3.cell_to_latlng(cell)
    return round(clat, 4), round(clng, 4), cell


def event_out(e: Event, view: str, with_sources: bool = False) -> dict:
    if e.crime_type in sensitive_categories():
        raise ValueError("sensitive event must never be serialised")
    geo = enrich(e.location_name, e.police_station, e.commissionerate, e.lat, e.lng, e.geo_precision, e.h3_cell)
    km = e.kind_mix or {}
    d = {
        "event_id": e.event_id, "crime_type": e.crime_type, "kind": e.kind, "summary": e.summary,
        "incident_date": e.incident_date, "commissionerate": e.commissionerate,
        "evidence_label": e.evidence_label, "independent_origins": e.independent_origins,
        "report_count": e.report_count, "kind_mix": {"incident": km.get("incident", 0), "enforcement": km.get("enforcement", 0)},
        "trust_reasons": list(e.trust_reasons or []), "has_denial": e.has_denial,
        "card_line": f"{e.report_count} report{'s' if e.report_count != 1 else ''}, "
                     f"{e.independent_origins} independent source{'s' if e.independent_origins != 1 else ''}",
        "data_label": e.data_label, "data_label_text": label_text(e.data_label), "is_mock": e.data_label == "MOCK",
        "derived_from": ("news-derived, not official" if e.data_label in ("live", "MOCK", "replayed_news")
                         else label_text(e.data_label)),
        "geo_source": geo["geo_source"],
    }
    if view == "police":
        d.update(lat=geo["lat"], lng=geo["lng"], geo_precision=geo["geo_precision"], h3_cell=geo["h3_cell"],
                 location_name=e.location_name, police_station=e.police_station,
                 origin_publishers=list(e.origin_publishers or []))
    else:
        lat, lng, cell = _coarse(geo["lat"], geo["lng"])
        d.update(lat=lat, lng=lng, geo_precision="area", h3_cell=cell)
    if with_sources:
        d["sources"] = list(e.sources or [])
    return d


def alert_out(a: Alert, view: str, reviews: list | None = None) -> dict:
    from .review_state import state

    reviews = reviews or []
    st = state(a, reviews)
    latest = st["latest_review"]
    checks = [{"check": c.get("check") or c.get("name"), "title": CHECK_TITLES.get(c.get("check") or c.get("name"), c.get("check")),
               "status": c.get("status"), "detail": c.get("detail", "")} for c in (a.checks or [])]
    # The officer review is shown as the last step; it comes from the reviews table, never from the alert row.
    checks.append({"check": "review", "title": "Review", "status": latest.decision if latest else "pending",
                   "detail": f"{latest.reviewer}: {latest.reason}" if latest else "awaiting officer decision with a recorded reason"})
    comm = commissionerate_of(a.area)
    base = {"alert_id": a.alert_id, "crime_type": a.crime_type, "week_start": a.week_start, "status": st["status"],
            "commissionerate": comm, "data_label": a.data_label, "data_label_text": label_text(a.data_label),
            "is_mock": a.data_label == "MOCK", "created_at": a.created_at}
    if view == "public":
        return {**base, "wording": "Rise in reported incidents in this area", "area": comm or a.area,
                "checks": [{"title": c["title"], "status": c["status"]} for c in checks]}
    return {**base, "area": a.area, "observed": a.observed, "baseline": a.baseline, "p_value": a.p_value,
            "event_ids": list(a.event_ids or []), "audience": st["audience"], "passport_status": a.passport_status,
            "held": a.passport_status == "held", "flags": list(a.flags or []), "checks": checks,
            "reviews": [{"decision": r.decision, "reason": r.reason, "reviewer": r.reviewer,
                         "publish_public": r.publish_public, "at": r.created_at} for r in reviews]}
