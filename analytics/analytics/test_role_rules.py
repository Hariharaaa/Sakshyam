"""Rumour, correction, privacy and replay tests for the location and analytics code ONLY.
They do not test extraction, merging or the full pipeline. All inputs are SIMULATED.
"""
import copy, csv, datetime as dt, tempfile, tomllib, unittest
from pathlib import Path

import check_settings, geocode
from comparison import trend_check
from fetch_osm import build_query
from protected_view import build_page, protected_view
from replay import count_against_reference, lead_time_days, replay_events, replay_news_volume
from surge import weekly_counts

with open(check_settings.PATH, "rb") as _f:
    SETTINGS = tomllib.load(_f)
START = dt.date(2026, 1, 5)
NORMAL = [2, 1, 3, 2, 2, 1, 2, 3, 2]
END = START + dt.timedelta(weeks=10, days=-1)
ARTICLES = {START + dt.timedelta(weeks=w): 10 for w in range(10)}


def events(counts, spike_outlet=None, label="Reported"):
    out = []
    for week, n in enumerate(counts):
        day = (START + dt.timedelta(weeks=week)).isoformat()
        for i in range(n):
            last = week == len(counts) - 1
            outlet = spike_outlet if spike_outlet and last else f"outlet {i}"
            out.append({"commissionerate": "Cyberabad", "crime_type": "narcotics",
                        "evidence_label": label if last else "Reported", "incident_date": day,
                        "first_reported": day, "independent_origins": 1,
                        "sources": [{"outlet": outlet, "published_at": day}]})
    return out


def last_week(items, articles=ARTICLES):
    return replay_events(items, "Cyberabad", START, END, articles)[-1]


class RumourAndCorrection(unittest.TestCase):
    def test_well_supported_spike_goes_to_review(self):
        self.assertEqual(last_week(events(NORMAL + [10]))["decision"], "send_to_review")

    def test_unverified_rumours_create_no_candidate(self):
        self.assertEqual(last_week(events(NORMAL + [10], label="Unverified"))["decision"], "no_candidate")

    def test_single_source_spike_is_held(self):
        self.assertEqual(last_week(events(NORMAL + [10], spike_outlet="one"))["decision"], "hold")

    def test_debunked_events_remove_the_candidate(self):
        self.assertEqual(last_week(events(NORMAL + [10], label="Debunked"))["decision"], "no_candidate")

    def test_missing_article_counts_hold_the_alert(self):
        result = last_week(events(NORMAL + [10]), articles=None)
        self.assertEqual(result["decision"], "hold")
        self.assertTrue(any("low data" in r for r in result["held_because"]))


class ReplayUsesOnlyPastKnowledge(unittest.TestCase):
    def test_later_report_does_not_count_early(self):
        items = events(NORMAL + [10])
        for e in items[-10:]:
            e["first_reported"] = (END + dt.timedelta(days=1)).isoformat()
        self.assertEqual(last_week(items)["observed"], 0)

    def test_event_without_any_report_date_is_left_out(self):
        items = events(NORMAL + [10])
        for e in items[-10:]:
            del e["first_reported"]
            for source in e["sources"]:
                del source["published_at"]
        self.assertEqual(last_week(items)["observed"], 0)

    def test_source_dates_stand_in_for_first_reported(self):
        items = events(NORMAL + [10])
        expected = last_week(items)
        for e in items:
            del e["first_reported"]
            e["sources"][0]["published_at"] += "T18:00:00+05:30"  # as the pipeline writes it
        got = last_week(items)
        self.assertEqual((got["observed"], got["decision"]), (expected["observed"], expected["decision"]))

    def test_source_dates_do_not_count_early(self):
        items = events(NORMAL + [10])
        for e in items[-10:]:
            del e["first_reported"]
            e["sources"][0]["published_at"] = (END + dt.timedelta(days=1)).isoformat()
        self.assertEqual(last_week(items)["observed"], 0)

    def test_later_sources_cannot_rescue_an_alert(self):
        items = events(NORMAL + [10], spike_outlet="one")
        for i, e in enumerate(items[-10:]):
            e["sources"].append({"outlet": f"late {i}", "published_at": "2027-01-01"})
            e["independent_origins"] = 2
        self.assertEqual(last_week(items)["decision"], "hold")

    def test_adding_future_events_changes_nothing_earlier(self):
        past = events(NORMAL + [10])
        later = copy.deepcopy(past[-3:])
        for e in later:
            e["incident_date"] = e["first_reported"] = "2026-03-18"
        longer = replay_events(past + later, "Cyberabad", START, END + dt.timedelta(weeks=1), ARTICLES)
        self.assertEqual(longer[:10], replay_events(past, "Cyberabad", START, END, ARTICLES))

    def test_lead_time_and_scoring_need_checked_truth(self):
        with self.assertRaises(ValueError):
            lead_time_days(END, dt.date(2026, 4, 1), "")
        self.assertEqual(lead_time_days(END, END + dt.timedelta(days=10), "simulated source"), 10)
        with self.assertRaises(ValueError):
            count_against_reference([1], [])
        self.assertEqual(count_against_reference([1, 2], [2, 3]), {"hits": 1, "false_flags": 1, "missed": 1})

    def test_news_replay_does_not_treat_empty_months_as_zero(self):
        rows = replay_news_volume()
        self.assertEqual((len(rows), rows[0]["status"]), (255, "no_data"))


