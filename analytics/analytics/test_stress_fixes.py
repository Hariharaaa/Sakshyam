"""One test for each weakness found by the stress test. All counts and events are SIMULATED.

Run from the project folder:  .venv/bin/python -m unittest discover -s analytics -v
"""
import datetime as dt
import unittest

from alert_checks import break_the_alert, coverage
from geocode import add_location, load_places, station_keys
from replay import replay_events
from surge import SETTINGS, detect, weekly_counts

PLACES = load_places()
FIRST, LAST = dt.date(2026, 1, 5), dt.date(2026, 1, 18)


def event(day="2026-01-06", area="Cyberabad", **extra):
    return {"commissionerate": area, "crime_type": "narcotics", "evidence_label": "Reported",
            "incident_date": day, **extra}


def locate(location=None, station=None):
    return add_location({"location_text": location, "police_station_text": station}, PLACES)


class BadInput(unittest.TestCase):
    def count(self, events, area="Cyberabad", **kw):
        return weekly_counts(events, area, FIRST, LAST, **kw)[1]

    def test_misspelled_area_is_an_error_not_zero(self):
        with self.assertRaises(ValueError):
            self.count([], area="Cyberbad")
        with self.assertRaises(ValueError):
            self.count([event(area="Cyberbad")])

    def test_known_uncounted_areas_are_fine(self):
        others = [event(area=a) for a in ("Unclear", "Outside", "Malkajgiri", "Future City", None)]
        self.assertEqual(self.count(others), [0, 0])

    def test_bad_date_stops_or_is_listed(self):
        for bad in ("2026-13-40", "06/01/2026", 20260106, "2026-01-06junk"):
            with self.assertRaises(ValueError):
                self.count([event(bad)])
        problems = []
        self.assertEqual(self.count([event("2026-13-40", event_id="e1"), event()], problems=problems), [1, 0])
        self.assertEqual(problems, [{"event": "e1", "problem": "unreadable incident_date"}])
        self.assertEqual(self.count([event("2026-01-06T10:30:00")]), [1, 0])

    def test_wrong_missing_week_and_reversed_range(self):
        with self.assertRaises(ValueError):
            self.count([], missing_weeks=[dt.date(2026, 1, 6)])  # a Tuesday
        with self.assertRaises(ValueError):
            weekly_counts([], "Cyberabad", LAST, FIRST)

    def test_bad_counts_are_refused(self):
        for bad in (-3, 2.5, "4", True):
            with self.assertRaises(ValueError):
                detect([2] * 8 + [bad])
            with self.assertRaises(ValueError):
                coverage([10] * 8 + [bad])
        for bad in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                break_the_alert([], bad)


class ReplayWithBadData(unittest.TestCase):
    def test_bad_data_is_reported_and_holds_a_candidate(self):
        start = dt.date(2026, 1, 5)
        events = []
        for week, n in enumerate([2] * 9 + [12]):
            day = (start + dt.timedelta(weeks=week)).isoformat()
            events += [event(day, first_reported=day, independent_origins=1,
                             sources=[{"outlet": f"o{i}", "published_at": day}]) for i in range(n)]
        end = start + dt.timedelta(weeks=10, days=-1)
        articles = {start + dt.timedelta(weeks=w): 10 for w in range(10)}
        clean = replay_events(events, "Cyberabad", start, end, articles)[-1]
        self.assertEqual(clean["decision"], "send_to_review")
        broken = events + [event("bad date", first_reported="2026-01-06"), event(first_reported="bad date")]
        result = replay_events(broken, "Cyberabad", start, end, articles)[-1]
        self.assertEqual(result["decision"], "hold")
        self.assertIn("some events could not be read", result["held_because"])
        self.assertEqual({p["problem"] for p in result["data_problems"]},
                         {"unreadable incident_date", "unreadable first_reported"})


class Matching(unittest.TestCase):
    def test_station_with_city_after_it(self):
        for text in ("Gachibowli Police Station, Cyberabad", "Gachibowli PS Cyberabad",
                     "Gachibowli PS, Cyberabad Commissionerate", "Gachibowli police"):
            self.assertEqual(locate(station=text)["geo_precision"], "police_station", text)
        self.assertEqual(locate(station="Raidurgam PS")["geo_precision"], "police_station")

    def test_traffic_unit_still_not_matched(self):
        for text in ("Gachibowli Traffic Police Station", "Gachibowli, Traffic Police Station"):
            self.assertEqual(station_keys(text), [], text)

    def test_court_or_jail_mention_gets_no_point(self):
        for text in ("Nampally court", "Charlapalli jail", "court in Gachibowli"):
            self.assertIsNone(locate(text)["lat"], text)
        self.assertIsNotNone(locate("Nampally hotel")["lat"])

    def test_hyphen_spelling_without_hiding_two_places(self):
        self.assertEqual(locate("Hi-Tec City")["lat"], locate("HITEC City")["lat"])
        self.assertIsNone(locate("Gachibowli-Miyapur road")["lat"])
        self.assertIsNone(locate("Gachibowli-Miyapur road, Madhapur")["lat"])
        self.assertEqual(locate("Hyderabad-Vijayawada highway")["geo_precision"], "district_or_city")

    def test_close_double_mapping_resolves_but_far_one_does_not(self):
        self.assertIsNotNone(locate("Mehdipatnam")["lat"])
        self.assertIsNone(locate("Begumpet")["lat"])  # two places about 20 km apart


class RisesThatLast(unittest.TestCase):
    def test_sustained_rise_stays_flagged_for_a_limited_time(self):
        flags = [r["candidate"] for r in detect([2] * 10 + [8] * 12)[10:]]
        held = SETTINGS["max_weeks_held_out"]
        self.assertEqual(flags[:held], [True] * held)
        self.assertFalse(flags[-1])  # in the end the new level becomes normal

    def test_slow_rise_gets_a_watch_not_a_candidate(self):
        rows = detect([2] * 8 + [2 + i // 2 for i in range(20)])
        self.assertTrue(any(r["slow_rise"] and not r["candidate"] for r in rows))

    def test_steady_series_is_not_watched(self):
        self.assertFalse(any(r["slow_rise"] or r["candidate"] for r in detect([3] * 60)))

    def test_slow_rise_needs_complete_recent_weeks(self):
        self.assertFalse(detect([2] * 12 + [5, None, 5, 5])[-1]["slow_rise"])

    def test_still_uses_only_earlier_weeks(self):
        series = [2] * 10 + [8] * 6 + [None, 3, 12, 4, 5, 6, 7]
        full = detect(series)
        for end in range(1, len(series) + 1):
            self.assertEqual(detect(series[:end]), full[:end])


if __name__ == "__main__":
    unittest.main()
