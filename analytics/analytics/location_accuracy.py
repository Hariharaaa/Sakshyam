"""Location accuracy.

    .venv/bin/python analytics/location_accuracy.py gap      how far namesake centres are from stations
    .venv/bin/python analytics/location_accuracy.py sheet    make the sheet a PERSON fills in
    .venv/bin/python analytics/location_accuracy.py score    score the filled sheet

Only "score" measures accuracy, and only after a person has checked points on a second map.
"""
import csv, math, random, statistics, sys
from collections import Counter
from pathlib import Path

from geocode import GEO, _km, _station_row, add_location, area_info, load_places, station_keys, compact

HERE = Path(__file__).resolve().parent
SHEET = HERE / "location_check_sheet.csv"
VERDICTS = {"right", "wrong", "unsure"}
SAMPLE_SIZE = 40


def namesake_gap(places):
    """For stations that HAVE a mapped point and a same-named locality: distance between the two.
    Shows how rough the namesake fallback can be. Both come from OpenStreetMap: NOT accuracy.
    """
    gaps, seen = [], set()
    for key, station in places["police_station"].items():
        place = places["locality"].get(key) or places["locality_compact"].get(compact(key))
        if not place or station["match_status"] != "ok" or place["match_status"] != "ok" or station["osm_ids"] in seen:
            continue
        km = _km((float(station["lat"]), float(station["lng"])), (float(place["lat"]), float(place["lng"])))
        if km <= 25:  # farther apart means two different places that share a name
            seen.add(station["osm_ids"])
            gaps.append((km, station["name"]))
    return sorted(gaps)


def points_for_official_stations(places):
    out = []
    with open(HERE / "official_stations.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            report = {"police_station_text": r["station_as_written"] + " PS"}
            located = add_location(dict(report), places)
            if located["lat"] is not None:
                out.append({"police_area": r["police_area"], "station_name": r["station_as_written"],
                            "point_type": area_info(report, places)["point_basis"],
                            "lat": located["lat"], "lng": located["lng"]})
    return out


def make_sheet(places, path=SHEET):
    if Path(path).exists():
        raise SystemExit(f"{Path(path).name} already exists. It was not overwritten.")
    points = points_for_official_stations(places)
    sample = random.Random(1702).sample(points, min(SAMPLE_SIZE, len(points)))
    for row in sample:
        row["check_map"] = f"https://www.google.com/maps?q={row['lat']:.6f},{row['lng']:.6f}"
        row.update(verdict="", checked_by="", checked_with="", notes="")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sample[0]))
        w.writeheader()
        w.writerows(sample)
    print(f"{len(sample)} of {len(points)} points written to {Path(path).name}")


def wilson(right, n, z=1.96):
    """95% range for a share measured on a small sample."""
    p, d = right / n, 1 + z * z / n
    middle = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, middle - half), min(1.0, middle + half)


def score(rows):
    """Every row needs a verdict, who checked it and which map they used."""
    if not rows:
        raise ValueError("the sheet is empty")
    unfinished = [r["station_name"] for r in rows if r["verdict"].strip().lower() not in VERDICTS
                  or not r["checked_by"].strip() or not r["checked_with"].strip()]
    if unfinished:
        raise ValueError(f"{len(unfinished)} of {len(rows)} rows are not checked yet. No score is given.")
    results = {}
    groups = sorted({r["point_type"] for r in rows}) + ["all points"]
    for group in groups:
        chosen = [r for r in rows if group == "all points" or r["point_type"] == group]
        count = Counter(r["verdict"].strip().lower() for r in chosen)
        judged = count["right"] + count["wrong"]
        results[group] = {"checked": len(chosen), "unsure": count["unsure"], "right": count["right"], "judged": judged,
                          "share_right": count["right"] / judged if judged else None,
                          "range_95": wilson(count["right"], judged) if judged else None}
    return results


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "gap"
    if command == "gap":
        gaps = namesake_gap(load_places())
        km = [g for g, _ in gaps]
        print("Same-named locality centre vs mapped station point (both OpenStreetMap; NOT accuracy)")
        print(f"pairs: {len(km)} | middle value {statistics.median(km):.2f} km | "
              f"within 1 km: {sum(k <= 1 for k in km)} | within 2 km: {sum(k <= 2 for k in km)} | "
              f"largest {km[-1]:.2f} km ({gaps[-1][1]})")
    elif command == "sheet":
        make_sheet(load_places())
    elif command == "score":
        with open(SHEET, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        try:
            for group, r in score(rows).items():
                share = "no judged rows" if r["share_right"] is None else (
                    f"{r['right']}/{r['judged']} right = {100 * r['share_right']:.0f}% "
                    f"(95% range {100 * r['range_95'][0]:.0f}-{100 * r['range_95'][1]:.0f}%)")
                print(f"{group}: {share}; unsure {r['unsure']}")
            print("This covers points for officially listed station names only, not headline extraction.")
        except ValueError as problem:
            raise SystemExit(str(problem))
    else:
        raise SystemExit("use: gap, sheet or score")


if __name__ == "__main__":
    main()
