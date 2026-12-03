"""All counts and events here are SIMULATED.

Run from the project folder:  .venv/bin/python -m unittest discover -s analytics -v
"""
import datetime as dt
import unittest
from decimal import Decimal, localcontext

from surge import SETTINGS, detect, poisson_tail, weekly_counts

NORMAL = [2, 1, 3, 2, 2, 1, 2, 3]


def event(day="2026-01-06", area="Cyberabad", label="Reported", crime="narcotics"):
    return {"incident_date": day, "commissionerate": area, "evidence_label": label, "crime_type": crime}


class SurgeTests(unittest.TestCase):
    def test_poisson_matches_plan_examples(self):
        self.assertAlmostEqual(poisson_tail(7, 2), 0.0045, places=4)
        self.assertAlmostEqual(poisson_tail(5, 2), 0.0527, places=4)
        self.assertEqual(poisson_tail(0, 2), 1.0)

    def test_poisson_matches_high_precision_sum(self):
        def reference(observed, expected):
            with localcontext() as ctx:
                ctx.prec = 80
                lam = Decimal(str(expected))
                term = total = (-lam).exp()
                for k in range(1, observed):
                    term *= lam / k
                    total += term
                return float(1 - total) if observed else 1.0

        for expected in (0.5, 2, 30, 600, 750, 800, 2000, 5000):
            spread = max(1, round(expected ** 0.5))
            for observed in {0, 1, int(expected), int(expected) + 1, max(0, int(expected) - 3 * spread),
                             int(expected) + 3 * spread, int(expected) + 6 * spread}:
                want, got = reference(observed, expected), poisson_tail(observed, expected)
                self.assertAlmostEqual(got, want, delta=max(want * 1e-8, 1e-15), msg=(observed, expected))

    def test_large_counts_can_still_be_flagged(self):
        self.assertTrue(detect([800] * 8 + [1000])[-1]["candidate"])
        self.assertFalse(detect([800] * 8 + [800])[-1]["candidate"])

    def test_spike_is_candidate_and_normal_week_is_not(self):
        self.assertTrue(detect(NORMAL + [9])[-1]["candidate"])
        self.assertFalse(detect(NORMAL + [2])[-1]["candidate"])

    def test_later_weeks_never_change_earlier_results(self):
        series = NORMAL + [9, 0, 4, 12, 1, 2]
        full = detect(series)
        for end in range(1, len(series) + 1):
            self.assertEqual(detect(series[:end]), full[:end])

    def test_current_week_is_not_in_its_own_baseline(self):
        self.assertEqual(detect(NORMAL + [2])[-1]["expected"], detect(NORMAL + [50])[-1]["expected"])

    def test_no_candidate_without_enough_history(self):
        short = [0] * (SETTINGS["min_history_weeks"] - 1) + [50]
        self.assertEqual(detect(short)[-1]["status"], "not_enough_history")
        self.assertFalse(detect(short)[-1]["candidate"])

    def test_one_report_after_zeros_is_not_candidate(self):
        self.assertFalse(detect([0] * 10 + [1])[-1]["candidate"])

    def test_missing_week_is_not_zero(self):
        with_gap = detect(NORMAL + [None, None, 2])
        self.assertEqual(with_gap[len(NORMAL)]["status"], "no_data")
        self.assertEqual(with_gap[-1]["expected"], detect(NORMAL + [2])[-1]["expected"])
        gaps_do_not_count_as_history = detect([None] * 20 + [9])
        self.assertEqual(gaps_do_not_count_as_history[-1]["status"], "not_enough_history")


class WeeklyCountTests(unittest.TestCase):
    FIRST, LAST = dt.date(2026, 1, 5), dt.date(2026, 1, 25)  # three full weeks

    def counts(self, events, **kw):
        return weekly_counts(events, "Cyberabad", self.FIRST, self.LAST, **kw)[1]

    def test_counts_by_week_and_fills_zero_weeks(self):
        self.assertEqual(self.counts([event(), event("2026-01-11"), event("2026-01-19")]), [2, 0, 1])

    def test_excluded_events(self):
        excluded = [event(label="Unverified"), event(label="Debunked"), event(label=None),
                    event(area="Unclear"), event(area="Warangal"), event(crime="other"),
                    event(day=None), event(day="2026-02-10")]
        self.assertEqual(self.counts(excluded), [0, 0, 0])

    def test_failed_collection_week_is_none(self):
        self.assertEqual(self.counts([event()], missing_weeks=[dt.date(2026, 1, 12)]), [1, None, 0])

    def test_partial_weeks_are_left_out(self):
        weeks, _ = weekly_counts([], "Cyberabad", dt.date(2026, 1, 7), dt.date(2026, 1, 22))
        self.assertEqual(weeks, [dt.date(2026, 1, 12)])


if __name__ == "__main__":
    unittest.main()
