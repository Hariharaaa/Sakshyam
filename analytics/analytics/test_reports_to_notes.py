"""All rows here are SIMULATED. The real test sheet is never opened.

Run from the project folder:  .venv/bin/python -m unittest discover -s analytics -v
"""
import contextlib, csv, importlib.util, io, json, tempfile, unittest, zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import labels_to_jsonl
from reports_to_notes import COLUMNS, convert_file

EXPORTER = Path(__file__).resolve().parent.parent / "narcotics-data" / "labelling" / "export_labels.py"


def row(report_id="s1", **changes):
    base = dict(zip(COLUMNS, [report_id, "real", "2021-03-04", "SIMULATED headline", "https://example.invalid/a"]))
    return {**base, **changes}


def write_csv(path, rows, fields=COLUMNS):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


class Notes(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.source, self.target, self.labels = (self.dir / n for n in ("r.csv", "notes.jsonl", "labels.jsonl"))

    def run_rows(self, rows, label_ids=None, fields=COLUMNS):
        write_csv(self.source, rows, fields)
        if label_ids is not None:
            self.labels.write_text("".join(json.dumps({"id": i}) + "\n" for i in label_ids), encoding="utf-8")
        try:
            convert_file(self.source, self.target, None if label_ids is None else self.labels)
        except ValueError:
            self.assertFalse(self.target.exists(), "nothing may be written when something is wrong")
            raise
        return [json.loads(x) for x in self.target.read_text(encoding="utf-8").splitlines()]

    def test_note_has_the_fields_the_pipeline_reads(self):
        self.assertEqual(self.run_rows([row()], ["s1"])[0], {
            "id": "s1", "publisher": "Times of India", "source_type": "news", "url": "https://example.invalid/a",
            "published_at": "2021-03-04T00:00:00+05:30", "title": "SIMULATED headline", "text": "",
            "area_hint": "Hyderabad", "data_label": "replayed_news"})

    def test_odd_characters_cannot_split_a_line(self):
        got = self.run_rows([row(report_text="SIMULATED a b\x85c, \"quoted\" తెలుగు")])
        self.assertEqual(len(got), 1)  # the accuracy command reads the file with splitlines()
        self.assertIn("తెలుగు", got[0]["title"])

    def test_never_overwrites(self):
        self.run_rows([row()])
        with self.assertRaises(FileExistsError):
            convert_file(self.source, self.target)

    def test_bad_rows_write_nothing(self):
        for bad in (row("b", data_type="simulated"), row("b", published_date=""),
                    row("b", published_date="2021-02-30"), row("b", report_text=""), row(""), row("ok")):
            with self.assertRaises(ValueError, msg=bad):
                self.run_rows([row("ok"), bad])
        for rows, fields in (([], COLUMNS), ([row()], ["report_id"])):
            with self.assertRaises(ValueError):
                self.run_rows(rows, fields=fields)

    def test_labels_must_match_one_for_one(self):
        for ids in ([], ["s1"], ["s1", "s2", "s3"], ["s1", "s2", "s2"]):
            with self.assertRaises(ValueError, msg=ids):
                self.run_rows([row("s1"), row("s2")], ids)

    def test_error_message_does_not_repeat_contents(self):
        with self.assertRaises(ValueError) as caught:
            self.run_rows([row(report_text="SIMULATED secret", published_date="x")])
        self.assertNotIn("secret", str(caught.exception))


def simulated_sheet(path, rows):
    """A tiny workbook with one tab called Labels, in the form export_labels.py reads."""
    header = list(rows[0])
    cell = lambda c, r, v: f'<c r="{chr(65 + c) if c < 26 else "A" + chr(39 + c)}{r}" t="inlineStr"><is><t>{escape(v)}</t></is></c>'
    body = "".join(f"<row>{''.join(cell(c, n, v) for c, v in enumerate(line))}</row>"
                   for n, line in enumerate([header] + [[r[h] for h in header] for r in rows], 1))
    main = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {main} xmlns:r="http://schemas.openxmlformats.org/officeDocument/'
                   '2006/relationships"><sheets><sheet name="Labels" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="rId1" '
                   'Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {main}><sheetData>{body}</sheetData></worksheet>")


@unittest.skipUnless(EXPORTER.exists(), "labelling kit not included here")
class FullChain(unittest.TestCase):
    def test_sheet_to_both_files(self):
        spec = importlib.util.spec_from_file_location("export_labels", EXPORTER)
        exporter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(exporter)
        base = dict(report_id="s1", data_type="real", published_date="2021-03-04",
                    report_text="SIMULATED headline", source_url="https://example.invalid/a", split="unseen",
                    crime_type="narcotics", kind="enforcement", incident_date="", location_text="",
                    location_precision="unknown", area="Unclear", hedging="false", denial="false",
                    sensitive_category="false", duplicate_group="", labeller="SIMULATED A",
                    checker="SIMULATED B", check_status="agreed")
        rows = [base, {**base, "report_id": "s2"}, {**base, "report_id": "s3", "check_status": ""}]
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            simulated_sheet(out / "sheet.xlsx", rows)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(exporter.main(out / "sheet.xlsx", out / "export"), 0)
            labels_to_jsonl.convert_file(out / "export" / "answers_unseen.csv", out / "labels.jsonl", True)
            count = convert_file(out / "export" / "reports_unseen.csv", out / "notes.jsonl", out / "labels.jsonl")
            self.assertEqual(count, 2)  # the unfinished row is in neither file


if __name__ == "__main__":
    unittest.main()
