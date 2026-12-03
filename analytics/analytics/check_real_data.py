"""Repeatable checks on REAL data. Run:  .venv/bin/python analytics/check_real_data.py

What each result means is printed with it. None of these measures alert accuracy, and
none shows whether a headline's map point is where something happened.
"""
import csv, hashlib, itertools, re, zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from geocode import add_location, area_info, load_places, station_keys, _station_row
from replay import MONTHLY
from surge import SETTINGS, detect

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "narcotics-data"
XLSX = DATA / "official" / "ncrb_2022_sll" / "2-DistrictwiseSLLCrimes20221.xlsx"
XLSX_SHA256 = "df0bf16385a813a93990cf66ba9b4e7124342ce7fad33c26cb7ca669db06713d"
# Typed from NCRB Crime in India 2024 Volume I (PDF pages 139 and 251): personal, trafficking, total.
NCRB_2024_STATE = (1282, 901, 2183)
NCRB_2024_HYDERABAD_CITY = (16, 331, 347)
_M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _sheet_rows(path, wanted):
    with zipfile.ZipFile(path) as z:
        shared = [] if "xl/sharedStrings.xml" not in z.namelist() else [
            "".join(t.text or "" for t in si.iter(_M + "t"))
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(_M + "si")]
        rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        target = next(rels[s.get(_R + "id")].lstrip("/")
                      for s in ET.fromstring(z.read("xl/workbook.xml")).iter(_M + "sheet") if s.get("name") == wanted)
        root = ET.fromstring(z.read(target if target.startswith("xl/") else "xl/" + target))
    rows = []
    for row in root.iter(_M + "row"):
        cells = {}
        for c in row.findall(_M + "c"):
            letters = re.match(r"[A-Z]+", c.get("r")).group()
            kind, v = c.get("t"), c.find(_M + "v")
            if kind == "inlineStr":
                text = "".join(t.text or "" for t in c.iter(_M + "t"))
            else:
                text = "" if v is None else shared[int(v.text)] if kind == "s" else v.text or ""
            index = 0
            for ch in letters:
                index = index * 26 + ord(ch) - 64
            cells[index - 1] = text.strip()
        rows.append(cells)
    return rows


def official_2022_telangana(path=XLSX):
    """{unit: (personal, trafficking, total)} from NCRB's spreadsheet."""
    rows = _sheet_rows(path, "District Data Report")
    header = {}  # the headings are spread over several rows
    for r in rows[:5]:
        for i, v in r.items():
            header[i] = f"{header.get(i, '')} {v}"
    # Stop if NCRB's layout is not the one these column numbers were read from.
    if not ("NDPS" in header.get(44, "") and "Personal" in header.get(45, "") and "Trafficking" in header.get(46, "")):
        raise ValueError("unexpected spreadsheet columns")
    start = next(i for i, r in enumerate(rows) if r.get(0) == "State: Telangana")
    units = {}
    for r in rows[start + 1:]:
        name = r.get(1, "")
        if not name or name.lower().startswith("total") or r.get(0, "").startswith("State:"):
            break
        units[name] = tuple(int(float(r.get(k) or 0)) for k in (45, 46, 44))
    return units


def government():
    mine = _csv(DATA / "hybrid" / "gov_unit_year.csv")
    triple = lambda r: (int(r["personal_use"]), int(r["trafficking"]), int(r["ndps_total"]))
    out = {"rows": len(mine), "rows_where_parts_do_not_add_up":
           sum(t[0] + t[1] != t[2] for t in map(triple, mine))}
    y2022 = {r["unit"]: triple(r) for r in mine if r["year"] == "2022"}
    if XLSX.exists():
        if hashlib.sha256(XLSX.read_bytes()).hexdigest() != XLSX_SHA256:
            raise ValueError("the saved NCRB spreadsheet has changed since it was checked")
        official = official_2022_telangana()
        out["2022_units_official"] = len(official)
        out["2022_units_matching"] = sum(y2022.get(k) == v for k, v in official.items())
        out["2022_same_unit_names"] = set(official) == set(y2022)
    y2024 = [triple(r) for r in mine if r["year"] == "2024"]
    out["2024_state_matches"] = tuple(map(sum, zip(*y2024))) == NCRB_2024_STATE
    out["2024_hyderabad_city_matches"] = any(
        triple(r) == NCRB_2024_HYDERABAD_CITY for r in mine
        if r["year"] == "2024" and r["unit"] == "Hyderabad Commissionerate")
    return out


