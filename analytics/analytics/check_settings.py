"""Checks settings_draft.toml. Run:  .venv/bin/python analytics/check_settings.py"""
import sys, tomllib
from pathlib import Path

PATH = Path(__file__).resolve().parent / "settings_draft.toml"
MUST_DROP = {"pocso", "domestic_violence", "sexual_offence"}


def problems(s):
    """List of rule breaks. Empty means the values are allowed, not that they are good."""
    out = []

    def need(ok, message):
        if not ok:
            out.append(message)

    ids = [a.get("id") for a in s["areas"]]
    need(ids and all(ids) and len(ids) == len(set(ids)), "areas need unique ids")
    for a in s["areas"]:
        need(a.get("label") and a.get("official_series"), f"area {a.get('id')} needs label and official_series")

    cats, privacy = s["categories"], s["privacy"]
    need(cats["enabled"], "no crime category is enabled")
    need(set(cats["enabled"]) <= set(cats["all"]), "an enabled category is not in categories.all")
    need(MUST_DROP <= set(privacy["drop_categories"]), "a sensitive category is missing from drop_categories")
    need(not set(cats["enabled"]) & (MUST_DROP | set(privacy["drop_categories"])),
         "a sensitive category is enabled")
    need(privacy["store_personal_names"] is False, "personal names must not be stored")
    need(isinstance(privacy["small_count_threshold"], int) and privacy["small_count_threshold"] >= 2,
         "small_count_threshold must be a whole number, 2 or more")

    surge, cover, dedup, geo = s["surge"], s["coverage"], s["dedup"], s["geo"]
    need(0 < surge["poisson_p_below"] < 1, "surge.poisson_p_below must be between 0 and 1")
    need(0 < surge["ewma_weight"] <= 1, "surge.ewma_weight must be above 0 and at most 1")
    need(surge["min_history_weeks"] >= 1, "surge.min_history_weeks must be 1 or more")
    need(surge["expected_floor"] > 0, "surge.expected_floor must be above 0")
    need(surge["max_weeks_held_out"] >= 0, "surge.max_weeks_held_out must be 0 or more")
    need(surge["slow_rise_recent_weeks"] >= 2, "surge.slow_rise_recent_weeks must be 2 or more")
    need(surge["slow_rise_reference_weeks"] >= surge["min_history_weeks"],
         "surge.slow_rise_reference_weeks must be at least min_history_weeks")
    need(cover["min_history_weeks"] >= 1, "coverage.min_history_weeks must be 1 or more")
    need(cover["min_normal_articles"] > 0, "coverage.min_normal_articles must be above 0")
    need(0 < cover["low_below_share_of_normal"] <= 1, "coverage share must be above 0 and at most 1")
    need(0 < dedup["text_similarity_min"] <= 1, "dedup.text_similarity_min must be above 0 and at most 1")
    need(dedup["max_hours_apart"] > 0 and dedup["max_km_apart"] > 0, "dedup limits must be above 0")
    need(0 <= geo["h3_resolution"] <= 15, "geo.h3_resolution must be 0 to 15")
    need(geo["search_boxes"] and all(len(b) == 4 and b[0] < b[2] and b[1] < b[3] for b in geo["search_boxes"]),
         "geo.search_boxes must be [south, west, north, east]")
    need(len(geo["station_search_boxes"]) == len(geo["search_boxes"])
         and all(b[0] < b[2] and b[1] < b[3] for b in geo["station_search_boxes"]),
         "geo.station_search_boxes needs one rectangle per city")
    need(geo["duplicate_mapping_max_km"] > 0, "geo.duplicate_mapping_max_km must be above 0")
    need(geo["ambiguous_station_max_km"] > 0, "geo.ambiguous_station_max_km must be above 0")
    need(geo["nearest_station_max_km"] > 0, "geo.nearest_station_max_km must be above 0")

    years = s["official"]["years"]
    need(len(years) >= 2 and years == sorted(set(years)), "official.years: at least two, in order, no repeats")
    need(set(s["official"]["marked_years"]) <= set(years), "a marked year is not in official.years")
    need(s["comparison_check"]["max_gap_points"] > 0, "comparison_check.max_gap_points must be above 0")
    return out


if __name__ == "__main__":
    with open(PATH, "rb") as f:
        settings = tomllib.load(f)
    found = problems(settings)
    print("Settings: all rules pass" if not found else "Settings problems:\n  " + "\n  ".join(found))
    print("Still open: surge, coverage, station-distance and disagreement values are untuned.")
    if not settings["privacy"]["small_count_mentor_confirmed"]:
        print("Still open: a mentor has not confirmed the small-count rule.")
    sys.exit(1 if found else 0)
