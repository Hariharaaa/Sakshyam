"""Turns the checked-label CSV from export_labels.py into the JSONL the accuracy command asks for.

    python3 analytics/labels_to_jsonl.py answers_unseen.csv answers_unseen.jsonl

WARNING: answers for the "unseen" split are the held-out test answers. Whoever builds the
extractor must not see the input or the output. Someone else runs the scoring.

Request this follows: "JSONL with id plus any of: is_crime_event, crime_type, kind,
incident_date, location_text, hedging, denial, sensitive_category", same values as the
extraction schema. The accuracy command itself has NOT been run against this output.

Choices made here (confirm with the accuracy command's owner):
  - sheet "not_crime": is_crime_event false; no crime_type (the schema has no such value).
  - sheet "other": is_crime_event true; no crime_type, because the sheet's "other" means ANY
    other crime while the schema has separate types.
  - blank values are left out, so they are not scored. --keep-blanks writes them as null.
    Leaving them out hides cases where an extractor invents a date or place.
  - sensitive rows keep only id and sensitive_category.
"""
import csv, datetime as dt, json, re, sys
from collections import Counter
from pathlib import Path

COLUMNS = ["report_id", "crime_type", "kind", "incident_date", "location_text",
           "hedging", "denial", "sensitive_category"]
CRIME_TYPES = {"narcotics", "other", "not_crime"}
BOOLEANS = ("hedging", "denial", "sensitive_category")


def _problems(row):
    out = []
    if not row["report_id"]:
        out.append("report_id is empty")
    if row["crime_type"] not in CRIME_TYPES:
        out.append("crime_type must be narcotics, other or not_crime")
    elif row["crime_type"] == "not_crime" and row["kind"]:
        out.append("kind must be blank for not_crime")
    elif row["crime_type"] != "not_crime" and not row["kind"]:
        out.append("kind is missing")
    if row["kind"] not in {"", "incident", "enforcement"}:
        out.append("kind must be incident, enforcement or blank")
    out += [f"{name} must be true or false" for name in BOOLEANS if row[name] not in {"true", "false"}]
    date = row["incident_date"]
    if date:
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                raise ValueError
            dt.date.fromisoformat(date)
        except ValueError:
            out.append("incident_date must be a real YYYY-MM-DD date or blank")
    return out


def convert_row(row, keep_blanks=False):
    if row["sensitive_category"] == "true":
        return {"id": row["report_id"], "sensitive_category": True}
    out = {"id": row["report_id"], "is_crime_event": row["crime_type"] != "not_crime"}
    if row["crime_type"] == "narcotics":
        out["crime_type"] = "narcotics"
    for name in ("kind", "incident_date", "location_text"):
        if row[name]:
            out[name] = row[name]
        elif keep_blanks and not (name == "kind" and not out["is_crime_event"]):
            out[name] = None
    out.update({name: row[name] == "true" for name in BOOLEANS})
    return out


def read_answers(path):
    """Checked rows. Any problem raises, naming rows by id only (never their contents)."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"not an answers file: missing columns {missing}")
        rows = [{c: (r[c] or "").strip() for c in COLUMNS} for r in reader]
    if not rows:
        raise ValueError("the file has no rows")
    for r in rows:
        for name in BOOLEANS:
            r[name] = r[name].lower()
    errors = [f"{r['report_id'] or '(no id)'}: {p}" for r in rows for p in _problems(r)]
    errors += [f"{i}: report_id used twice" for i, n in Counter(r["report_id"] for r in rows).items() if i and n > 1]
    if errors:
        raise ValueError("nothing written:\n  " + "\n  ".join(errors))
    return rows


def convert_file(source, target, keep_blanks=False):
    rows = read_answers(source)  # validate everything before creating the output
    with open(target, "x", encoding="utf-8") as f:  # "x": never overwrite
        for r in rows:
            f.write(json.dumps(convert_row(r, keep_blanks)) + "\n")  # ASCII: no character can break a line
    return {"rows": len(rows),
            "crime_type_left_out": sum(r["crime_type"] != "narcotics" or r["sensitive_category"] == "true" for r in rows)}


def main(args):
    keep = "--keep-blanks" in args
    paths = [a for a in args if a != "--keep-blanks"]
    if len(paths) != 2:
        raise SystemExit("use: labels_to_jsonl.py answers.csv output.jsonl [--keep-blanks]")
    if Path(paths[1]).exists():
        raise SystemExit("the output file already exists; it was not overwritten")
    try:
        done = convert_file(paths[0], paths[1], keep)
    except (ValueError, OSError) as problem:
        raise SystemExit(str(problem))
    print(f"{done['rows']} rows written | rows without crime_type: {done['crime_type_left_out']}")


if __name__ == "__main__":
    main(sys.argv[1:])
