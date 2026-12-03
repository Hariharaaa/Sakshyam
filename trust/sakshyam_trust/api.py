"""FastAPI router for Harish Ram S's app:  app.include_router(sakshyam_trust.api.router)

POST /trust/passport re-runs the Alert Passport, e.g. when a reviewer opens an alert.
"""
from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from .passport import run_passport

router = APIRouter(prefix="/trust", tags=["trust"])


class PassportRequest(BaseModel):
    alert: dict          # {alert_id, area, crime_type, week_start, baseline}
    events: list[dict]   # events rows for that area and week
    history: dict = {}   # {usual_enforcement_share, usual_weekly_records, usual_records_per_event}
    as_of: date | None = None


@router.post("/passport")
def passport(req: PassportRequest) -> dict:
    return run_passport(req.alert, req.events, req.history, req.as_of)
