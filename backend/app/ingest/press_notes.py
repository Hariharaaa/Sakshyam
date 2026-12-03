"""Dated police press notes (official source). Owner: Harish Ram S.

Every press note MUST carry its date (the date the note was issued). Notes are stored as articles with
source_type = "official_press_note" and published_at = that date, so detection, replay and the
"Officially confirmed" evidence label all use the real issue date, not the import time.

data_label (shared vocabulary with the trust pipeline):
  - "replayed_official" for historical real notes (older than LIVE_WINDOW_DAYS) -> "Replayed: official records, not live"
  - "live" for recent notes collected as they are issued
  - "MOCK" for made-up data
Sensitive-category notes (POCSO, domestic violence, sexual offences) are dropped before storage.
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Article, Source
from .fetchers import _clean, _store

LIVE_WINDOW_DAYS = 7
REQUIRED = ("date", "title", "text")


class PressNoteError(ValueError):
    pass


def _parse_date(raw) -> date:
    if isinstance(raw, date):
        return raw
    s = str(raw or "").strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise PressNoteError(f"unreadable date '{s}' (use YYYY-MM-DD)")


def _source(db: Session, issuer: str) -> Source:
    name = f"Press notes: {issuer}"
    src = db.scalars(select(Source).where(Source.name == name)).first()
    if src is None:
        src = Source(name=name, kind="press_note", url="manual", source_type="official_press_note")
        db.add(src)
        db.flush()
    return src


SOURCE_TYPES = {"news", "official_press_note", "official_statistics"}


def normalize(row: dict) -> dict:
    """Accept both our CSV/API shape and the trust team's JSONL shape:
    {"id", "publisher", "source_type", "url", "published_at": ISO datetime, "title", "text",
     "data_label": "replayed_official" | "MOCK"}"""
    r = dict(row)
    if "published_at" in r and not r.get("date"):
        raw = str(r["published_at"] or "").strip()
        try:
            r["published_dt"] = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            r["date"] = r["published_dt"].date()
        except ValueError:
            r["date"] = raw  # _parse_date will reject it with a clear message
    if r.get("publisher") and not r.get("issuer"):
        r["issuer"] = r["publisher"]
    if not r.get("url") and r.get("id"):
        r["url"] = f"press-note://{r['id']}"
    label = str(r.get("data_label") or "").strip()
    if label:
        if label.upper() == "MOCK":
            r["data_label"] = "MOCK"
        elif label in ("replayed_official", "replayed_news", "live"):
            r["data_label"] = label
        else:
            raise PressNoteError(f"unknown data_label '{label}' (use replayed_official or MOCK)")
    st = r.get("source_type") or "official_press_note"
    if st not in SOURCE_TYPES:
        raise PressNoteError(f"unknown source_type '{st}'")
    r["source_type"] = st
    return r


def import_press_notes(db: Session, rows: list[dict], data_origin: str | None = None) -> dict:
    """rows: [{date, title, text, issuer?, commissionerate?, url?}] or the JSONL shape (see normalize)."""
    today = date.today()
    out = {"new": 0, "duplicate": 0, "dropped_sensitive": 0, "rejected": 0, "errors": []}
    for i, row in enumerate(rows):
        try:
            row = normalize(row)
            missing = [k for k in REQUIRED if not str(row.get(k) or "").strip()]
            if missing:
                raise PressNoteError(f"missing {', '.join(missing)}")
            d = _parse_date(row["date"])
            if d > today + timedelta(days=1):
                raise PressNoteError(f"date {d} is in the future")
            issuer = (row.get("issuer") or "Police").strip()[:150]
            title, text = _clean(row["title"]), _clean(row["text"])
            url = (row.get("url") or "").strip() or (
                "press-note://" + hashlib.sha256(f"{issuer}|{d}|{title}".encode()).hexdigest()[:24])
            src = _source(db, issuer)
            origin = data_origin or row.get("data_label") or (
                "live" if (today - d).days <= LIVE_WINDOW_DAYS else "replayed_official")
            published = row.get("published_dt") or datetime.combine(d, datetime.min.time(), tzinfo=timezone.utc)
            res = _store(db, src, issuer, url, title, text, published, row["source_type"])
            if res == "new":
                db.flush()
                a = db.scalars(select(Article).where(Article.url == url)).one()
                a.data_label, a.outlet = origin, issuer
                if row.get("id"):
                    a.record_id = str(row["id"])[:100]  # keep the record's own id end to end
                a.commissionerate_hint = (row.get("commissionerate") or "").strip() or None
            out[res if res in out else "rejected"] += 1
        except PressNoteError as e:
            out["rejected"] += 1
            out["errors"].append({"row": i, "error": str(e)})
    db.commit()
    return out


def load_file(path: str | Path) -> list[dict]:
    p = Path(path)
    if p.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    if p.suffix.lower() == ".json":
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else data.get("press_notes", [])
    with open(p, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))
