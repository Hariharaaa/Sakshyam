"""Re-downloads the OpenStreetMap places for the rectangles in settings_draft.toml.

    python3 analytics/fetch_osm.py              shows the query only (no internet)
    python3 analytics/fetch_osm.py --download   downloads and replaces the saved response
Then run:  python3 analytics/build_places.py

Data (c) OpenStreetMap contributors, ODbL. Run rarely: the server is a shared free service.
"""
import json, sys, tomllib, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLACE_TYPES = "city|town|suburb|neighbourhood|quarter|village"


def build_query(boxes, station_boxes=None):
    station_boxes = station_boxes or boxes
    if not boxes:
        raise ValueError("geo.search_boxes is empty")
    for south, west, north, east in list(boxes) + list(station_boxes):
        if not (-90 <= south < north <= 90 and -180 <= west < east <= 180):
            raise ValueError(f"bad rectangle: {[south, west, north, east]}")
    text = lambda box: ",".join(f"{v:.2f}" for v in box)
    parts = [f'node["place"~"^({PLACE_TYPES})$"]({text(b)});' for b in boxes]
    parts += [f'nwr["amenity"="police"]({text(b)});' for b in station_boxes]
    return f"[out:json][timeout:90];({''.join(parts)});out center tags;"


def main():
    with open(HERE / "settings_draft.toml", "rb") as f:
        geo = tomllib.load(f)["geo"]
    query = build_query(geo["search_boxes"], geo["station_search_boxes"])
    if "--download" not in sys.argv:
        print(query)
        print("\nNothing downloaded. Add --download to fetch.")
        return
    request = urllib.request.Request(
        "https://overpass-api.de/api/interpreter", data=urllib.parse.urlencode({"data": query}).encode(),
        headers={"User-Agent": "place-list-builder/0.1"})
    with urllib.request.urlopen(request, timeout=120) as response:
        body = response.read()
    reply = json.loads(body)
    if not reply.get("elements") or reply.get("remark"):  # a remark means the server hit a problem
        raise SystemExit("Empty or incomplete reply. The saved file was not changed.")
    (HERE / "osm_raw" / "overpass_places.json").write_bytes(body)
    print(len(reply["elements"]), "map items saved")


if __name__ == "__main__":
    main()
