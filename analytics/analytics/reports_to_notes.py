"""Turns reports_unseen.csv from export_labels.py into the notes file the accuracy command reads.

    python3 analytics/reports_to_notes.py reports_unseen.csv notes_unseen.jsonl --labels answers_unseen.jsonl

WARNING: this file holds the held-out test headlines, which may contain names. Whoever builds
the extractor must not see it. Run the accuracy command with --no-llm so nothing goes to an
outside AI service.

Each headline is written the same way the pipeline's import-headlines command writes one:
Times of India, news, headline as the title, no article text, area hint "Hyderabad".
Only real rows are accepted. With --labels, the ids in both files must match exactly,
because the accuracy command silently skips a note that has no label.
"""
import csv, datetime as dt, json, re, sys
from collections import Counter
from pathlib import Path

COLUMNS = ["report_id", "data_type", "published_date", "report_text", "source_url"]


def _real_date(text):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return False
    try:
        dt.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _problems(row):
    out = []
    if not row["report_id"]:
        out.append("report_id is empty")
    if row["data_type"] != "real":
        out.append("data_type must be real (made-up rows must not be scored as Times of India headlines)")
    if not _real_date(row["published_date"]):
        out.append("published_date must be a real YYYY-MM-DD date")
    if not row["report_text"]:
        out.append("report_text is empty")
    return out


def to_note(row):
    return {"id": row["report_id"], "publisher": "Times of India", "source_type": "news",
            "url": row["source_url"], "published_at": f"{row['published_date']}T00:00:00+05:30",
            "title": row["report_text"], "text": "", "area_hint": "Hyderabad", "data_label": "replayed_news"}


def read_reports(path):
    """Checked rows. Any problem raises, naming rows by id only (never their contents)."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"not a reports file: missing columns {missing}")
        rows = [{c: (r[c] or "").strip() for c in COLUMNS} for r in reader]
    if not rows:
        raise ValueError("the file has no rows")
    errors = [f"{r['report_id'] or '(no id)'}: {p}" for r in rows for p in _problems(r)]
    errors += [f"{i}: report_id used twice" for i, n in Counter(r["report_id"] for r in rows).items() if i and n > 1]
    if errors:
        raise ValueError("nothing written:\n  " + "\n  ".join(errors))
    return rows


def label_ids(path):
    ids = []
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").split("\n"), 1):
        if line.strip():
            try:
                ids.append(json.loads(line)["id"])
            except (ValueError, KeyError, TypeError):
                raise ValueError(f"labels line {number} is not a JSON object with an id")
    return ids


def convert_file(source, target, labels=None):
    rows = read_reports(source)  # validate everything before creating the output
    if labels is not None:
        notes, labelled = {r["report_id"] for r in rows}, label_ids(labels)
        if len(labelled) != len(set(labelled)) or notes != set(labelled):
            raise ValueError("nothing written: reports and labels do not match one for one "
                             f"({len(notes - set(labelled))} reports without a label, "
                             f"{len(set(labelled) - notes)} labels without a report, "
                             f"{len(labelled) - len(set(labelled))} repeated labels)")
    with open(target, "x", encoding="utf-8") as f:  # "x": never overwrite
        for r in rows:
            f.write(json.dumps(to_note(r)) + "\n")  # ASCII output: no character can break a line
    return len(rows)


def main(args):
    labels = None
    if "--labels" in args:
        at = args.index("--labels")
        if at + 1 >= len(args):
            raise SystemExit("--labels needs a file")
        labels, args = args[at + 1], args[:at] + args[at + 2:]
    if len(args) != 2:
        raise SystemExit("use: reports_to_notes.py reports.csv notes.jsonl [--labels answers.jsonl]")
    if Path(args[1]).exists():
        raise SystemExit("the output file already exists; it was not overwritten")
    try:
        count = convert_file(args[0], args[1], labels)
    except (ValueError, OSError) as problem:
        raise SystemExit(str(problem))
    print(f"{count} notes written" + (" | ids match the labels" if labels else " | labels not checked"))


if __name__ == "__main__":
    main(sys.argv[1:])
