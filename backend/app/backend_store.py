"""Durable copy of the backend's own 7 tables in the team's Supabase project (over REST, service-role key).

Design
  * The backend keeps working from its local database (fast, offline-tolerant, unchanged code paths).
  * Supabase holds the durable copy: every change is pushed (after each review / zone change, after ingest
    and export, and every minute as a safety net).
  * On startup the backend PULLS the tables from Supabase, so a restart or a fresh deploy keeps all reviews,
    followed zones, official figures and the change log. If Supabase is empty (first run) it pushes instead.
  * Append-only tables (reviews, change_log) are only ever INSERTED remotely, never updated or deleted, so
    they also satisfy database triggers that forbid UPDATE/DELETE.
  * Data minimisation: article TEXT and HEADLINES are never sent to Supabase; only metadata (outlet, url,
    dates, labels, status) is stored there.
"""
from __future__ import annotations

import logging
import threading
from datetime import date, datetime

import httpx
from sqlalchemy import Date, DateTime, delete, select
from sqlalchemy.orm import Session

from .config import settings, supabase_auth_headers
from .models import Area, Article, ChangeLog, OfficialStat, Review, Source, WatchZone, utcnow

log = logging.getLogger("sakshyam.backend_store")

# Parents before children (articles reference sources).
TABLES = [Source, Article, Area, OfficialStat, WatchZone, Review, ChangeLog]
APPEND_ONLY = {Review, ChangeLog}
BATCH = 200
_lock = threading.Lock()
status: dict = {"enabled": False, "last_push_at": None, "last_pull_at": None, "last_error": None, "pushed": None}


def enabled() -> bool:
    return (settings.backend_store == "supabase" and bool(settings.supabase_url)
            and bool(settings.supabase_service_role_key))


# ------------------------------------------------------------------ REST (thin; patched in tests)
def _headers(extra: dict | None = None) -> dict:
    key = settings.supabase_service_role_key
    return {**supabase_auth_headers(key), "Content-Type": "application/json", **(extra or {})}


def _url(table: str) -> str:
    return f"{settings.supabase_url.rstrip('/')}/rest/v1/{table}"


def _get_rows(table: str, select_cols: str = "*") -> list[dict]:
    rows, start = [], 0
    with httpx.Client(timeout=30) as c:
        while True:
            r = c.get(_url(table), params={"select": select_cols, "order": "id"},
                      headers=_headers({"Range-Unit": "items", "Range": f"{start}-{start + 999}"}))
            r.raise_for_status()
            batch = r.json()
            rows += batch
            if len(batch) < 1000:
                return rows
            start += 1000


def _write(table: str, rows: list[dict], upsert: bool) -> None:
    if not rows:
        return
    prefer = "resolution=merge-duplicates,return=minimal" if upsert else "resolution=ignore-duplicates,return=minimal"
    with httpx.Client(timeout=60) as c:
        for i in range(0, len(rows), BATCH):
            r = c.post(_url(table), json=rows[i:i + BATCH], headers=_headers({"Prefer": prefer}))
            if r.status_code >= 400:
                raise RuntimeError(f"{table}: HTTP {r.status_code} {r.text[:300]}")


def _delete_ids(table: str, ids: list[int]) -> None:
    with httpx.Client(timeout=30) as c:
        for i in range(0, len(ids), BATCH):
            chunk = ",".join(str(x) for x in ids[i:i + BATCH])
            r = c.delete(_url(table), params={"id": f"in.({chunk})"}, headers=_headers({"Prefer": "return=minimal"}))
            if r.status_code >= 400:
                raise RuntimeError(f"{table} delete: HTTP {r.status_code} {r.text[:300]}")


# ------------------------------------------------------------------ row conversion
def _to_json(v):
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, date):
        return v.isoformat()
    return v


