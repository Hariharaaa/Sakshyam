from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import sensitive_categories
from ..db import get_db
from ..models import MOCK, Event
from ..views import event_out, view_param

router = APIRouter(prefix="/events", tags=["events"])


@router.get("")
def list_events(
    view: str = Depends(view_param),
    crime_type: str | None = Query("narcotics"),
    commissionerate: str | None = None,
    police_station: str | None = Query(None, description="police view only"),
    start: date | None = None,
    end: date | None = None,
    labels: list[str] | None = Query(None, description="filter by evidence label"),
    show_unverified: bool = Query(False, description="include Unverified and Debunked (off by default)"),
    include_mock: bool = True,
    limit: int = Query(500, le=5000),
    db: Session = Depends(get_db),
):
    q = select(Event).where(Event.crime_type.notin_(sensitive_categories()))
    if crime_type:
        q = q.where(Event.crime_type == crime_type)
    if commissionerate:
        q = q.where(Event.commissionerate == commissionerate)
    if police_station and view == "police":
        q = q.where(Event.police_station == police_station)
    if start:
        q = q.where(Event.incident_date >= start)
    if end:
        q = q.where(Event.incident_date <= end)
    if labels:
        q = q.where(Event.evidence_label.in_(labels))
    elif not show_unverified:
        q = q.where(Event.evidence_label.notin_(["Unverified", "Debunked"]))
    if not include_mock:
        q = q.where(Event.data_label != MOCK)
    events = db.scalars(q.order_by(Event.incident_date.desc()).limit(limit)).all()
    return {"view": view, "count": len(events), "events": [event_out(e, view) for e in events]}


@router.get("/{event_id}")
def get_event(event_id: str, view: str = Depends(view_param), db: Session = Depends(get_db)):
    e = db.get(Event, event_id)
    if e is None or e.crime_type in sensitive_categories():
        raise HTTPException(404, "event not found")
    return event_out(e, view, with_sources=True)
