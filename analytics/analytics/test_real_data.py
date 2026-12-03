"""Tests that use REAL saved files, and official police areas.

Run from the project folder:  .venv/bin/python -m unittest discover -s analytics -v
"""
import csv
import tempfile
import unittest
from pathlib import Path

from check_real_data import XLSX, government, station_coverage, surge_stability
from geocode import area_info, load_places

PLACES = load_places()


def info(station=None, location=None, said=None):
    return area_info({"police_station_text": station, "location_text": location,
                      "district_or_commissionerate": said}, PLACES)


class Government(unittest.TestCase):
    def test_rows_add_up_and_2024_matches(self):
        result = government()
        self.assertEqual(result["rows"], 235)
        self.assertEqual(result["rows_where_parts_do_not_add_up"], 0)
        self.assertTrue(result["2024_state_matches"] and result["2024_hyderabad_city_matches"])

    @unittest.skipUnless(XLSX.exists(), "NCRB 2022 spreadsheet not saved here")
    def test_all_2022_units_match_ncrb_spreadsheet(self):
        result = government()
        self.assertEqual((result["2022_units_official"], result["2022_units_matching"]), (30, 30))
        self.assertTrue(result["2022_same_unit_names"])


class OfficialPoliceAreas(unittest.TestCase):
    def test_station_on_official_list_gives_area_and_source(self):
        for text, area in (("Banjara Hills PS", "Hyderabad"), ("Rajendra Nagar Police Station", "Hyderabad"),
                           ("Subedari PS", "Warangal"), ("Kakatiya University Campus PS", "Warangal")):
            got = info(text)
            self.assertEqual(got["police_area"], area, text)
            self.assertIn("official station list", got["police_area_basis"])

    def test_spacing_and_official_renames(self):
        self.assertEqual(info("Mir Chowk PS")["police_area"], "Hyderabad")
        for old_or_new in ("Humayun Nagar PS", "Mehdipatnam PS"):
            self.assertEqual(info(old_or_new)["police_area"], "Hyderabad", old_or_new)

    def test_unlisted_traffic_and_locality_only_stay_unclear(self):
        for kwargs in ({"station": "Gachibowli PS"}, {"station": "Banjara Hills Traffic PS"},
                       {"location": "Banjara Hills"}, {"location": "Hyderabad"}, {}):
            self.assertEqual(info(**kwargs)["police_area"], "Unclear", kwargs)

    def test_report_that_disagrees_stays_unclear(self):
        self.assertEqual(info("Banjara Hills PS", said="Warangal")["police_area"], "Unclear")
        self.assertEqual(info("Banjara Hills PS", said="Hyderabad")["police_area"], "Hyderabad")

    def test_cyberabad_list_is_used_only_after_confirmation(self):
        fields = ["police_area", "station_as_written", "source_url", "confirmed_by"]
        for who, expected in (("", "Unclear"), ("SIMULATED tester", "Cyberabad")):
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "list.csv"
                with open(path, "w", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=fields)
                    w.writeheader()
                    w.writerow(dict(zip(fields, ["Cyberabad", "Gachibowli", "simulated source", who])))
                got = area_info({"police_station_text": "Gachibowli PS"}, load_places(unconfirmed=path))
            self.assertEqual(got["police_area"], expected, who)

    def test_lists_are_complete_as_saved(self):
        coverage = station_coverage(PLACES)
        self.assertEqual({a: r["listed"] for a, r in coverage.items()}, {"Hyderabad": 72, "Warangal": 45})


class NewsReplay(unittest.TestCase):
    def test_stability_summary_is_consistent(self):
        result = surge_stability()
        self.assertEqual(result["settings_tried"], 9)
        self.assertLessEqual(len(result["flagged_every_time"]), result["fewest_flags"])
        self.assertGreaterEqual(result["flagged_at_least_once"], result["most_flags"])


if __name__ == "__main__":
    unittest.main()
