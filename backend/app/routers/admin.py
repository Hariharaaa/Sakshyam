from __future__ import annotations

import datetime as dt
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import changelog
from ..auth import require_admin
from ..db import SessionLocal, get_db
from ..ingest import scheduler
from ..ingest.fetchers import gdelt_backfill, ingest_all
from ..ingest.export import export_jsonl
from ..ingest.press_notes import import_press_notes
from ..models import DATA_LABELS, Article, ChangeLog, Source
from ..pipeline import runner

router = APIRouter(tags=["admin"])


@router.post("/admin/ingest", dependencies=[Depends(require_admin)])
def run_ingest(db: Session = Depends(get_db)):
    """Fetch all feeds now, then run the pipeline (same job the 15-minute scheduler runs)."""
    return {"ingest": ingest_all(db), "pipeline": runner.run_all(db)}


@router.post("/admin/pipeline", dependencies=[Depends(require_admin)])
def run_pipeline(as_of: date | None = None, db: Session = Depends(get_db)):
    return {"extract": runner.process_articles(db), "merge": runner.merge_reports(db),
            "detect": runner.run_detection(db, as_of=as_of)}


def _backfill_job(months: int):
    db = SessionLocal()
    try:
        gdelt_backfill(db, months)
        runner.process_articles(db, limit=100000)
        runner.merge_reports(db)
    finally:
        db.close()


@router.post("/admin/backfill/gdelt", status_code=202, dependencies=[Depends(require_admin)])
def backfill(bg: BackgroundTasks, months: int = Query(6, ge=1, le=12)):
    bg.add_task(_backfill_job, months)
    return {"started": True, "months": months}


@router.post("/admin/export", dependencies=[Depends(require_admin)])
def export_records(include_exported: bool = False, db: Session = Depends(get_db)):
    """Write collected records (news + dated press notes) as JSONL for the trust pipeline."""
    res = export_jsonl(db, include_exported=include_exported)
    changelog.append(db, "api", "records_exported", "article", "batch", res)
    db.commit()
    return res


@router.post("/admin/trust/sync", dependencies=[Depends(require_admin)])
def trust_sync_now(db: Session = Depends(get_db)):
    """Refresh the read-only copy of reports/events/event_sources/alerts from the teammate's Supabase."""
    from ..trust_sync import sync
    return sync(db, actor="api")


@router.get("/admin/trust/status", dependencies=[Depends(require_admin)])
def trust_status():
    from ..config import settings
    from ..trust_sync import status
    return {"trust_mode": settings.trust_mode, "source": settings.supabase_url or None,
            "sync_every_minutes": settings.trust_sync_minutes, **status}


@router.post("/admin/store/push", dependencies=[Depends(require_admin)])
def store_push(db: Session = Depends(get_db)):
    """Copy the backend's 7 tables to Supabase now."""
    from ..backend_store import push
    return push(db)


@router.post("/admin/store/pull", dependencies=[Depends(require_admin)])
def store_pull(db: Session = Depends(get_db)):
    """Replace the local backend tables with Supabase's copy."""
    from ..backend_store import pull
    return pull(db)


@router.get("/admin/store/status", dependencies=[Depends(require_admin)])
def store_status():
    from ..backend_store import enabled, status
    from ..config import settings
    return {"backend_store": settings.backend_store, "enabled": enabled(), **status}


@router.get("/admin/sources", dependencies=[Depends(require_admin)])
def sources(db: Session = Depends(get_db)):
    return [{"name": s.name, "kind": s.kind, "source_type": s.source_type, "active": s.active,
             "last_ok_at": s.last_ok_at, "last_error": s.last_error, "consecutive_failures": s.consecutive_failures}
            for s in db.scalars(select(Source)).all()]


@router.get("/admin/last_run", dependencies=[Depends(require_admin)])
def last_run():
    return scheduler.last_run or {"note": "no scheduled run yet"}


class PressNoteIn(BaseModel):
    date: dt.date = Field(..., description="date the press note was issued (required)")
    title: str = Field(..., min_length=5)
    text: str = Field(..., min_length=10)
    issuer: str = "Police"
    commissionerate: str | None = None
    url: str | None = None


@router.post("/press_notes", status_code=201, dependencies=[Depends(require_admin)])
def add_press_notes(notes: list[PressNoteIn], process: bool = True, db: Session = Depends(get_db)):
    """Store dated police press notes. Historical notes are labelled 'Replayed: official records, not live'."""
    res = import_press_notes(db, [n.model_dump() for n in notes])
    if process:
        res["extract"] = runner.process_articles(db, limit=10000)
        res["merge"] = runner.merge_reports(db)
    changelog.append(db, "api", "press_notes_imported", "article", "batch",
                     {"new": res["new"], "rejected": res["rejected"]})
    db.commit()
    return res


@router.post("/press_notes/records", status_code=201, dependencies=[Depends(require_admin)])
def add_press_note_records(records: list[dict], process: bool = True, db: Session = Depends(get_db)):
    """Trust-team JSONL shape, one object per record:
    {id, publisher, source_type, url, published_at (ISO datetime), title, text, data_label: replayed_official|MOCK}"""
    res = import_press_notes(db, records)
    if process:
        res["extract"] = runner.process_articles(db, limit=10000)
        res["merge"] = runner.merge_reports(db)
    changelog.append(db, "api", "press_note_records_imported", "article", "batch",
                     {"new": res["new"], "rejected": res["rejected"]})
    db.commit()
    return res


@router.get("/press_notes")
def list_press_notes(limit: int = 200, db: Session = Depends(get_db)):
    rows = db.scalars(select(Article).where(Article.source_type == "official_press_note")
                      .order_by(Article.published_at.desc()).limit(limit)).all()
    return [{"id": a.id, "date": a.published_at.date() if a.published_at else None, "title": a.title or "(cleared after export)",
             "issuer": a.outlet, "status": a.status, "url": a.url,
             "data_label": a.data_label, "data_label_text": DATA_LABELS.get(a.data_label, a.data_label)} for a in rows]


@router.get("/changelog")
def get_changelog(limit: int = 100, db: Session = Depends(get_db)):
    rows = db.scalars(select(ChangeLog).order_by(ChangeLog.id.desc()).limit(limit)).all()
    return [{"id": r.id, "ts": r.ts, "actor": r.actor, "action": r.action, "entity": r.entity,
             "entity_id": r.entity_id, "payload": r.payload, "prev_hash": r.prev_hash, "hash": r.hash} for r in rows]


@router.get("/changelog/verify")
def verify_changelog(db: Session = Depends(get_db)):
    return changelog.verify(db)
