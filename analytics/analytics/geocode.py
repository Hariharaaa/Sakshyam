"""Offline geocoder. Adds lat, lng, geo_precision and h3_cell to a report dict.

Place data (c) OpenStreetMap contributors, ODbL.

Use after extraction and before events are built:
    places = load_places()
    for report in reports:
        add_location(report, places)

A point is added only for one clear locality or police station. Otherwise lat, lng
and h3_cell are None. These are place centre points, not the spot where anything happened.
"""
import csv, math, re, tomllib
from pathlib import Path

try:
    import h3  # optional; h3_cell stays None without it
except ImportError:
    h3 = None

HERE = Path(__file__).resolve().parent
with open(HERE / "settings_draft.toml", "rb") as _f:
    _SETTINGS = tomllib.load(_f)
GEO = _SETTINGS["geo"]
AREA_NAMES = {a["label"] for a in _SETTINGS["areas"]} | {"Outside"}
CITY_WORDS = set(GEO["city_level_names"])
COURT_WORDS = {"court", "courts", "jail", "prison"}


def norm(text):
    text = " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))
    return re.sub(r"\b([a-z]) (?=[a-z]\b)", r"\1", text)  # "L. B. Nagar" -> "lb nagar"


def station_key(text):
    """'Gachibowli PS' -> 'gachibowli'. Empty for traffic units, offices and unnamed stations."""
    t = norm(text)
    if re.search(r"\b(traffi\w*|office|booth|tower|training|head ?quarters|cell)\b", t):
        return ""
    t = re.sub(r"\b(police (station|strion)|ps|police)\b", " ", t)
    t = " ".join(t.split())
    return "" if t in {"", "old", "women", "station"} else t


def station_keys(text):
    """Keys to try, most exact first. Handles "Gachibowli Police Station, Cyberabad"."""
    full = station_key(text)
    if not full:  # unnamed, or a traffic unit or office
        return []
    keys = [full]
    for key in (full, station_key(text.split(",")[0])):
        words = key.split()
        while len(words) > 1 and words[-1] in CITY_WORDS | {"commissionerate", "district", "city"}:
            words.pop()
        keys += [key, " ".join(words)]
    return [k for k in dict.fromkeys(keys) if k]


def compact(key):
    """Ignore spacing only: "mir chowk" = "mirchowk"."""
    return key.replace(" ", "")


def _official_keys(name):
    """Keys for a station name as an official page writes it. Text in brackets is also tried."""
    forms = [name, re.sub(r"\(.*?\)", " ", name)]
    return {compact(k) for f in forms for k in station_keys(f + " PS")}


def official_station(text, places):
    """The official list entry for a police station text, or None."""
    for key in station_keys(text):
        entry = places["official"].get(compact(key))
        if entry:
            return entry
    return None


def _station_row(key, places):
    return places["police_station"].get(key) or places["station_compact"].get(compact(key))