def _row(obj) -> dict:
    d = {c.name: _to_json(getattr(obj, c.key)) for c in obj.__table__.columns}
    if isinstance(obj, Article):
        d["raw_text"] = None  # never stored remotely
        d["title"] = ""       # headlines carry names; "" also satisfies a NOT NULL title column
        d.pop("title_key", None)  # local-only column; not part of the Supabase table
    return d


def _from_json(model, row: dict) -> dict:
    out = {}
    for c in model.__table__.columns:
        v = row.get(c.name)
        if isinstance(v, str) and isinstance(c.type, DateTime):
            v = datetime.fromisoformat(v.replace("Z", "+00:00"))
        elif isinstance(v, str) and isinstance(c.type, Date):
            v = date.fromisoformat(v[:10])
        out[c.key] = v
    if model is Article and out.get("title") == "":
        out["title"] = None
    return out


# ------------------------------------------------------------------ push / pull
def push(db: Session) -> dict:
    """Make Supabase match the local tables. Append-only tables: insert missing rows only."""
    if not enabled():
        return {"skipped": "BACKEND_STORE is not 'supabase'"}
    if not _lock.acquire(blocking=False):
        return {"skipped": "a push is already running"}
    try:
        counts = {}
        for model in TABLES:
            t = model.__tablename__
            local = db.scalars(select(model).order_by(model.id)).all()
            remote_ids = {r["id"] for r in _get_rows(t, "id")}
            if model in APPEND_ONLY:
                new = [_row(o) for o in local if o.id not in remote_ids]
                _write(t, new, upsert=False)
                counts[t] = {"inserted": len(new)}
            else:
                _write(t, [_row(o) for o in local], upsert=True)
                gone = sorted(remote_ids - {o.id for o in local})
                if gone:
                    _delete_ids(t, gone)
                counts[t] = {"upserted": len(local), "deleted": len(gone)}
        status.update(last_push_at=utcnow(), last_error=None, pushed=counts)
        return {"ok": True, **counts}
    except Exception as e:
        status["last_error"] = f"push: {type(e).__name__}: {e}"[:400]
        log.warning("backend store push failed: %s", status["last_error"])
        return {"ok": False, "error": status["last_error"]}
    finally:
        _lock.release()


def pull(db: Session) -> dict:
    """Replace the local tables with Supabase's copy. If Supabase is empty, push the local data instead."""
    if not enabled():
        return {"skipped": "BACKEND_STORE is not 'supabase'"}
    try:
        fetched = {m: _get_rows(m.__tablename__) for m in TABLES}
    except Exception as e:  # keep the local copy
        status["last_error"] = f"pull: {type(e).__name__}: {e}"[:400]
        log.warning("backend store pull failed, keeping local data: %s", status["last_error"])
        return {"ok": False, "error": status["last_error"]}
    if not any(fetched.values()):
        log.info("Supabase backend tables are empty: first run, pushing local data")
        return {"first_run": True, **push(db)}
    # Keep local article text for records Supabase knows (remote never has it).
    # Keep local-only article fields (text, headline, fingerprint) for records Supabase knows.
    text_by_id = {a.id: (a.title, a.raw_text, a.title_key) for a in db.scalars(select(Article)).all()}
    for m in reversed(TABLES):
        db.execute(delete(m))
    for m in TABLES:
        objs = [m(**_from_json(m, r)) for r in fetched[m]]
        if m is Article:
            for o in objs:
                if o.id in text_by_id:
                    o.title, o.raw_text, o.title_key = text_by_id[o.id]
        db.add_all(objs)
        db.flush()
    db.commit()
    counts = {m.__tablename__: len(fetched[m]) for m in TABLES}
    status.update(last_pull_at=utcnow(), last_error=None)
    return {"ok": True, "pulled": counts}


def push_in_background() -> None:
    """Fire-and-forget push after a write (reviews, zones), so the request is not slowed down."""
    if not enabled():
        return

    def run():
        from .db import SessionLocal
        db = SessionLocal()
        try:
            push(db)
        finally:
            db.close()

    threading.Thread(target=run, daemon=True).start()
