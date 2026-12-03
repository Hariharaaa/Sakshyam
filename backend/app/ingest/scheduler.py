"""In-process jobs (APScheduler):
  - ingest + pipeline/export every INGEST_INTERVAL_MINUTES (INGEST_ENABLED=true)
  - trust-table mirror sync every TRUST_SYNC_MINUTES (trust_mode == mirror)
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.background import BackgroundScheduler

from ..config import settings
from ..db import SessionLocal
from ..models import utcnow
from ..pipeline.runner import run_all
from .fetchers import ingest_all

log = logging.getLogger("sakshyam.scheduler")
_scheduler: BackgroundScheduler | None = None
last_run: dict = {}


def _summary(ingest: dict) -> dict:
    """Totals across sources, plus which sources failed this run."""
    tot = {"new": 0, "duplicate": 0, "dropped_sensitive": 0, "not_crime": 0}
    failed = []
    for name, c in ingest.items():
        if "error" in c:
            failed.append(name)
            continue
        for k in tot:
            tot[k] += c.get(k, 0)
    return {**tot, "sources_ok": len(ingest) - len(failed), "sources_failed": failed}


def ingest_and_process() -> dict:
    """One automatic collection run: fetch feeds -> filter -> store -> (trust mode) export JSONL for the
    trust pipeline, or (local mode) run the stand-in pipeline. Never raises: a failed run is recorded and the
    next run tries again."""
    from .. import changelog

    started = utcnow()
    db = SessionLocal()
    try:
        ingest = ingest_all(db)
        pipeline = run_all(db)
        summary = _summary(ingest)
        exported = (pipeline.get("export") or {}).get("exported", 0)
        changelog.append(db, "scheduler", "collection_run", "system", "ingest",
                         {**summary, "exported": exported, "export_file": (pipeline.get("export") or {}).get("path")})
        db.commit()
        result = {"ok": True, "started_at": started, "finished_at": utcnow(), "summary": summary,
                  "pipeline": pipeline, "sources": ingest}
        log.info("collection run: %s new, %s exported, %s sources failed",
                 summary["new"], exported, len(summary["sources_failed"]))
    except Exception as e:
        db.rollback()
        log.exception("scheduled collection run failed")
        result = {"ok": False, "started_at": started, "finished_at": utcnow(), "error": f"{type(e).__name__}: {e}"[:500]}
    finally:
        db.close()
    last_run.clear()
    last_run.update(result)
    return result


def mirror_trust_tables() -> dict:
    from ..trust_sync import sync

    db = SessionLocal()
    try:
        return sync(db)
    finally:
        db.close()


def push_backend_tables() -> dict:
    from ..backend_store import push

    db = SessionLocal()
    try:
        return push(db)
    finally:
        db.close()


def start() -> None:
    global _scheduler
    from ..backend_store import enabled as store_enabled

    mirror = settings.trust_mode == "mirror"
    store = store_enabled()
    if _scheduler or not (settings.ingest_enabled or mirror or store):
        return
    _scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
    if settings.ingest_enabled:
        first = datetime.now(timezone.utc) + timedelta(seconds=settings.ingest_first_run_seconds)
        _scheduler.add_job(ingest_and_process, "interval", minutes=settings.ingest_interval_minutes,
                           id="ingest", max_instances=1, coalesce=True, next_run_time=first)
        log.info("collection every %s min, first run in %ss", settings.ingest_interval_minutes,
                 settings.ingest_first_run_seconds)
    if mirror:
        _scheduler.add_job(mirror_trust_tables, "interval", minutes=settings.trust_sync_minutes,
                           id="trust_sync", max_instances=1, coalesce=True)
        log.info("trust mirror sync every %s min", settings.trust_sync_minutes)
    if store:
        _scheduler.add_job(push_backend_tables, "interval", minutes=settings.store_push_minutes,
                           id="store_push", max_instances=1, coalesce=True)
        log.info("backend tables pushed to Supabase every %s min", settings.store_push_minutes)
    _scheduler.start()


def stop() -> None:
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
