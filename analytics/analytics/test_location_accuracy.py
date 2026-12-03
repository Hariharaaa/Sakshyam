"""Scoring rows here are SIMULATED. They test the arithmetic and are not accuracy results.

Run from the project folder:  .venv/bin/python -m unittest discover -s analytics -v
"""
import unittest

from geocode import add_location, area_info, load_places
from location_accuracy import score, wilson

PLACES = load_places()


def rows(verdicts, **extra):
    return [{"station_name": f"s{i}", "point_type": "mapped police_station", "verdict": v,
             "checked_by": "SIMULATED", "checked_with": "SIMULATED", **extra} for i, v in enumerate(verdicts)]


class Scoring(unittest.TestCase):
    def test_share_and_range(self):
        result = score(rows(["right"] * 8 + ["wrong"] * 2 + ["unsure"]))["all points"]
        self.assertEqual((result["right"], result["judged"], result["unsure"]), (8, 10, 1))
        low, high = result["range_95"]
        self.assertAlmostEqual(low, 0.4902, places=3)
        self.assertAlmostEqual(high, 0.9433, places=3)
        self.assertEqual(wilson(10, 10)[1], 1.0)

    def test_unfinished_sheet_gets_no_score(self):
        for bad in (rows(["right", ""]), rows(["right"], checked_by=""), rows(["right"], checked_with=" "),
                    rows(["maybe"]), []):
            with self.assertRaises(ValueError):
                score(bad)


class NamesakeFallback(unittest.TestCase):
    REPORT = {"police_station_text": "Attapur PS"}

    def test_used_for_a_listed_station_without_its_own_point_and_labelled(self):
        located = add_location(dict(self.REPORT), PLACES)
        self.assertEqual(located["geo_precision"], "locality")
        info = area_info(self.REPORT, PLACES)
        self.assertEqual(info["point_basis"], "centre of a same-named locality, not the station")
        self.assertEqual(info["police_area"], "Hyderabad")

    def test_not_used_for_unlisted_stations_or_when_another_place_is_given(self):
        self.assertIsNone(add_location({"police_station_text": "Mehboobguda PS"}, PLACES)["lat"])
        other = {"police_station_text": "Attapur PS", "location_text": "Hyderabad"}
        self.assertIsNone(add_location(other, PLACES)["lat"])

    def test_mapped_station_still_wins(self):
        self.assertEqual(add_location({"police_station_text": "Banjara Hills PS"}, PLACES)["geo_precision"],
                         "police_station")


if __name__ == "__main__":
    unittest.main()
