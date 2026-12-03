"""Coverage-ratio inputs here are SIMULATED. Government figures come from the project CSVs.

Run from the project folder:  .venv/bin/python -m unittest discover -s analytics -v
"""
import csv
import tempfile
import unittest
from pathlib import Path

from comparison import AREAS, DATA, build_page, build_summary, coverage_ratio, load_official, percent_change

SUMMARY = build_summary(load_official())


def side(**changes):
    return {"count": 10, "area": "Cyberabad", "start": "2024-01-01", "end": "2024-12-31",
            "crime_type": "narcotics", **changes}


class ComparisonTests(unittest.TestCase):
    def test_totals_match_the_handoff_table(self):
        got = {a["area"]: [r["total"] for r in a["years"]] for a in SUMMARY["areas"]}
        self.assertEqual(got, {"Cyberabad": [198, 298, 461], "Warangal": [82, 75, 151],
                               "Hyderabad + Railway Police": [351, 295, 407]})

    def test_changes_match_the_saved_changes_file(self):
        with open(DATA / "gov_year_changes.csv", newline="", encoding="utf-8-sig") as f:
            saved = {(r["area"], r["to_year"]): float(r["percent_change"]) for r in csv.DictReader(f)}
        for a in SUMMARY["areas"]:
            self.assertEqual(a["change_2022_2023_pct"], saved[(a["area"], "2023")])
            self.assertEqual(a["change_2023_2024_pct"], saved[(a["area"], "2024")])

    def test_zero_base_has_no_percent(self):
        self.assertIsNone(percent_change(0, 5))

    def test_ratio_only_when_comparable(self):
        self.assertEqual(coverage_ratio(side(), side(count=40))["ratio"], 0.25)

    def test_ratio_refused(self):
        bad = [side(area="Unclear"), side(area="Warangal"), side(end="2024-03-31"),
               side(crime_type="other"), side(count=None), None]
        for news in bad:
            result = coverage_ratio(news, side(count=40))
            self.assertIsNone(result["ratio"], news)
            self.assertTrue(result["reasons"])
        self.assertIsNone(coverage_ratio(side(), side(count=0))["ratio"])

    def test_other_areas_and_years_come_from_config(self):
        config = {"areas": ["Testville"], "years": [2018, 2019, 2020, 2021], "marked_years": [2019],
                  "news_reason": "Simulated.", "notes": ["Simulated."], "sources": []}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "simulated.csv"
            path.write_text("area,year,personal_use,trafficking,total,source,note\n" + "".join(
                f"Testville,{y},{n},{n},{2 * n},simulated,\n" for y, n in zip(config["years"], (500, 900, 1200, 4000))),
                encoding="utf-8")
            summary = build_summary(load_official(path, config), config)
            with self.assertRaises(ValueError):
                load_official(path, {**config, "years": [2021, 2022]})
        self.assertEqual(summary["title"], "Narcotics cases registered, 2018-2021")
        self.assertEqual(summary["areas"][0]["change_2018_2021_pct"], 700.0)
        page = build_page(summary, config)
        for text in ("Testville", "<th>2019*</th>", "2018→21 (3 years)", ">8000<"):
            self.assertIn(text, page)
        for old in ("Cyberabad", "2023*", "2022→"):
            self.assertNotIn(old, page)

    def test_page_shows_limits(self):
        page = build_page(SUMMARY)
        for text in AREAS + ["2023*", "different third-party source", "Coverage ratio: not computed",
                             "Reuse terms: cleared for every area figure shown here"]:
            self.assertIn(text, page)


if __name__ == "__main__":
    unittest.main()
