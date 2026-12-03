"""Turns the saved OpenStreetMap response into places.csv. Works offline.

Run from the project folder:  python3 analytics/build_places.py
"""
import csv, json, math, re
from collections import defaultdict
from pathlib import Path

from geocode import CITY_WORDS, GEO, norm, station_key

HERE = Path(__file__).resolve().parent
SAME_SPOT_KM = 1.0  # points with one name closer than this count as one place
JUNK = {"colony name", "phase 3"}
# Larger place types first. Used only when one name is mapped twice close together.
RANK = {"town": 4, "suburb": 3, "village": 2, "quarter": 2, "neighbourhood": 1}


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def main():
    elements = json.loads((HERE / "osm_raw" / "overpass_places.json").read_text(encoding="utf-8"))["elements"]
    found = defaultdict(list)  # (type, key) -> [(display name, (lat, lng), osm id)]
    for e in elements:
        tags = e.get("tags", {})
        point = e if "lat" in e else e.get("center")
        main_name = tags.get("name:en") or tags.get("name", "")
        if not point or not main_name:
            continue
        names = [main_name, tags.get("name", "")]
        for tag in ("alt_name", "alt_name:en", "old_name", "short_name"):
            names += tags.get(tag, "").split(";")
        police = tags.get("amenity") == "police"
        boxes = GEO["station_search_boxes" if police else "search_boxes"]
        if not any(s <= point["lat"] <= n and w <= point["lon"] <= e for s, w, n, e in boxes):
            continue
        keys = set()
        for n in names:
            key = station_key(n) if police else norm(n)
            if key and key not in JUNK:
                keys.add(key)
        for key in keys:
            if police:
                kind = "police_station"
            elif tags["place"] == "city" or key in CITY_WORDS:
                kind = "city"
            else:
                kind = "locality"
            found[(kind, key)].append((main_name, (point["lat"], point["lon"]), f"{e['type']}/{e['id']}",
                                       RANK.get(tags.get("place"), 0)))

    rows = []
    for (kind, key), hits in sorted(found.items()):
        points = [h[1] for h in hits]
        spread = max(km(a, b) for a in points for b in points)
        ambiguous = spread > SAME_SPOT_KM
        used = points
        if ambiguous and kind == "locality" and spread <= GEO["duplicate_mapping_max_km"]:
            top = max(h[3] for h in hits)
            largest = [h[1] for h in hits if h[3] == top]
            if len(largest) == 1:  # exactly one larger place type: treat the rest as the same place
                ambiguous, used = False, largest
        usable = kind != "city" and not ambiguous
        rows.append({
            "key": key, "name": hits[0][0], "type": kind,
            "lat": f"{sum(p[0] for p in used) / len(used):.6f}" if usable else "",
            "lng": f"{sum(p[1] for p in used) / len(used):.6f}" if usable else "",
            "match_status": "city_level_no_point" if kind == "city" else ("ambiguous_no_point" if ambiguous else "ok"),
            "police_area": "Unclear",  # OpenStreetMap does not settle this. A person must confirm it.
            "osm_ids": ";".join(sorted({h[2] for h in hits})),
            # For a repeated locality name only: where each one is. Never used as a map point.
            "candidates": ";".join(sorted(f"{a:.6f} {b:.6f}" for a, b in points))
            if ambiguous and kind == "locality" else "",
        })
    with open(HERE / "places.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    counts = defaultdict(int)
    for r in rows:
        counts[(r["type"], r["match_status"])] += 1
    print(len(rows), "names written:", dict(sorted(counts.items())))


if __name__ == "__main__":
    main()