def _rows(path):
    if not Path(path).exists():
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load_places(path=HERE / "places.csv", aliases=HERE / "spelling_aliases.csv",
                confirmations=HERE / "place_confirmations.csv",
                official=HERE / "official_stations.csv",
                renames=HERE / "official_station_renames.csv",
                unconfirmed=HERE / "cyberabad_stations_unconfirmed.csv"):
    """Police areas come from official station lists, or from rows a person confirmed.
    Aliases, and stations in the unconfirmed list, are used only after confirmed_by is filled.
    """
    places = {"locality": {}, "police_station": {}, "city": {}}
    for row in _rows(path):
        places[row["type"]][row["key"]] = row

    # A station mapped as "Raidurgam, Cyberabad" is also found as "Raidurgam".
    for key, row in list(places["police_station"].items()):
        for shorter in station_keys(key):
            places["police_station"].setdefault(shorter, row)

    places["official"] = {}
    checked = [r for r in _rows(unconfirmed) if (r.get("confirmed_by") or "").strip()]
    for row in _rows(official) + checked:
        who = (row.get("confirmed_by") or "").strip()
        label = f"station list confirmed by {who}: " if who else "official station list: "
        entry = {"police_area": row["police_area"], "name": row["station_as_written"],
                 "basis": label + row["source_url"]}
        for key in _official_keys(entry["name"]):
            other = places["official"].setdefault(key, entry)
            if other["police_area"] != entry["police_area"]:
                raise ValueError(f"station '{key}' is listed in two police areas")

    # Officially renamed stations: the old and new names are the same station.
    for row in _rows(renames):
        old, new = norm(row["old_name"]), norm(row["new_name"])
        entry = places["official"].get(compact(new))
        if entry:
            places["official"].setdefault(compact(old), entry)
        if old in places["police_station"]:
            places["police_station"].setdefault(new, places["police_station"][old])

    places["locality_compact"] = {}
    for key, row in places["locality"].items():
        places["locality_compact"].setdefault(compact(key), row)

    places["station_compact"] = {}
    for key, row in places["police_station"].items():
        places["station_compact"].setdefault(compact(key), row)

    # A mapped station gets its area only if it also lies in that city's search rectangle.
    boxes = dict(zip(("Hyderabad", "Warangal"), GEO["station_search_boxes"]))
    boxes["Cyberabad"] = boxes["Hyderabad"]  # same search rectangle
    for key, row in places["police_station"].items():
        entry = places["official"].get(compact(key))
        if entry and row["lat"] and entry["police_area"] in boxes:
            south, west, north, east = boxes[entry["police_area"]]
            if south <= float(row["lat"]) <= north and west <= float(row["lng"]) <= east:
                row["police_area"] = entry["police_area"]

    for row in _rows(aliases):
        target = places["locality"].get(norm(row["key"]))
        if (row.get("confirmed_by") or "").strip() and target:
            places["locality"].setdefault(norm(row["alias"]), target)  # never replaces a real name

    for row in _rows(confirmations):
        area, source, who = ((row.get(k) or "").strip() for k in ("police_area", "source", "confirmed_by"))
        target = places.get(row["type"], {}).get(row["key"])
        if not area:
            continue
        if area not in AREA_NAMES or not source or not who or not target:
            raise ValueError(f"bad police-area confirmation for '{row['key']}': needs a known place, "
                             f"an area from {sorted(AREA_NAMES)}, a source and confirmed_by")
        target["police_area"] = area
    return places


def _localities_in(text, places):
    """Place names found as whole words. Longer names win over names inside them."""
    words = norm(text).split()
    taken, hits = set(), []
    for size in range(len(words), 0, -1):
        for start in range(len(words) - size + 1):
            span = set(range(start, start + size))
            key = " ".join(words[start:start + size])
            if key in places["locality"] and not span & taken:
                taken |= span
                hits.append(places["locality"][key])
    return hits


def _locality_matches(text, places):
    """Matches in the text as written, and with hyphens joined ("Hi-Tec" = "HiTec")."""
    found = _localities_in(text, places) + _localities_in(re.sub(r"(?<=\w)-(?=\w)", "", text), places)
    return list({h["key"]: h for h in found}.values())  # two spellings = one place


def _result(report, precision, row=None):
    lat = float(row["lat"]) if row else None
    lng = float(row["lng"]) if row else None
    cell = None
    if row and h3:
        make = getattr(h3, "latlng_to_cell", None) or h3.geo_to_h3
        cell = make(lat, lng, GEO["h3_resolution"])
    report.update(lat=lat, lng=lng, geo_precision=precision, h3_cell=cell)
    return report