def station_coverage(places):
    """Of the stations named on official pages, how many get a map point?
    This is coverage only. It does NOT check that the mapped position is correct.
    """
    result, lists = {}, _csv(HERE / "official_stations.csv")
    for area in sorted({r["police_area"] for r in lists}):
        count, unmatched, namesakes = Counter(), [], []
        for r in (r for r in lists if r["police_area"] == area):
            name = r["station_as_written"]
            keys = station_keys(name + " PS") + station_keys(re.sub(r"\(.*?\)", " ", name) + " PS")
            row = next((x for k in keys if (x := _station_row(k, places))), None)
            # An area is set on a mapped station only when it lies in the right city.
            if row and row["lat"] and row["police_area"] == area:
                count["with_point"] += 1
                continue
            count["without_point"] += 1
            report = add_location({"police_station_text": name + " PS"}, places)
            (namesakes if report["lat"] is not None else unmatched).append(name)
        result[area] = {"listed": sum(count.values()), "with_point": count["with_point"],
                        "same_named_locality_only": len(namesakes), "without": unmatched}
    return result


def headline_coverage(places, path=ROOT / "dev_headlines_clean.csv"):
    """Real dev headlines, using their unchecked rule-suggested place text."""
    rows = _csv(path)
    precision = Counter(add_location(dict(r), places)["geo_precision"] for r in rows)
    areas = Counter(area_info(r, places)["police_area"] for r in rows)
    return {"headlines": len(rows), "precision": dict(precision), "police_area": dict(areas)}


def surge_stability(path=MONTHLY):
    """Re-runs the real MONTHLY news replay with 9 nearby settings. Stable is NOT the same as correct."""
    rows = _csv(path)
    counts = [int(r["drug_headlines"]) if int(r["all_hyderabad_headlines"]) else None for r in rows]
    runs = []
    for weight, cutoff in itertools.product((0.2, 0.3, 0.4), (0.005, 0.01, 0.02)):
        flagged = {rows[i]["month"] for i, r in enumerate(
            detect(counts, {**SETTINGS, "ewma_weight": weight, "poisson_p_below": cutoff})) if r["candidate"]}
        runs.append(flagged)
    return {"settings_tried": len(runs), "fewest_flags": min(map(len, runs)), "most_flags": max(map(len, runs)),
            "flagged_every_time": sorted(set.intersection(*runs)), "flagged_at_least_once": len(set.union(*runs))}


def main():
    places = load_places()
    print("1. GOVERNMENT FIGURES against NCRB")
    for k, v in government().items():
        print(f"   {k}: {v}")
    if not XLSX.exists():
        print("   2022 NOT checked: the NCRB spreadsheet is not in narcotics-data/official/")
    print("\n2. OFFICIAL STATION NAMES that get a map point (coverage, not position accuracy)")
    for area, r in station_coverage(places).items():
        print(f"   {area}: {r['with_point']} of {r['listed']} have a station point; "
              f"{r['same_named_locality_only']} more get only a same-named locality centre; "
              f"{len(r['without'])} get nothing")
    waiting = _csv(HERE / "cyberabad_stations_unconfirmed.csv")
    done = sum(bool(r["confirmed_by"].strip()) for r in waiting)
    print(f"   Cyberabad: {done} of {len(waiting)} pasted stations confirmed by a person; not counted above")
    print("\n3. REAL DEV HEADLINES (coverage only; place text is rule-suggested and unchecked)")
    for k, v in headline_coverage(places).items():
        print(f"   {k}: {v}")
    print("\n4. REAL MONTHLY NEWS REPLAY, 9 nearby settings (news volume, not crime; not accuracy)")
    for k, v in surge_stability().items():
        print(f"   {k}: {v}")
    print("\nNOT MEASURED: location accuracy, extraction accuracy, alert accuracy, warning time.")


if __name__ == "__main__":
    main()
