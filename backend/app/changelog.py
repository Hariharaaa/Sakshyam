"""Tamper-evident change log: hash(n) = sha256(prev_hash + canonical JSON of record n)."""
from __future__ import annotations

import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ChangeLog, utcnow

GENESIS = "0" * 64


def _digest(prev_hash: str, ts: str, actor: str, action: str, entity: str, entity_id: str, payload: dict) -> str:
    body = json.dumps(
        {"ts": ts, "actor": actor, "action": action, "entity": entity, "entity_id": entity_id, "payload": payload},
        sort_keys=True, separators=(",", ":"), default=str,
    )
    return hashlib.sha256((prev_hash + body).encode("utf-8")).hexdigest()


def _ts(dt) -> str:
    return dt.replace(tzinfo=None).isoformat(timespec="microseconds")


def append(db: Session, actor: str, action: str, entity: str, entity_id: str, payload: dict | None = None) -> ChangeLog:
    payload = payload or {}
    last = db.scalars(select(ChangeLog).order_by(ChangeLog.id.desc()).limit(1)).first()
    prev = last.hash if last else GENESIS
    ts = utcnow()
    row = ChangeLog(
        ts=ts, actor=actor, action=action, entity=entity, entity_id=str(entity_id), payload=payload,
        prev_hash=prev, hash=_digest(prev, _ts(ts), actor, action, entity, str(entity_id), payload),
    )
    db.add(row)
    db.flush()
    return row


def verify(db: Session) -> dict:
    prev = GENESIS
    rows = db.scalars(select(ChangeLog).order_by(ChangeLog.id)).all()
    for r in rows:
        expected = _digest(prev, _ts(r.ts), r.actor, r.action, r.entity, r.entity_id, r.payload)
        if r.prev_hash != prev or r.hash != expected:
            return {"valid": False, "records": len(rows), "broken_at_id": r.id}
        prev = r.hash
    return {"valid": True, "records": len(rows), "head": prev}