def _namesake(station_text, places):
    """For an officially listed station with NO mapped point: the one locality of the same name
    in that city. This is the locality's centre, NOT the station's position.
    """
    entry = official_station(station_text, places)
    if not entry or any(_station_row(k, places) for k in station_keys(station_text)):
        return None
    boxes = dict(zip(("Hyderabad", "Warangal"), GEO["station_search_boxes"]))
    if entry["police_area"] not in boxes:
        return None
    south, west, north, east = boxes[entry["police_area"]]
    for key in station_keys(station_text):
        row = places["locality"].get(key) or places["locality_compact"].get(compact(key))
        if row and row["match_status"] == "ok" and south <= float(row["lat"]) <= north and west <= float(row["lng"]) <= east:
            return row
    return None


def _named_station(report, places):
    """The mapped row of the report's police station, if that station has one clear point."""
    for key in station_keys(report.get("police_station_text")):
        station = _station_row(key, places)
        if station:
            return station if station["match_status"] == "ok" else None
    return None


def _near_a_candidate(station, place):
    """Is the station close to one of the places that share a repeated locality name?"""
    here = (float(station["lat"]), float(station["lng"]))
    return any(_km(here, tuple(map(float, point.split()))) <= GEO["ambiguous_station_max_km"]
               for point in (place.get("candidates") or "").split(";") if point)


def _match(report, places):
    """(precision, place row or None)."""
    location = report.get("location_text") or ""
    hits = _locality_matches(location, places)
    # A court or jail is where a case is handled, not where it happened.
    leftover = norm(location)
    for h in hits:
        leftover = leftover.replace(h["key"], " ")
    if COURT_WORDS & set(leftover.split()):
        hits = []
    if len(hits) > 1:  # two different places: do not choose
        return "unknown", None
    station = _named_station(report, places)
    # One name used in several places: never pick a locality. A named station close to one of
    # them gives the STATION's point.
    if hits and hits[0]["match_status"] != "ok":
        if station and _near_a_candidate(station, hits[0]):
            return "police_station", station
        return "unknown", None
    if hits:
        return "locality", hits[0]
    if station:
        return "police_station", station

    namesake = _namesake(report.get("police_station_text"), places)
    if namesake and not norm(location):  # only when the report gives no other place
        return "locality", namesake

    words = set(norm(location).split())
    return ("district_or_city" if words & CITY_WORDS else "unknown"), None


def add_location(report, places):
    precision, row = _match(report, places)
    return _result(report, precision, row)


def _km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def area_info(report, places):
    """Extra facts about a report's place. Does not change the report.

    police_area comes from the report's police station in an official current list, or from a
    confirmed place. Otherwise, or if these disagree, it is "Unclear". It is TODAY's area:
    older yearly statistics may use different boundaries.
    nearest_station is the closest MAPPED station in a straight line. It is NOT jurisdiction.
    """
    _, row = _match(report, places)
    found_areas = {}
    entry = official_station(report.get("police_station_text"), places)
    if entry:
        found_areas[entry["police_area"]] = entry["basis"]
    if row and row["police_area"] != "Unclear":
        found_areas.setdefault(row["police_area"], "confirmed place")
    # What the report itself says must not contradict the answer.
    said = norm(report.get("district_or_commissionerate"))
    area, basis = next(iter(found_areas.items())) if len(found_areas) == 1 else ("Unclear", None)
    if said and area != "Unclear" and area.lower() not in said.split():
        area, basis = "Unclear", None
    namesake = row is not None and row is _namesake(report.get("police_station_text"), places) \
        and not norm(report.get("location_text"))
    info = {"police_area": area, "police_area_basis": basis,
            "point_basis": None if row is None else
            "centre of a same-named locality, not the station" if namesake else "mapped " + row["type"],
            "nearest_station": None, "nearest_station_km": None}
    if row:
        here = (float(row["lat"]), float(row["lng"]))
        found = [(_km(here, (float(s["lat"]), float(s["lng"]))), s["name"])
                 for s in places["police_station"].values() if s["match_status"] == "ok"]
        if found and min(found)[0] <= GEO["nearest_station_max_km"]:
            distance, name = min(found)
            info.update(nearest_station=name, nearest_station_km=round(distance, 2))
    return info
