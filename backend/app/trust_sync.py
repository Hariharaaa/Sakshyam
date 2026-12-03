"""Mirror the trust pipeline's tables from the teammate's Supabase project over REST (read only).

Source of truth: reports, events, event_sources, alerts in the teammate's Supabase project
(row-level security on, no policies -> only the service-role key can read). This module reads them with
the service-role key, server side, and replaces the backend's local read-only copy. It NEVER writes to
Supabase. The service-role key never leaves the backend.

All four tables are fetched first; the local copy is replaced only if every fetch succeeded, in one
transaction, so a network failure leaves the previous copy intact.
"""
from __future__ import annotations

import logging
from datetime import date, datetime

import httpx
from sqlalchemy import Date, DateTime, delete
from sqlalchemy.orm import Session

from . import changelog
from .config import sensitive_categories, settings, supabase_auth_headers
from .models import Alert, Event, EventSource, Report, utcnow

log = logging.getLogger("sakshyam.trust_sync")
PAGE = 1000
MODELS = [Report, Event, EventSource, Alert]  # embedding column is never requested
status: dict = {"last_ok_at": None, "last_error": None, "counts": None}


def _headers() -> dict:
    key = settings.supabase_service_role_key
    return {**supabase_auth_headers(key), "Accept": "application/json"}


def _fetch(client: httpx.Client, model) -> list[dict]:
    # reports: explicit columns (never pull the 384-dim embedding). Other tables: "*" so columns the trust
    # pipeline adds later (e.g. alerts.history / as_of) are picked up, and missing ones don't break the sync.
    cols = ",".join(c.name for c in model.__table__.columns) if model is Report else "*"
    url = f"{settings.supabase_url.rstrip('/')}/rest/v1/{model.__tablename__}"
    rows, start = [], 0
    while True:
        r = client.get(url, params={"select": cols}, headers={**_headers(), "Range-Unit": "items",
                                                              "Range": f"{start}-{start + PAGE - 1}"})
        r.raise_for_status()
        batch = r.json()
        rows.extend(batch)
        if len(batch) < PAGE:
            return rows
        start += PAGE


def _coerce(model, row: dict) -> dict:
    out = {}
    for col in model.__table__.columns:
        v = row.get(col.name)
        if v is not None and isinstance(col.type, DateTime) and isinstance(v, str):
            v = datetime.fromisoformat(v.replace("Z", "+00:00"))
        elif v is not None and isinstance(col.type, Date) and isinstance(v, str):
            v = date.fromisoformat(v[:10])
        out[col.name] = v
    return out


def sync(db: Session, actor: str = "trust_sync") -> dict:
    if settings.trust_mode != "mirror":
        return {"skipped": f"trust_mode is '{settings.trust_mode}', not 'mirror'"}
    try:
        with httpx.Client(timeout=30) as client:
            fetched = {m: _fetch(client, m) for m in MODELS}
    except Exception as e:  # keep the previous copy
        status["last_error"] = f"{type(e).__name__}: {e}"[:300]
        log.warning("trust sync failed: %s", status["last_error"])
        return {"ok": False, "error": status["last_error"]}

    sensitive = sensitive_categories()
    dropped = 0
    reports = [r for r in fetched[Report] if r.get("crime_type") not in sensitive]
    events = [e for e in fetched[Event] if e.get("crime_type") not in sensitive]
    alerts = [a for a in fetched[Alert] if a.get("crime_type") not in sensitive]
    dropped = (len(fetched[Report]) - len(reports)) + (len(fetched[Event]) - len(events)) + (len(fetched[Alert]) - len(alerts))
    ev_ids, rep_ids = {e["event_id"] for e in events}, {r["report_id"] for r in reports}
    links = [l for l in fetched[EventSource] if l["event_id"] in ev_ids and l["report_id"] in rep_ids]

    for m in (EventSource, Alert, Event, Report):
        db.execute(delete(m))
    db.add_all([Report(**_coerce(Report, r)) for r in reports])
    db.add_all([Event(**_coerce(Event, e)) for e in events])
    db.flush()
    db.add_all([EventSource(**_coerce(EventSource, l)) for l in links])
    db.add_all([Alert(**_coerce(Alert, a)) for a in alerts])
    counts = {"reports": len(reports), "events": len(events), "event_sources": len(links), "alerts": len(alerts),
              "dropped_sensitive": dropped}
    if counts != status["counts"]:
        changelog.append(db, actor, "trust_mirror_synced", "system", "trust_tables", counts)
    db.commit()
    status.update(last_ok_at=utcnow(), last_error=None, counts=counts)
    return {"ok": True, **counts}
