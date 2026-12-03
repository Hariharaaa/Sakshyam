"""All rows here are SIMULATED. The real test sheet is never opened.

Needs the labelling kit and a set-up pipeline folder (pipeline_check/sakshyam); skipped otherwise.
"""
import contextlib, datetime as dt, io, tempfile, unittest
from pathlib import Path

import run_accuracy
from test_reports_to_notes import simulated_sheet

READY = (run_accuracy.PIPELINE / ".venv" / "bin" / "python").exists() and run_accuracy.LABELLING.exists()


def sheet_row(report_id, **changes):
    base = dict(report_id=report_id, data_type="real", published_date="2021-03-04",
                report_text="SIMULATED ganja seized in Madhapur", source_url="https://example.invalid/a",
                split="unseen", crime_type="narcotics", kind="enforcement", incident_date="",
                location_text="Madhapur", location_precision="locality", area="Unclear", hedging="false",
                denial="false", sensitive_category="false", duplicate_group="", labeller="SIMULATED A",
                checker="SIMULATED B", check_status="agreed")
    return {**base, **changes}


class Summary(unittest.TestCase):
    def test_partial_and_small_samples_are_said_plainly(self):
        text = run_accuracy.summary(["kind  2/2 = 100%"], 25, 150, dt.datetime(2026, 1, 1))
        self.assertIn("25 of 150", text)
        self.assertIn("PARTIAL: the other 125 rows are not scored", text)
        self.assertIn("small sample", text)
        self.assertNotIn("PARTIAL", run_accuracy.summary([], 150, 150, dt.datetime(2026, 1, 1)))


@unittest.skipUnless(READY, "pipeline folder or labelling kit not available")
class OneCommand(unittest.TestCase):
    def run_sheet(self, rows):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name) / "runs"
        sheet = Path(folder.name) / "sheet.xlsx"
        simulated_sheet(sheet, rows)
        with contextlib.redirect_stdout(io.StringIO()):
            return run_accuracy.run(sheet=sheet, out=self.out)

    def test_scores_only_checked_rows_and_leaks_no_text(self):
        rows = [sheet_row("s1"), sheet_row("s2", location_text="SIMULATED wrong place"),
                sheet_row("s3", check_status="")]
        text = self.run_sheet(rows).read_text(encoding="utf-8")
        self.assertIn("Checked rows scored: 2 of 3", text)
        self.assertRegex(text, r"location_text\s+1/2 = 50%")
        self.assertIn("most common answer", text)
        self.assertRegex(text, r"kind\s+2/2 = 100%")
        for hidden in ("ganja", "Madhapur", "wrong place", "s1", "example.invalid"):
            self.assertNotIn(hidden, text)

    def ai_file(self, **changes):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "ai.csv"
        row = sheet_row("s1", labeller="AI (test)", checker="", check_status="ai_only", **changes)
        path.write_text(",".join(row) + ",notes\n" + ",".join(row.values()) + ",\n", encoding="utf-8")
        return path

    def run_ai(self, labels):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name) / "runs"
        sheet = Path(folder.name) / "sheet.xlsx"
        simulated_sheet(sheet, [sheet_row("s1", labeller="", checker="", check_status="")])
        with contextlib.redirect_stdout(io.StringIO()):
            return run_accuracy.run(sheet=sheet, out=self.out, ai_labels=labels)

    def test_ai_labels_are_never_reported_as_accuracy(self):
        result = self.run_ai(self.ai_file())
        self.assertEqual(result.name, "SCORES_AI_LABELS_NOT_ACCURACY.txt")
        self.assertTrue(result.read_text(encoding="utf-8").startswith("AI-MADE ANSWERS. NOT CHECKED"))
        self.assertFalse(list(self.out.rglob("SCORES_TO_SEND.txt")))

    def test_ai_mode_refuses_rows_that_name_a_checker(self):
        path = self.ai_file()
        path.write_text(path.read_text(encoding="utf-8").replace("AI (test),,", "AI (test),Someone,"), encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.run_ai(path)

    def test_unlabelled_sheet_gives_no_score(self):
        with self.assertRaises(SystemExit):
            self.run_sheet([sheet_row("s1", check_status="")])
        self.assertEqual(list(self.out.iterdir()), [])

    def test_one_person_as_both_labeller_and_checker_gives_no_score(self):
        with self.assertRaises(SystemExit):
            self.run_sheet([sheet_row("s1", checker="SIMULATED A")])
        self.assertFalse(list(self.out.rglob("SCORES_TO_SEND.txt")))


if __name__ == "__main__":
    unittest.main()
