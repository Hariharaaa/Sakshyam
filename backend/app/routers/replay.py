"""Replay / backtest: play stored weeks one by one and record when an alert WOULD have fired.
Read-only: it never creates alerts. Owners of the analysis: Harishram B + Guruyugan Karthik."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import sensitive_categories
from ..db import get_db
from ..models import DATA_LABELS, Event
from ..pipeline import detect as det
from ..pipeline.passport import COUNTABLE
from ..pipeline.runner import weekly_counts

router = APIRouter(prefix="/replay", tags=["replay"])


@router.get("")
def replay(crime_type: str = "narcotics", police_station: str | None = None, weeks: int = Query(12, le=104),
           end: date | None = None, db: Session = Depends(get_db)):
    if crime_type in sensitive_categories():
        raise HTTPException(400, "sensitive categories are never replayed as alerts")
    end_week = det.week_start(end or date.today())
    first = end_week - timedelta(weeks=weeks - 1)
    q = select(Event).where(Event.crime_type == crime_type, Event.evidence_label.in_(COUNTABLE),
                            Event.incident_date >= first - timedelta(weeks=9))
    if police_station:
        q = q.where(Event.police_station == police_station)
    events = db.scalars(q).all()
    by_area = defaultdict(list)
    for e in events:
        if e.police_station:
            by_area[e.police_station].append(e)
    origins = {e.data_label for e in events}
    label = DATA_LABELS["MOCK"] if origins == {"MOCK"} else (
        DATA_LABELS["replayed_official"] if origins == {"replayed_official"} else "Replayed: stored past data, not live")
    timeline = []
    for area, evs in sorted(by_area.items()):
        wc = weekly_counts(evs)
        for i in range(weeks):
            w = first + timedelta(weeks=i)
            r = det.detect(wc, w)
            if r["is_candidate"]:
                timeline.append({"week_start": w, "area": area, "observed": r["observed"], "expected": r["expected"],
                                 "p_value": r["p_value"]})
    return {"label": label, "crime_type": crime_type, "from": first, "to": end_week,
            "would_have_alerted": sorted(timeline, key=lambda x: x["week_start"]),
            "note": "Compare these weeks with when the official review reported the rise to get lead time."}
