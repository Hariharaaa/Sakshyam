"""Batch run over replayed records: extract -> privacy -> dedup -> weekly replay -> Alert Passport.

    uv run --env-file .env sakshyam-trust run data/mock/press_notes.jsonl --out out/ [--db] [--no-llm]
    uv run --env-file .env sakshyam-trust accuracy notes.jsonl labels.jsonl
    uv run sakshyam-trust import-headlines dev_headlines_clean.csv data/toi/headlines.jsonl

Input: JSONL, one note per line: {id, publisher, source_type, url, published_at, title, text, data_label?}.
source_type is one of news | official_press_note | official_statistics.
"""
import argparse
import csv
import json
import os
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import anthropic

from . import CFG, guru
from .dedup import build_events, embed, embed_text
from .extract import extract, extract_fields
from .passport import eligible, run_passport
from .privacy import is_sensitive

DET = CFG["detect"]


def _read(path: str) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def _client(use_llm: bool) -> anthropic.Anthropic | None:
    if use_llm and os.environ.get("ANTHROPIC_API_KEY"):
        return anthropic.Anthropic()
    print("No LLM in use: rule-based fallback extraction.")
    return None


def _monday(d: str) -> date:
    x = date.fromisoformat(d)
    return x - timedelta(days=x.weekday())


def _surge_settings() -> dict:
    """config.toml [detect], under the names Guru's detector uses."""
    return {"poisson_p_below": DET["p_threshold"], "ewma_weight": DET["ewma_alpha"],
            "min_history_weeks": DET["min_history_weeks"], "expected_floor": DET["min_baseline"],
            **{k: DET[k] for k in ("max_weeks_held_out", "slow_rise_recent_weeks", "slow_rise_reference_weeks")}}


def read_coverage(path: str) -> dict:
    """CSV with columns area, week_start (a Monday), articles. A blank count means collection FAILED
    that week: the week is "no data" for the surge test, never zero. Counts are all articles collected
    for the area, not just crime reports. Never fill this with made-up numbers."""
    out: dict = defaultdict(dict)
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            week = date.fromisoformat(row["week_start"].strip())
            if week.weekday() != 0:
                raise ValueError(f"coverage file: {week} is not a Monday")
            count = row["articles"].strip()
            out[row["area"].strip()][week] = int(count) if count else None
    return out


