"""Run from the project folder:  .venv/bin/python -m unittest discover -s analytics -v"""
import unittest
from unittest.mock import patch

import geocode
from geocode import add_location, load_places, station_key

PLACES = load_places()


def locate(location=None, station=None):
    return add_location({"location_text": location, "police_station_text": station}, PLACES)


class GeocodeTests(unittest.TestCase):
    def assert_no_point(self, r):
        self.assertEqual((r["lat"], r["lng"], r["h3_cell"]), (None, None, None))

    def test_locality_gets_a_point(self):
        r = locate("near Gachibowli, Hyderabad")
        self.assertEqual(r["geo_precision"], "locality")
        self.assertAlmostEqual(r["lat"], 17.444, places=2)
        self.assertAlmostEqual(r["lng"], 78.352, places=2)

    def test_city_gets_no_point(self):
        for text in ("Hyderabad", "Warangal", "Secunderabad", "Cyberabad"):
            r = locate(text)
            self.assertEqual(r["geo_precision"], "district_or_city", text)
            self.assert_no_point(r)

    def test_repeated_name_gets_no_point(self):
        r = locate("Begumpet")
        self.assertEqual(r["geo_precision"], "unknown")
        self.assert_no_point(r)

    def test_station_near_a_repeated_name_gives_the_station_point(self):
        for name in ("Begumpet", "Malakpet"):
            r = locate(name, name + " police station")
            alone = locate(None, name + " police station")
            self.assertEqual(r["geo_precision"], "police_station", name)
            self.assertEqual((r["lat"], r["lng"]), (alone["lat"], alone["lng"]), name)

    def test_station_far_from_every_repeated_name_gives_no_point(self):
        # The mapped Ghanpur station is far from all the places called Ghanpur.
        for location, station in (("Ghanpur", "Ghanpur PS"), ("Begumpet", "Gachibowli PS"),
                                  ("Kondapur", "Kondapur PS")):
            r = locate(location, station)
            self.assertEqual(r["geo_precision"], "unknown", location)
            self.assert_no_point(r)

    def test_station_does_not_choose_between_two_named_places(self):
        r = locate("between Begumpet and Miyapur", "Begumpet PS")
        self.assertEqual(r["geo_precision"], "unknown")
        self.assert_no_point(r)

    def test_repeated_name_distance_limit_comes_from_settings(self):
        with patch.dict(geocode.GEO, {"ambiguous_station_max_km": 0.5}):
            self.assertEqual(locate("Begumpet", "Begumpet PS")["geo_precision"], "unknown")

    def test_two_places_get_no_point(self):
        r = locate("between Gachibowli and Miyapur")
        self.assertEqual(r["geo_precision"], "unknown")
        self.assert_no_point(r)

    def test_missing_or_unlisted_place(self):
        for text in (None, "", "Nowhereville"):
            r = locate(text)
            self.assertEqual(r["geo_precision"], "unknown")
            self.assert_no_point(r)

    def test_police_station_used_when_no_locality(self):
        r = locate(None, "Gachibowli PS")
        self.assertEqual(r["geo_precision"], "police_station")
        self.assertIsNotNone(r["lat"])

    def test_locality_comes_before_station(self):
        self.assertEqual(locate("Madhapur", "Gachibowli PS")["geo_precision"], "locality")

    @unittest.skipUnless(geocode.h3, "h3 is not installed")
    def test_h3_cell_matches_the_point(self):
        r = locate("Gachibowli")
        self.assertEqual(geocode.h3.get_resolution(r["h3_cell"]), 8)
        lat, lng = geocode.h3.cell_to_latlng(r["h3_cell"])
        self.assertAlmostEqual(lat, r["lat"], delta=0.01)  # cell centre is within about 1 km
        self.assertAlmostEqual(lng, r["lng"], delta=0.01)

    @unittest.skipUnless(geocode.h3, "h3 is not installed")
    def test_h3_resolution_comes_from_settings(self):
        with patch.dict(geocode.GEO, {"h3_resolution": 7}):
            self.assertEqual(geocode.h3.get_resolution(locate("Gachibowli")["h3_cell"]), 7)

    def test_dotted_initials(self):
        self.assertEqual(locate("L. B. Nagar")["lat"], locate("LB Nagar")["lat"])
        self.assertEqual(locate("L.B. Nagar")["geo_precision"], "locality")

    def test_station_names(self):
        self.assertEqual(station_key("Miyapur Police Station"), "miyapur")
        self.assertEqual(station_key("Gachibowli traffic police station"), "")
        self.assertEqual(station_key("Police Station"), "")

    def test_other_report_fields_are_kept(self):
        r = add_location({"id": "x", "location_text": "Gachibowli"}, PLACES)
        self.assertEqual((r["id"], r["location_text"]), ("x", "Gachibowli"))


if __name__ == "__main__":
    unittest.main()
