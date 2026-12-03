from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import changelog
from ..auth import require_reviewer
from ..backend_store import push_in_background
from ..db import get_db
from ..models import Alert, Review
from ..passport_client import fresh_passport
from ..review_state import reviews_for, state
from ..views import alert_out, require_police, view_param

router = APIRouter(prefix="/alerts", tags=["alerts"])


def _with_state(db: Session, alerts: list[Alert]):
    revs = reviews_for(db, [a.alert_id for a in alerts])
    return [(a, revs[a.alert_id], state(a, revs[a.alert_id])) for a in alerts]


@router.get("")
def list_alerts(view: str = Depends(view_param), status: str | None = None, crime_type: str | None = None,
                db: Session = Depends(get_db)):
    q = select(Alert)
    if crime_type:
        q = q.where(Alert.crime_type == crime_type)
    rows = _with_state(db, db.scalars(q.order_by(Alert.created_at.desc())).all())
    if view == "public":  # public sees approved + published only
        rows = [r for r in rows if r[2]["status"] == "approved" and r[2]["audience"] == "public"]
    elif status:
        rows = [r for r in rows if r[2]["status"] == status]
    return {"view": view, "count": len(rows), "alerts": [alert_out(a, view, rv) for a, rv, _ in rows]}


@router.get("/review-queue")
def review_queue(view: str = Depends(view_param), db: Session = Depends(get_db)):
    """Police only. Pending first, then held (marked, not hidden), then reviewer-held."""
    require_police(view)
    order = {"pending_review": 0, "held": 1, "on_hold": 2}
    rows = [r for r in _with_state(db, db.scalars(select(Alert)).all()) if r[2]["status"] in order]
    rows.sort(key=lambda r: (order[r[2]["status"]], r[0].p_value))
    return {"count": len(rows), "alerts": [alert_out(a, "police", rv) for a, rv, _ in rows]}


@router.get("/{alert_id}")
def get_alert(alert_id: str, view: str = Depends(view_param), db: Session = Depends(get_db)):
    a = db.get(Alert, alert_id)
    if a is None:
        raise HTTPException(404, "alert not found")
    rv = reviews_for(db, [a.alert_id])[a.alert_id]
    st = state(a, rv)
    if view == "public" and (st["status"] != "approved" or st["audience"] != "public"):
        raise HTTPException(404, "alert not found")
    out = alert_out(a, view, rv)
    if view == "police":  # reviewer opened the alert: fresh Passport from the trust package, display only
        out["fresh_passport"] = fresh_passport(db, a)
    return out


class ReviewIn(BaseModel):
    decision: Literal["approve", "reject", "hold"]
    reason: str = Field(..., min_length=10, description="required: why the officer decided this")
    reviewer: str = Field(..., min_length=2, max_length=100, description="role label, e.g. 'SHO Gachibowli'")
    publish_public: bool = Field(False, description="on approve: also show a coarse public alert")


@router.post("/{alert_id}/review", dependencies=[Depends(require_reviewer)])
def review_alert(alert_id: str, body: ReviewIn, view: str = Depends(view_param), db: Session = Depends(get_db),
                 authorization: str | None = Header(None)):
    """Writes ONLY to `reviews` (append-only) and the change log. Never modifies the alert row.
    With a passkey session the reviewer is taken from the session (server-side), not from the request body."""
    require_police(view)
    from .passkeys import OFFICERS, session_from_header
    s = session_from_header(db, authorization)
    if s is not None:
        body.reviewer = OFFICERS[s.officer_id]["label"] + " [passkey]"
    a = db.get(Alert, alert_id)
    if a is None:
        raise HTTPException(404, "alert not found")
    rv = reviews_for(db, [a.alert_id])[a.alert_id]
    st = state(a, rv)
    if st["status"] in ("approved", "rejected"):
        raise HTTPException(409, f"already {st['status']}")
    if body.decision == "approve" and st["passport_status"] == "held":
        failed = [c.get("check") or c.get("name") for c in (a.checks or []) if c.get("status") == "fail"]
        raise HTTPException(409, f"held by failed Passport check(s): {', '.join(failed)}. Reject or hold instead.")
    review = Review(alert_id=a.alert_id, decision=body.decision, reason=body.reason.strip(), reviewer=body.reviewer.strip(),
                    publish_public=body.decision == "approve" and body.publish_public)
    db.add(review)
    db.flush()
    new = state(a, rv + [review])
    changelog.append(db, body.reviewer, f"review_{body.decision}", "alert", a.alert_id,
                     {"from": st["status"], "to": new["status"], "reason": body.reason, "audience": new["audience"]})
    db.commit()
    push_in_background()  # durable copy in Supabase
    return alert_out(a, "police", rv + [review])
