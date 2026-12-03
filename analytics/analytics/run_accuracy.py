"""One command from the labelled sheet to a score file that is safe to send.

    .venv/bin/python analytics/run_accuracy.py

It checks the sheet, converts the checked rows, runs the pipeline's accuracy command with
--no-llm (nothing goes to an outside AI service) and writes SCORES_TO_SEND.txt, which holds
totals only. It does not label anything and cannot tell how the answers were made.

    .venv/bin/python analytics/run_accuracy.py --ai-labels path/to/ai_labels.csv

scores against labels an AI made instead. Nobody has checked those, so the result is agreement
with an AI, NOT accuracy, and the score file is named and headed to say so.

The other files in each run folder hold test headlines and answers. Whoever builds the
extractor must not see them. Each run uses a new folder, so nothing is overwritten.
"""
import argparse, csv, datetime as dt, json, os, re, shutil, subprocess, sys
from collections import Counter
from pathlib import Path

import labels_to_jsonl
import reports_to_notes

PROJECT = Path(__file__).resolve().parent.parent
LABELLING = PROJECT / "narcotics-data" / "labelling"
SHEET = PROJECT / "narcotics-data" / "toi_output" / "test_sheet_to_label.xlsx"
PIPELINE = PROJECT / "pipeline_check" / "sakshyam"
SCORE_LINE = re.compile(r"[a-z_]+\s+\d+/\d+ = \d+%")
FIELDS = ("is_crime_event", "crime_type", "kind", "incident_date", "location_text", "hedging", "denial",
          "sensitive_category")
SECRETS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")


def _sheet(sheet):
    sys.path.insert(0, str(LABELLING))
    from export_labels import fix_values, read_sheet
    return [fix_values(r) for r in read_sheet(Path(sheet)) if r.get("report_id")]


def baseline_lines(answers):
    """What a program that ignores the headline would score: per field, always the most common answer."""
    rows = [json.loads(x) for x in Path(answers).read_text(encoding="utf-8").split("\n") if x.strip()]
    out = []
    for field in FIELDS:
        values = [(r[field] or "").lower() if field == "location_text" else r[field] for r in rows if field in r]
        if values:
            value, count = Counter(values).most_common(1)[0]
            out.append(f"{field:22s} {count}/{len(values)} = {count / len(values):.0%}")
    return ["Compare: ALWAYS giving the most common answer, without reading anything, would score:", *out,
            "A score no better than its line here does not show the extractor is doing anything useful."]


def summary(score_lines, checked, total, when):
    partial = f" PARTIAL: the other {total - checked} rows are not scored." if checked < total else ""
    return "\n".join([
        f"Sakshyam extraction scores, {when:%d %b %Y %H:%M}",
        f"Checked rows scored: {checked} of {total}.{partial}",
        "", *score_lines, "",
        "How to read this:",
        "- Times of India headlines only. Not police press notes.",
        "- Rule-based extraction. Claude was not used.",
        "- Each line has its own total. A blank answer matched by a blank result counts as correct.",
        "- Answers come from the team's labeller-and-checker sheet. This script cannot check how they were made.",
        f"- {checked} rows is a small sample: do not read these as general accuracy." if checked < 100 else
        "- This does not measure alert accuracy or warning time.",
    ]) + "\n"


def ai_summary(score_lines, scored, total, judgement, when):
    return "\n".join([
        "AI-MADE ANSWERS. NOT CHECKED BY ANY PERSON. THIS IS NOT ACCURACY.",
        f"Sakshyam: how often the rule-based extraction matched an AI's labels, {when:%d %b %Y %H:%M}",
        f"Rows compared: {scored} of {total}. Rows the AI itself marked as judgement calls: {judgement}.",
        "", *score_lines, "",
        "How to read this:",
        "- Each line means 'same as the AI's label', not 'correct'.",
        "- Labels were made by Claude, an AI, from headlines only. No person labelled or checked them.",
        "- Not independent: the AI had read the extractor's code and keyword lists before labelling.",
        "- Times of India headlines only. Rule-based extraction; Claude was not used to extract.",
        "- Each line has its own total. A blank answer matched by a blank result counts as a match.",
        "- Lines where almost every label has the same value (dates, hedging, denial, sensitive) say very little.",
        "- Do not present any number here as accuracy, precision or a human-checked test.",
    ]) + "\n"


