from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import sensitive_categories, thresholds
from ..db import get_db
from ..models import Area, Event, OfficialStat
from ..pipeline.detect import week_start
from ..pipeline.passport import COUNTABLE
from ..views import view_param

router = APIRouter(tags=["trends and official comparison"])


def _stat(s: OfficialStat) -> dict:
    return {"id": s.id, "crime_type": s.crime_type, "area": s.area, "period_start": s.period_start,
            "period_end": s.period_end, "count": s.count, "source_name": s.source_name, "source_url": s.source_url,
            "verified": s.verified, "is_mock": s.is_mock, "notes": s.notes,
            "label": "MOCK: made-up figure" if s.is_mock else ("Official (verified)" if s.verified else "Official (pending verification)")}


@router.get("/official_stats")
def official_stats(crime_type: str = "narcotics", db: Session = Depends(get_db)):
    if crime_type in sensitive_categories():
        raise HTTPException(400, "use /protected for sensitive categories")
    rows = db.scalars(select(OfficialStat).where(OfficialStat.crime_type == crime_type)).all()
    return [_stat(s) for s in rows]


@router.get("/comparison")
def comparison(crime_type: str = "narcotics", db: Session = Depends(get_db)):
    """News-derived count vs official count per area and period -> coverage ratio. Disagreement is
    flagged for review, never treated as an accusation."""
    if crime_type in sensitive_categories():
        raise HTTPException(400, "sensitive categories have no news-derived counts")
    out = []
    for s in db.scalars(select(OfficialStat).where(OfficialStat.crime_type == crime_type)).all():
        q = select(Event).where(Event.crime_type == crime_type, Event.evidence_label.in_(COUNTABLE),
                                Event.incident_date.between(s.period_start, s.period_end))
        if s.area != "Telangana":
            q = q.where(Event.commissionerate == s.area)
        news = len(db.scalars(q).all())
        ratio = round(news / s.count, 3) if s.count else None
        out.append({**_stat(s), "news_derived_count": news, "coverage_ratio": ratio,
                    "flag": ("sharp disagreement - review" if ratio is not None and (ratio < 0.05 or ratio > 1.5) else None),
                    "note": "news-derived counts are a signal, not official data"})
    return out


@router.get("/trends")
def trends(crime_type: str = "narcotics", commissionerate: str | None = None, weeks: int = Query(12, le=104),
           view: str = Depends(view_param), db: Session = Depends(get_db)):
    if crime_type in sensitive_categories():
        raise HTTPException(400, "use /protected for sensitive categories")
    start = week_start(date.today()) - timedelta(weeks=weeks - 1)
    q = select(Event).where(Event.crime_type == crime_type, Event.incident_date >= start,
                            Event.evidence_label.in_(COUNTABLE))
    if commissionerate:
        q = q.where(Event.commissionerate == commissionerate)
    series: dict = defaultdict(lambda: {"total": 0, "incident": 0, "enforcement": 0})
    for e in db.scalars(q).all():
        w = series[week_start(e.incident_date)]
        w["total"] += 1
        w["enforcement" if e.is_enforcement_only else "incident"] += 1
    return {"crime_type": crime_type, "commissionerate": commissionerate, "label": "news-derived, not official",
            "weeks": [{"week_start": start + timedelta(weeks=i), **series[start + timedelta(weeks=i)]} for i in range(weeks)]}


@router.get("/coverage")
def coverage(weeks: int = 8, db: Session = Depends(get_db)):
    """Articles per week per commissionerate. Low means 'low data', never 'safe'."""
    min_per_week = thresholds()["passport"]["coverage_min_articles_per_week"]
    since = week_start(date.today()) - timedelta(weeks=weeks)
    counts: dict = defaultdict(int)
    for e in db.scalars(select(Event).where(Event.incident_date >= since)).all():
        counts[e.commissionerate] += e.report_count
    areas = db.scalars(select(Area).where(Area.kind == "commissionerate", Area.active.is_(True))).all()
    return [{"commissionerate": a.name, "h3_cell": a.h3_cell, "articles_per_week": round(counts[a.name] / weeks, 2),
             "low_data": counts[a.name] / weeks < min_per_week} for a in areas]


@router.get("/protected/{category}")
def protected(category: str, db: Session = Depends(get_db)):
    """POCSO / domestic violence: official aggregate totals only, by area and period. Small counts hidden.
    No news-based data, no place detail below area level, no alerts. Same output in both views."""
    if category not in sensitive_categories():
        raise HTTPException(400, f"not a protected category; choose from {sorted(sensitive_categories())}")
    k = thresholds()["privacy"]["small_count_threshold"]
    rows = db.scalars(select(OfficialStat).where(OfficialStat.crime_type == category)).all()
    return {"category": category, "small_count_threshold": k,
            "note": "Official aggregate totals only. No news-based alerts. Counts below the threshold are hidden.",
            "rows": [{"area": s.area, "period_start": s.period_start, "period_end": s.period_end,
                      "count": s.count if s.count >= k else None,
                      "display": str(s.count) if s.count >= k else f"hidden (<{k})",
                      "source_name": s.source_name, "is_mock": s.is_mock, "verified": s.verified} for s in rows]}


@router.get("/areas")
def areas(kind: str | None = None, db: Session = Depends(get_db)):
    q = select(Area)
    if kind:
        q = q.where(Area.kind == kind)
    return [{"name": a.name, "kind": a.kind, "commissionerate": a.commissionerate, "police_station": a.police_station,
             "lat": a.lat, "lng": a.lng, "h3_cell": a.h3_cell, "active": a.active} for a in db.scalars(q).all()]