class Privacy(unittest.TestCase):
    @staticmethod
    def row(count=5, year=2024, **extra):
        return {"area": "Cyberabad", "period": year, "category": "pocso", "count": count, **extra}

    def test_small_counts_hidden_and_zero_kept(self):
        got = [protected_view([self.row(c)])[0]["count"] for c in (0, 1, 9, 10, None)]
        self.assertEqual(got, ["0", "<10", "<10", "10", "not available"])

    def test_hidden_count_never_reaches_page_or_trend(self):
        view = protected_view([self.row(37, 2023), self.row(7, 2024)])
        self.assertEqual(view[1]["trend_from_previous_year"], "not shown")
        self.assertNotIn(">7<", build_page(view, True))

    def test_extra_detail_and_small_places_refused_without_echo(self):
        for bad in (self.row(headline="secret text"), {**self.row(), "area": "Gachibowli"},
                    {**self.row(), "period": "secret text"}, {**self.row(), "category": "narcotics"}):
            with self.assertRaises(ValueError) as caught:
                protected_view([bad])
            self.assertNotIn("secret", str(caught.exception))
            self.assertNotIn("Gachibowli", str(caught.exception))

    def test_duplicates_refused(self):
        with self.assertRaises(ValueError):
            protected_view([self.row(), self.row(20)])

    def test_sensitive_types_are_never_counted(self):
        with self.assertRaises(ValueError):
            weekly_counts([], "Cyberabad", START, END, crime_type="pocso")


class SettingsAndLocations(unittest.TestCase):
    def test_current_settings_pass(self):
        self.assertEqual(check_settings.problems(SETTINGS), [])

    def test_bad_settings_are_caught(self):
        for section, key, value in (("categories", "enabled", ["pocso"]), ("surge", "ewma_weight", 0),
                                    ("privacy", "store_personal_names", True), ("official", "years", [2024, 2022]),
                                    ("geo", "search_boxes", [])):
            changed = copy.deepcopy(SETTINGS)
            changed[section][key] = value
            self.assertTrue(check_settings.problems(changed), (section, key))

    def test_osm_query_uses_the_rectangles(self):
        self.assertIn("(1.00,2.00,3.00,4.00)", build_query([[1, 2, 3, 4]]))
        with self.assertRaises(ValueError):
            build_query([[3, 2, 1, 4]])

    def load(self, aliases="", confirmations=""):
        with tempfile.TemporaryDirectory() as folder:
            a, c = Path(folder) / "a.csv", Path(folder) / "c.csv"
            a.write_text("alias,key,confirmed_by\n" + aliases)
            c.write_text("type,key,name,police_area,source,confirmed_by\n" + confirmations)
            return geocode.load_places(aliases=a, confirmations=c)

    def test_police_area_needs_a_person_and_source(self):
        report = {"location_text": "Gachibowli"}
        self.assertEqual(geocode.area_info(report, self.load())["police_area"], "Unclear")
        done = self.load(confirmations="locality,gachibowli,Gachibowli,Cyberabad,simulated source,tester\n")
        self.assertEqual(geocode.area_info(report, done)["police_area"], "Cyberabad")
        for bad in ("locality,gachibowli,G,Cyberabad,,tester\n", "locality,gachibowli,G,Mars,src,tester\n"):
            with self.assertRaises(ValueError):
                self.load(confirmations=bad)

    def test_alias_used_only_when_confirmed(self):
        report = lambda p: geocode.add_location({"location_text": "Charlapalli"}, p)["geo_precision"]
        self.assertEqual(report(self.load("charlapalli,cherlapally,\n")), "unknown")
        self.assertEqual(report(self.load("charlapalli,cherlapally,tester\n")), "locality")

    def test_nearest_station_is_extra_information(self):
        places = self.load()
        info = geocode.area_info({"location_text": "Gachibowli"}, places)
        self.assertLessEqual(info["nearest_station_km"], SETTINGS["geo"]["nearest_station_max_km"])
        self.assertIsNone(geocode.area_info({"location_text": "Hyderabad"}, places)["nearest_station"])


class TrendCheck(unittest.TestCase):
    @staticmethod
    def side(count, year, **changes):
        return {"count": count, "area": "Cyberabad", "start": f"{year}-01-01", "end": f"{year}-12-31",
                "crime_type": "narcotics", **changes}

    def status(self, news_old, news_new, off_old=100, off_new=150):
        return trend_check(self.side(news_old, 2023), self.side(news_new, 2024),
                           self.side(off_old, 2023), self.side(off_new, 2024), 50)["status"]

    def test_flags(self):
        self.assertEqual(self.status(10, 14), "no_flag")
        self.assertEqual(self.status(10, 8), "check")    # opposite directions
        self.assertEqual(self.status(10, 30), "check")   # +200% against +50%
        self.assertEqual(self.status(0, 5), "not_computed")

    def test_not_comparable(self):
        result = trend_check(self.side(1, 2023, area="Unclear"), self.side(2, 2024),
                             self.side(3, 2023), self.side(4, 2024), 50)
        self.assertEqual(result["status"], "not_computed")


if __name__ == "__main__":
    unittest.main()