def run(sheet=SHEET, pipeline=PIPELINE, out=LABELLING / "accuracy_runs", now=None, ai_labels=None):
    sheet, pipeline, out = Path(sheet).resolve(), Path(pipeline).resolve(), Path(out).resolve()
    python = pipeline / ".venv" / "bin" / "python"
    if not python.exists():
        raise SystemExit(f"pipeline is not set up: {python} is missing")
    now = now or dt.datetime.now()
    folder = out / f"run_{now:%Y%m%d_%H%M%S_%f}"
    folder.mkdir(parents=True)
    export = folder / "export"
    if ai_labels:
        answers = Path(ai_labels).resolve()
        with open(answers, newline="", encoding="utf-8-sig") as f:
            labelled = {r["report_id"]: r for r in csv.DictReader(f)}
        if not labelled or any(not r.get("labeller", "").startswith("AI") or r.get("checker") for r in labelled.values()):
            shutil.rmtree(folder)
            raise SystemExit("stopped: this mode is only for rows marked as AI-labelled with no checker")
        export.mkdir()
        with open(export / "reports_unseen.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=reports_to_notes.COLUMNS, extrasaction="ignore")
            w.writeheader()
            w.writerows(r for r in _sheet(sheet) if r["report_id"] in labelled)
    else:
        exported = subprocess.run([sys.executable, str(LABELLING / "export_labels.py"), str(sheet), str(export)],
                                  capture_output=True, text=True)
        print(exported.stdout.strip())
        if exported.returncode:
            if not any(folder.iterdir()):
                folder.rmdir()
            raise SystemExit(exported.stderr.strip() or "stopped: fix the sheet, then run this again")
        answers = export / "answers_unseen.csv"
    with open(answers, newline="", encoding="utf-8-sig") as f:
        checked = sum(1 for _ in csv.DictReader(f))
    if not checked:
        shutil.rmtree(folder)
        raise SystemExit("stopped: no checked rows in the unseen split")
    try:
        labels_to_jsonl.convert_file(answers, folder / "answers.jsonl", keep_blanks=True)
        reports_to_notes.convert_file(export / "reports_unseen.csv", folder / "notes.jsonl", folder / "answers.jsonl")
    except ValueError as problem:
        raise SystemExit(str(problem))
    env = {k: v for k, v in os.environ.items() if k not in SECRETS}
    env["PYTHONPATH"] = str(pipeline)
    scored = subprocess.run([str(python), "-B", "-c", "from sakshyam_trust.cli import main; main()", "accuracy",
                             str(folder / "notes.jsonl"), str(folder / "answers.jsonl"), "--no-llm"],
                            cwd=pipeline, env=env, capture_output=True, text=True)
    lines = [x for x in scored.stdout.splitlines() if SCORE_LINE.fullmatch(x.strip())]
    if scored.returncode or not lines:
        # Only the last error line: a full traceback could quote a headline.
        last = (scored.stderr.strip().splitlines() or ["no scores were printed"])[-1]
        raise SystemExit(f"the accuracy command failed: {last[:200]}")
    total = len(_sheet(sheet))
    lines = [*lines, "", *baseline_lines(folder / "answers.jsonl")]
    if ai_labels:
        judgement = sum(r.get("notes", "").startswith("judgement") for r in labelled.values())
        result = folder / "SCORES_AI_LABELS_NOT_ACCURACY.txt"
        result.write_text(ai_summary(lines, checked, total, judgement, now), encoding="utf-8")
    else:
        result = folder / "SCORES_TO_SEND.txt"
        result.write_text(summary(lines, checked, total, now), encoding="utf-8")
    print("\n" + result.read_text(encoding="utf-8"))
    print(f"Send only this file:\n  {result}")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Score the checked rows of the labelled sheet.")
    ap.add_argument("--sheet", default=SHEET)
    ap.add_argument("--pipeline", default=PIPELINE, help="folder with sakshyam_trust and its .venv")
    ap.add_argument("--out", default=LABELLING / "accuracy_runs")
    ap.add_argument("--ai-labels", help="compare with an AI-labelled CSV instead (not accuracy)")
    a = ap.parse_args()
    run(a.sheet, a.pipeline, a.out, ai_labels=a.ai_labels)
