"""Fresh Alert Passport from the trust package (sakshyam_trust), for DISPLAY ONLY.

Agreed with the trust team:
  * Only this backend calls POST /trust/passport (their pipeline computes Passports itself).
  * Call it when a reviewer opens an alert; because it is called on every open, new events for that
    area and week (e.g. a denial) are reflected automatically.
  * Body = the alerts row (+ its history and as_of) and the events rows listed in event_ids.
  * The result is never written back to `alerts`; decisions stay in `reviews`.

The call runs in-process against the package's own router (no network, no key involved). If the package
is not installed, callers get {"available": False, ...} and the stored Passport is shown instead.
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import date, datetime
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Alert, Event

log = logging.getLogger("sakshyam.passport_client")
# No history yet -> send {} and let the package apply its own defaults (it cannot take None values).
DEFAULT_HISTORY: dict = {}


def trust_router():
    """The package's FastAPI router, or None if sakshyam_trust is not installed."""
    try:
        from sakshyam_trust.api import router  # type: ignore
        return router
    except Exception as e:  # ImportError or a broken install
        log.info("sakshyam_trust not available: %s", e)
        return None


@lru_cache
def _client():
    router = trust_router()
    if router is None:
        return None
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    mini = FastAPI()
    mini.include_router(router)
    return TestClient(mini)


def _jsonable(v):
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    return v


def _row(obj) -> dict:
    return {c.name: _jsonable(getattr(obj, c.key)) for c in obj.__table__.columns}


def build_body(alert: Alert, events: list[Event]) -> dict:
    body = {
        "alert": {"alert_id": alert.alert_id, "area": alert.area, "crime_type": alert.crime_type,
                  "week_start": _jsonable(alert.week_start), "baseline": alert.baseline},
        "events": [_row(e) for e in events],
        "history": alert.history or DEFAULT_HISTORY,
    }
    if alert.as_of is not None:
        body["as_of"] = _jsonable(alert.as_of)
    return body


_cache: dict[str, dict] = {}


def fresh_passport(db: Session, alert: Alert) -> dict:
    client = _client()
    if client is None:
        return {"available": False, "reason": "sakshyam_trust package not installed; showing the stored Passport"}
    ids = list(alert.event_ids or [])
    events = db.scalars(select(Event).where(Event.event_id.in_(ids))).all() if ids else []
    body = build_body(alert, events)
    key = hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()
    if key in _cache:  # same inputs -> same Passport; recomputed as soon as events change
        return _cache[key]
    try:
        r = client.post("/trust/passport", json=body)
    except Exception as e:
        return {"available": False, "reason": f"trust package error: {type(e).__name__}"}
    if r.status_code != 200:
        return {"available": False, "reason": f"/trust/passport returned {r.status_code}", "detail": r.text[:500]}
    out = {"available": True, "display_only": True, "computed_from_events": len(events), "passport": r.json()}
    _cache[key] = out
    return out
