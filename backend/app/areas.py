"""Load commissionerates, police stations and localities from the gazetteer config into `areas`."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import gazetteer
from .models import Area
from .pipeline.locate import h3_cell


def load_areas(db: Session) -> int:
    if db.scalars(select(Area.id).limit(1)).first():
        return 0
    gz = gazetteer()
    n = 0
    for name, c in gz["commissionerates"].items():
        db.add(Area(name=name, kind="commissionerate", commissionerate=name, lat=c["lat"], lng=c["lng"],
                    h3_cell=h3_cell(c["lat"], c["lng"]), active=c.get("active", True)))
        n += 1
    stations = {}
    for loc in gz["localities"]:
        db.add(Area(name=loc["name"], kind="locality", commissionerate=loc["commissionerate"],
                    police_station=loc["police_station"], lat=loc["lat"], lng=loc["lng"],
                    h3_cell=h3_cell(loc["lat"], loc["lng"])))
        stations.setdefault(loc["police_station"], loc)
        n += 1
    for ps, loc in stations.items():  # placeholder: station point = first locality it serves
        db.add(Area(name=ps, kind="police_station", commissionerate=loc["commissionerate"], police_station=ps,
                    lat=loc["lat"], lng=loc["lng"], h3_cell=h3_cell(loc["lat"], loc["lng"])))
        n += 1
    db.commit()
    return n
