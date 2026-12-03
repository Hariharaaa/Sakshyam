"""All label rows here are SIMULATED. The real test sheet is never opened.

Run from the project folder:  .venv/bin/python -m unittest discover -s analytics -v
"""
import csv, importlib.util, json, tempfile, unittest
from pathlib import Path

from labels_to_jsonl import COLUMNS, convert_file

EXPORTER = Path(__file__).resolve().parent.parent / "narcotics-data" / "labelling" / "export_labels.py"


def row(report_id="s1", **changes):
    base = dict(zip(COLUMNS, [report_id, "narcotics", "enforcement", "", "SIMULATED place",
                              "false", "FALSE", "false"]))
    return {**base, **changes}


class Convert(unittest.TestCase):
    def run_rows(self, rows, keep=False, fields=COLUMNS):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / "in.csv", Path(folder) / "out.jsonl"
            with open(source, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
                w.writeheader()
                w.writerows(rows)
            try:
                convert_file(source, target, keep)
            except ValueError:
                self.assertFalse(target.exists(), "nothing may be written when a row is bad")
                raise
            lines = [json.loads(x) for x in target.read_text(encoding="utf-8").splitlines()]
            with self.assertRaises(FileExistsError):
                convert_file(source, target, keep)
            return lines

    def test_field_names_and_values(self):
        self.assertEqual(self.run_rows([row()])[0], {
            "id": "s1", "is_crime_event": True, "crime_type": "narcotics", "kind": "enforcement",
            "location_text": "SIMULATED place", "hedging": False, "denial": False, "sensitive_category": False})

    def test_other_and_not_crime_have_no_crime_type(self):
        other, none = self.run_rows([row("a", crime_type="other", kind="incident"),
                                     row("b", crime_type="not_crime", kind="")])
        self.assertEqual((other["is_crime_event"], none["is_crime_event"]), (True, False))
        self.assertNotIn("crime_type", other)
        self.assertNotIn("crime_type", none)
        self.assertNotIn("kind", none)

    def test_keep_blanks_writes_null(self):
        got = self.run_rows([row(location_text="")], keep=True)[0]
        self.assertIsNone(got["incident_date"])
        self.assertIsNone(got["location_text"])
        self.assertNotIn("incident_date", self.run_rows([row()])[0])

    def test_sensitive_row_keeps_nothing_else(self):
        got = self.run_rows([row(sensitive_category="true", location_text="SIMULATED secret")])[0]
        self.assertEqual(got, {"id": "s1", "sensitive_category": True})

    def test_bad_rows_write_nothing(self):
        for bad in (row(crime_type="theft"), row(kind=""), row(kind="raid"), row(hedging="yes"),
                    row(incident_date="2026-02-30"), row(incident_date="01/02/2026"), row(report_id=""),
                    row(crime_type="not_crime")):
            with self.assertRaises(ValueError, msg=bad):
                self.run_rows([row("ok"), bad])

    def test_duplicates_empty_file_and_wrong_file(self):
        for rows, fields in (([row(), row()], COLUMNS), ([], COLUMNS), ([row()], ["report_id"])):
            with self.assertRaises(ValueError):
                self.run_rows(rows, fields=fields)

    def test_error_message_does_not_repeat_contents(self):
        with self.assertRaises(ValueError) as caught:
            self.run_rows([row(location_text="SIMULATED secret", kind="")])
        self.assertNotIn("secret", str(caught.exception))

    @unittest.skipUnless(EXPORTER.exists(), "labelling kit not included here")
    def test_columns_match_what_the_exporter_writes(self):
        spec = importlib.util.spec_from_file_location("export_labels", EXPORTER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(["report_id"] + module.SEVEN, COLUMNS)


if __name__ == "__main__":
    unittest.main()
