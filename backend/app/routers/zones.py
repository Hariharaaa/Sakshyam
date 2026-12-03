from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import changelog
from ..config import sensitive_categories
from ..auth import require_admin
from ..backend_store import push_in_background
from ..db import get_db
from ..models import Alert, WatchZone
from ..geo import commissionerate_of
from ..review_state import reviews_for, state
from ..views import alert_out, view_param

router = APIRouter(prefix="/watch_zones", tags=["followed zones"])


class ZoneIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    area: str = Field(..., description="police station (e.g. 'Gachibowli PS') or commissionerate")
    crime_types: list[str] = ["narcotics"]


def _zone(z: WatchZone) -> dict:
    return {"id": z.id, "name": z.name, "area": z.area, "crime_types": z.crime_types, "view": z.view}


@router.get("")
def list_zones(view: str = Depends(view_param), db: Session = Depends(get_db)):
    return [_zone(z) for z in db.scalars(select(WatchZone).where(WatchZone.view == view)).all()]


@router.post("", status_code=201)
def create_zone(body: ZoneIn, view: str = Depends(view_param), db: Session = Depends(get_db)):
    bad = set(body.crime_types) & sensitive_categories()
    if bad:
        raise HTTPException(400, f"sensitive categories cannot be followed: {sorted(bad)}")
    z = WatchZone(name=body.name, area=body.area, crime_types=body.crime_types, view=view)
    db.add(z)
    db.flush()
    changelog.append(db, view, "watch_zone_created", "watch_zone", str(z.id), _zone(z))
    db.commit()
    push_in_background()
    return _zone(z)


@router.delete("/{zone_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_zone(zone_id: int, db: Session = Depends(get_db)):
    z = db.get(WatchZone, zone_id)
    if z is None:
        raise HTTPException(404)
    changelog.append(db, z.view, "watch_zone_deleted", "watch_zone", str(z.id), _zone(z))
    db.delete(z)
    db.commit()
    push_in_background()


@router.get("/{zone_id}/alerts")
def zone_alerts(zone_id: int, db: Session = Depends(get_db)):
    """In-app notifications: ONLY approved alerts reach followed zones."""
    z = db.get(WatchZone, zone_id)
    if z is None:
        raise HTTPException(404)
    # A zone follows its own area and the commissionerate it sits in (trust alerts are commissionerate-level).
    zone_areas = {z.area, commissionerate_of(z.area)} - {None}
    alerts = [a for a in db.scalars(select(Alert).where(Alert.crime_type.in_(z.crime_types))
                                    .order_by(Alert.created_at.desc())).all()
              if a.area in zone_areas or commissionerate_of(a.area) == z.area]
    revs = reviews_for(db, [a.alert_id for a in alerts])
    out = []
    for a in alerts:
        st = state(a, revs[a.alert_id])
        if st["status"] == "approved" and (z.view == "police" or st["audience"] == "public"):
            out.append(alert_out(a, z.view, revs[a.alert_id]))
    return {"zone": _zone(z), "alerts": out}