def replay(events: list[dict], coverage_counts: dict | None = None, watch: list | None = None) -> list[dict]:
    """Play the weeks in order; each week sees only earlier weeks (no look-ahead).

    The weekly test is Guru's surge.detect: EWMA + Poisson, with flagged weeks held out of the normal level
    for a while. A "slow rise" is only a prompt to look: it goes into `watch`, never into the alerts.
    """
    surge, checks = guru.load("surge"), guru.load("alert_checks")
    series: dict[tuple, dict[date, list]] = defaultdict(lambda: defaultdict(list))
    for e in events:
        if e["commissionerate"]:
            series[(e["commissionerate"], e["crime_type"])][_monday(e["incident_date"])].append(e)
    alerts = []
    for (area, crime), weeks in sorted(series.items()):
        first, last = min(weeks), max(weeks)
        timeline = [first + timedelta(weeks=i) for i in range((last - first).days // 7 + 1)]
        articles = (coverage_counts or {}).get(area, {})
        failed = {w for w, n in articles.items() if n is None}
        counts = [None if w in failed else len(eligible(weeks.get(w, []))) for w in timeline]
        # detect judges every week from earlier weeks only, so one pass over the series is enough.
        for i, (week, row) in enumerate(zip(timeline, surge.detect(counts, _surge_settings()))):
            if row["status"] != "tested":
                continue
            if not row["candidate"]:
                if row["slow_rise"] and watch is not None:
                    watch.append({"area": area, "crime_type": crime, "week_start": week.isoformat(),
                                  "note": "slow rise: a prompt to look, not an alert", "p_value": row["slow_rise_p"]})
                continue
            lam = row["expected"]
            past = [w for w in timeline[:i] if w not in failed]
            current = weeks.get(week, [])
            past_ok = [e for w in past for e in eligible(weeks.get(w, []))]
            history = {
                "usual_enforcement_share": (sum(e["kind"] == "enforcement" for e in past_ok) / len(past_ok)
                                            if past_ok else 0.5),
                "usual_weekly_records": sum(e["report_count"] for w in past for e in weeks.get(w, [])) / len(past),
                "usual_records_per_event": (sum(e["report_count"] for w in past for e in weeks.get(w, []))
                                            / max(1, sum(len(weeks.get(w, [])) for w in past))),
            }
            if articles:
                history["article_coverage"] = checks.coverage([articles.get(w) for w in timeline[:i + 1]])
            ok = eligible(current)
            if any("police_area" in e for e in ok):
                history["police_area_support"] = {"supported": sum(e.get("police_area") == area for e in ok),
                                                  "of": len(ok)}
            alert = {"alert_id": f"alt_{area}_{crime}_{week}".lower().replace(" ", "_"), "area": area,
                     "crime_type": crime, "week_start": week.isoformat(), "baseline": lam}
            result = run_passport(alert, current, history)
            labels = {e["data_label"] for e in current}  # MOCK wins if mixed, so made-up data is never passed off as real
            result["data_label"] = "MOCK" if "MOCK" in labels else "+".join(sorted(labels))
            alerts.append(result)
    return alerts


def add_map_points(reports: list[dict]) -> None:
    """Guru's geocoder adds lat, lng, geo_precision and h3_cell, plus the police area it can support
    (police_area, "Unclear" unless an official station list or a confirmed place settles it) and what the
    point is (point_basis). It never changes district_or_commissionerate."""
    geo = guru.load("geocode")
    places = geo.load_places()
    for report in reports:
        geo.add_location(report, places)
        info = geo.area_info(report, places)
        report.update({k: info[k] for k in ("police_area", "police_area_basis", "point_basis")})
    print(f"Map points: {sum(r['lat'] is not None for r in reports)} of {len(reports)} reports; police area "
          f"supported for {sum(r['police_area'] != 'Unclear' for r in reports)}. "
          "Show '(c) OpenStreetMap contributors' with the map.")


def run(args) -> None:
    notes = _read(args.notes)
    client = _client(not args.no_llm)
    reports, kept_notes, drops = [], [], Counter()
    for note in notes:
        report, reason = extract(note, client)
        if report:
            reports.append(report)
            kept_notes.append(note)
        else:
            drops[reason] += 1  # count only: nothing about a dropped note is kept
    add_map_points(reports)
    vecs = embed([embed_text(n) for n in kept_notes]) if reports else []
    events = build_events(reports, vecs)
    watch: list[dict] = []
    alerts = replay(events, read_coverage(args.coverage) if args.coverage else None, watch)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("reports", reports), ("events", events), ("alerts", alerts), ("watch", watch)):
        (out / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    if args.db:
        from .db import save
        save(reports, vecs, events, alerts)

    print(f"{len(notes)} notes -> {len(reports)} reports -> {len(events)} events -> {len(alerts)} candidate alerts")
    print("dropped:", dict(drops) or "none")
    print(f"watch (slow rise, not alerts): {len(watch)} weeks")
    for a in alerts:
        print(f"  {a['alert_id']}: {a['passport_status']} (observed {a['observed']}, baseline {a['baseline']}, "
              f"p={a['p_value']:.4f})")
        for c in a["checks"]:
            print(f"    [{c['status']}] {c['check']}: {c['detail']}")


FIELDS = ["is_crime_event", "crime_type", "kind", "incident_date", "location_text", "hedging", "denial",
          "sensitive_category"]


def accuracy(args) -> None:
    """Score extraction against Guru's hand-labelled set (same fields as the extraction schema, plus `id`)."""
    labels = {r["id"]: r for r in _read(args.labels)}
    client = _client(not args.no_llm)
    if client is not None:
        print("Only MOCK notes are sent to the model. All other notes are scored with the rules.")
    hits, totals = Counter(), Counter()
    for note in _read(args.notes):
        gold = labels.get(note["id"])
        if not gold:
            continue
        text = f"{note.get('title', '')}. {note['text']}"
        if is_sensitive(text):  # sensitive notes never reach the model
            pred = {"sensitive_category": True, "is_crime_event": True}
        else:
            pred = extract_fields(note, client)[0].model_dump()
        for f in FIELDS:
            if f in gold and f in pred:
                a, b = gold[f], pred[f]
                same = (a or "").lower() == (b or "").lower() if f == "location_text" else a == b
                hits[f] += same
                totals[f] += 1
    for f in FIELDS:
        if totals[f]:
            print(f"{f:22s} {hits[f]}/{totals[f]} = {hits[f] / totals[f]:.0%}")


def import_headlines(args) -> None:
    """Guru's Times of India headline CSV -> input JSONL. Headlines only: there is no article text."""
    with open(args.csv, newline="") as f, open(args.out, "w") as out:
        n = 0
        for row in csv.DictReader(f):
            out.write(json.dumps({
                "id": row["report_id"], "publisher": "Times of India", "source_type": "news",
                "url": "https://doi.org/10.7910/DVN/DPQMQH",  # dataset record; per-article links are not in it
                "published_at": f"{row['publish_date']}T00:00:00+05:30", "title": row["headline_text"], "text": "",
                "area_hint": "Hyderabad",  # city.hyderabad section: metro-wide, so area level at best
                "data_label": "replayed_news"}) + "\n")
            n += 1
    print(f"{n} headlines -> {args.out}")


def main() -> None:
    ap = argparse.ArgumentParser(prog="sakshyam-trust")
    sub = ap.add_subparsers(required=True)
    r = sub.add_parser("run", help="extract, dedup, replay and Passport")
    r.add_argument("notes")
    r.add_argument("--out", default="out")
    r.add_argument("--db", action="store_true", help="also upsert into Supabase")
    r.add_argument("--no-llm", action="store_true", help="rule-based extraction only")
    r.add_argument("--coverage", help="CSV area,week_start,articles; a blank count = collection failed")
    r.set_defaults(fn=run)
    a = sub.add_parser("accuracy", help="score extraction against a labelled set")
    a.add_argument("notes")
    a.add_argument("labels")
    a.add_argument("--no-llm", action="store_true")
    a.set_defaults(fn=accuracy)
    h = sub.add_parser("import-headlines", help="convert Guru's headline CSV to input JSONL")
    h.add_argument("csv")
    h.add_argument("out")
    h.set_defaults(fn=import_headlines)
    args = ap.parse_args()
    args.fn(args)
