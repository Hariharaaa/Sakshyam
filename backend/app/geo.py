"""Serve-time geo enrichment.

The trust pipeline's events may arrive without coordinates (geocoding is Guruyugan's stage and is not yet
wired into that pipeline). So that the map is never blank, the API fills missing lat/lng AT READ TIME,
marks the precision honestly, and never writes back to the trust tables.

Lookup order (first hit wins):
  1. coordinates already on the event (from the pipeline)
  2. Guruyugan's OpenStreetMap place list (analytics/analytics/places.csv): locality, then police station
  3. the backend's placeholder gazetteer (config/gazetteer.yaml)
  4. commissionerate centre (district precision)
Map data from places.csv: (c) OpenStreetMap contributors, ODbL. Show that credit wherever it is used.
"""
from __future__ import annotations

import csv
import os
import re
from functools import lru_cache
from pathlib import Path

from .config import BACKEND_DIR, gazetteer
from .pipeline.locate import h3_cell

OSM_CREDIT = "(c) OpenStreetMap contributors (ODbL)"
PLACES_CSV = Path(os.getenv("ANALYTICS_PLACES_CSV", BACKEND_DIR.parent / "analytics" / "analytics" / "places.csv"))


def _key(s: str | None) -> str:
    s = (s or "").lower()
    s = re.sub(r"\b(police station|police stn|p\.?s\.?)\s*$", "", s.strip())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s)).strip()


@lru_cache
def _osm():
    """{key: (lat, lng)} for localities and police stations with a confirmed point ('ok')."""
    locs, stations = {}, {}
    if not PLACES_CSV.exists():
        return locs, stations
    with open(PLACES_CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("match_status") != "ok" or not r.get("lat") or not r.get("lng"):
                continue
            pt = (float(r["lat"]), float(r["lng"]))
            (stations if r["type"] == "police_station" else locs if r["type"] == "locality" else {}).setdefault(
                _key(r["key"]), pt)
    return locs, stations


@lru_cache
def _index():
    gz = gazetteer()
    by_loc, by_station = {}, {}
    for loc in gz.get("localities", []):
        for name in [loc["name"], *loc["aliases"]]:
            by_loc.setdefault(_key(name), loc)
        by_station.setdefault(_key(loc["police_station"]), loc)
    return by_loc, by_station, gz.get("commissionerates", {})


def _hit(lat, lng, precision, source):
    return {"lat": lat, "lng": lng, "geo_precision": precision, "h3_cell": h3_cell(lat, lng), "geo_source": source}


def enrich(location_name: str | None, police_station: str | None, commissionerate: str | None,
           lat: float | None = None, lng: float | None = None, geo_precision: str | None = None,
           h3: str | None = None) -> dict:
    if lat is not None and lng is not None:
        return {"lat": lat, "lng": lng, "geo_precision": geo_precision or "locality",
                "h3_cell": h3 or h3_cell(lat, lng), "geo_source": "pipeline"}
    osm_locs, osm_stations = _osm()
    by_loc, by_station, comms = _index()
    lk, sk = _key(location_name), _key(police_station)
    if lk and lk in osm_locs:
        return _hit(*osm_locs[lk], "locality", f"OSM place list (backend fill-in) {OSM_CREDIT}")
    if lk and lk in by_loc:
        return _hit(by_loc[lk]["lat"], by_loc[lk]["lng"], "locality", "gazetteer (backend fill-in)")
    if sk and sk in osm_stations:
        return _hit(*osm_stations[sk], "police_station", f"OSM place list (backend fill-in) {OSM_CREDIT}")
    if sk and sk in by_station:
        return _hit(by_station[sk]["lat"], by_station[sk]["lng"], "police_station", "gazetteer (backend fill-in)")
    c = comms.get(commissionerate or "")
    if c:
        return _hit(c["lat"], c["lng"], "district", "gazetteer (backend fill-in)")
    return {"lat": None, "lng": None, "geo_precision": None, "h3_cell": None, "geo_source": None}


def station_point(police_station: str | None) -> tuple[float, float] | None:
    _, osm_stations = _osm()
    _, by_station, _ = _index()
    k = _key(police_station)
    if k in osm_stations:
        return osm_stations[k]
    if k in by_station:
        return by_station[k]["lat"], by_station[k]["lng"]
    return None


def commissionerate_of(area: str | None) -> str | None:
    """Alerts may be keyed by station or commissionerate; return the commissionerate either way."""
    if not area:
        return None
    _, by_station, comms = _index()
    if area in comms:
        return area
    loc = by_station.get(_key(area))
    return loc["commissionerate"] if loc else None
