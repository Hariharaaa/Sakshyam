"""An alert's displayed status = latest officer decision (reviews table) if any, else the Passport status.

The Passport (trust pipeline) owns `alerts` and may re-write it on every run; it only ever says
"held" or "needs_review". Officer decisions live in `reviews` and always win.
"""
from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Alert, Review

DECIDED = {"approve": "approved", "reject": "rejected", "hold": "on_hold"}
PENDING = {"pending_review", "needs_review"}  # ours / trust team's name for the same thing


def reviews_for(db: Session, alert_ids: list[str]) -> dict[str, list[Review]]:
    out: dict[str, list[Review]] = defaultdict(list)
    if alert_ids:
        for r in db.scalars(select(Review).where(Review.alert_id.in_(alert_ids)).order_by(Review.created_at, Review.id)):
            out[r.alert_id].append(r)
    return out


def state(alert: Alert, reviews: list[Review]) -> dict:
    """{'status', 'audience', 'passport_status', 'latest_review'}"""
    passport_status = "held" if alert.passport_status == "held" else "pending_review"
    latest = reviews[-1] if reviews else None
    if latest is None:
        return {"status": passport_status, "audience": "police", "passport_status": passport_status, "latest_review": None}
    status = DECIDED[latest.decision]
    audience = "public" if latest.decision == "approve" and latest.publish_public else "police"
    return {"status": status, "audience": audience, "passport_status": passport_status, "latest_review": latest}


def is_final(alert: Alert, reviews: list[Review]) -> bool:
    return state(alert, reviews)["status"] in ("approved", "rejected")
