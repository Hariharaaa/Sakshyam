"""Stage 3: Locate. Owner: Guruyugan Karthik. PLACEHOLDER using the config gazetteer only.

Contract:
    locate(location_text, police_station_text, district_text) -> dict | None
    {"lat", "lng", "geo_precision", "location_name", "police_station", "commissionerate", "h3_cell"}
TODO (owner): Nominatim fallback restricted to the Telangana bbox, cached, 1 req/s; Voronoi station areas.
"""
from __future__ import annotations

import re

import h3

from ..config import gazetteer, thresholds


def h3_cell(lat: float, lng: float, res: int | None = None) -> str:
    return h3.latlng_to_cell(lat, lng, res or thresholds()["h3"]["resolution"])


def in_telangana(lat: float, lng: float) -> bool:
    b = gazetteer()["telangana_bbox"]
    return b["min_lat"] <= lat <= b["max_lat"] and b["min_lng"] <= lng <= b["max_lng"]


def _match(text: str | None, aliases: list[str]) -> bool:
    if not text:
        return False
    t = text.lower()
    return any(re.search(rf"\b{re.escape(a)}\b", t) for a in aliases)


def locate(location_text: str | None, police_station_text: str | None, district_text: str | None) -> dict | None:
    gz = gazetteer()
    for loc in gz.get("localities", []):
        if _match(location_text, loc["aliases"]) or _match(police_station_text, loc["aliases"]):
            precision = "locality" if _match(location_text, loc["aliases"]) else "police_station"
            return {
                "lat": loc["lat"], "lng": loc["lng"], "geo_precision": precision,
                "location_name": loc["name"], "police_station": loc["police_station"],
                "commissionerate": loc["commissionerate"], "h3_cell": h3_cell(loc["lat"], loc["lng"]),
            }
    for name, aliases in gz.get("district_aliases", {}).items():
        if _match(district_text, aliases) or _match(location_text, aliases):
            c = gz["commissionerates"][name]
            return {
                "lat": c["lat"], "lng": c["lng"], "geo_precision": "district", "location_name": name,
                "police_station": None, "commissionerate": name, "h3_cell": h3_cell(c["lat"], c["lng"]),
            }
    return None
