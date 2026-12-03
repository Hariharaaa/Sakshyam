"""All events and article counts here are SIMULATED.

Run from the project folder:  .venv/bin/python -m unittest discover -s analytics -v
"""
import unittest

from alert_checks import break_the_alert, coverage


def event(*outlets, origins=1, label="Reported"):
    return {"evidence_label": label, "independent_origins": origins, "sources": [{"outlet": o} for o in outlets]}


def separate(n):
    return [event(f"outlet {i}") for i in range(n)]


class BreakTheAlertTests(unittest.TestCase):
    def test_plan_example_is_held(self):
        r = break_the_alert([event("A"), event("A")] + separate(5), expected=2)
        self.assertTrue(r["full"]["still_unusual"])
        self.assertEqual((r["without_biggest_source"]["removed_outlet"], r["without_biggest_source"]["count"]), ("a", 5))
        self.assertAlmostEqual(r["without_biggest_source"]["p_value"], 0.0527, places=4)
        self.assertFalse(r["passed"])

    def test_wide_support_passes(self):
        r = break_the_alert(separate(10), expected=2)
        self.assertTrue(r["passed"], r["reasons"])
        self.assertEqual(r["without_biggest_event"]["count"], 9)

    def test_single_source_is_held(self):
        r = break_the_alert([event("A") for _ in range(10)], expected=2)
        self.assertEqual(r["without_biggest_source"]["count"], 0)
        self.assertFalse(r["passed"])

    def test_fails_if_one_event_makes_the_difference(self):
        r = break_the_alert(separate(7), expected=2)
        self.assertTrue(r["full"]["still_unusual"])
        self.assertFalse(r["passed"])
        self.assertIn("not unusual without the biggest event", r["reasons"])

    def test_copies_do_not_protect_an_event_but_two_origins_do(self):
        copies = [event("A", "B", origins=1) for _ in range(10)]
        self.assertEqual(break_the_alert(copies, 2)["without_biggest_source"]["count"], 0)
        independent = [event("A", "B", origins=2) for _ in range(10)]
        self.assertEqual(break_the_alert(independent, 2)["without_biggest_source"]["count"], 10)

    def test_outlet_spelling_case_is_ignored(self):
        r = break_the_alert([event("Outlet A"), event(" outlet a ")] + separate(5), 2)
        self.assertEqual(r["without_biggest_source"]["count"], 5)

    def test_unverified_and_debunked_never_count(self):
        extra = [event("x", label="Unverified"), event("y", label="Debunked")] * 5
        self.assertEqual(break_the_alert(separate(3) + extra, 2)["full"]["count"], 3)

    def test_events_without_sources_cannot_pass(self):
        self.assertFalse(break_the_alert([event() for _ in range(20)], 2)["passed"])

    def test_no_events_or_no_baseline_is_held(self):
        self.assertFalse(break_the_alert([], 2)["passed"])
        self.assertFalse(break_the_alert(separate(10), None)["passed"])


class CoverageTests(unittest.TestCase):
    def status(self, series):
        return coverage(series)["status"]

    def test_usual_volume_is_not_flagged(self):
        self.assertEqual(self.status([10] * 8 + [9]), "not_flagged")
        self.assertEqual(self.status([10] * 8 + [5]), "not_flagged")  # exactly half

    def test_low_data_cases(self):
        for series in ([], [10] * 8 + [4], [10] * 8 + [0], [10] * 8 + [None], [10] * 7 + [10],
                       [1] * 9, [0] * 20, [None] * 20 + [10]):
            self.assertEqual(self.status(series), "low_data", series)

    def test_one_spike_barely_moves_normal(self):
        self.assertEqual(coverage([10] * 8 + [500, 10])["normal"], 10)

    def test_never_says_safe(self):
        for series in ([10] * 9, [0] * 20):
            self.assertNotIn("safe", str(coverage(series)).lower())


if __name__ == "__main__":
    unittest.main()
