"""Export collected records as JSONL for the trust pipeline (sakshyam_trust), one record per line:

    {"id", "publisher", "source_type", "url", "published_at" (ISO 8601), "title", "text", "data_label"}

data_label: replayed_official for real records, MOCK for made-up data, live for fresh news.
The trust pipeline never stores raw text; the backend deletes its copy after export unless
RAW_TEXT_KEEP_DAYS > 0 (then a cleanup removes it after that many days). The title is cleared together
with the text: headlines carry people's names.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import BACKEND_DIR, settings
from ..models import Article, utcnow

OUTBOX = BACKEND_DIR / "data" / "outbox"


IST = timezone(timedelta(hours=5, minutes=30))


def ist(dt: datetime) -> str:
    """Same instant, written in India Standard Time (+05:30) as the trust pipeline expects.
    Stored times are UTC; a naive value (SQLite) is treated as UTC."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST).isoformat()


def record(a: Article) -> dict:
    return {"id": a.record_id, "publisher": a.outlet, "source_type": a.source_type, "url": a.url,
            "published_at": ist(a.published_at or a.fetched_at), "title": a.title,
            "text": a.raw_text or "", "data_label": a.data_label}


def export_jsonl(db: Session, path: str | Path | None = None, include_exported: bool = False,
                 english_only: bool = True) -> dict:
    q = select(Article).where(Article.raw_text.is_not(None))
    if not include_exported:
        q = q.where(Article.status == "new")
    rows = db.scalars(q.order_by(Article.published_at)).all()
    if english_only:  # trust pipeline is English-only for now: skip mostly non-Latin text
        rows = [a for a in rows if _mostly_latin(f"{a.title or ''} {a.raw_text or ''}")]
    if not rows:
        return {"exported": 0, "path": None}
    OUTBOX.mkdir(parents=True, exist_ok=True)
    out = Path(path) if path else OUTBOX / f"records_{utcnow():%Y%m%dT%H%M%S}.jsonl"
    tmp = out.with_name(out.name + ".partial")
    # 1) write to a temporary file, 2) mark records exported + clear text, 3) only then publish the file.
    # A failure at any step leaves either nothing published or nothing cleared, never half of each.
    with open(tmp, "w", encoding="utf-8") as f:
        for a in rows:
            f.write(json.dumps(record(a), ensure_ascii=False) + "\n")
    try:
        now = utcnow()
        for a in rows:
            a.status, a.exported_at = "exported", now
            if settings.raw_text_keep_days <= 0:
                a.raw_text, a.title = None, None
        db.commit()
    except Exception:
        db.rollback()
        tmp.unlink(missing_ok=True)
        raise
    tmp.replace(out)
    return {"exported": len(rows), "path": str(out)}


def purge_raw_text(db: Session) -> int:
    """Delete kept raw text older than RAW_TEXT_KEEP_DAYS after export."""
    cutoff = utcnow() - timedelta(days=max(settings.raw_text_keep_days, 0))
    rows = db.scalars(select(Article).where(Article.raw_text.is_not(None), Article.exported_at.is_not(None),
                                            Article.exported_at < cutoff)).all()
    for a in rows:
        a.raw_text, a.title = None, None
    db.commit()
    return len(rows)


def _mostly_latin(s: str) -> bool:
    letters = [c for c in s if c.isalpha()]
    return not letters or sum(1 for c in letters if c.isascii()) / len(letters) >= 0.8
