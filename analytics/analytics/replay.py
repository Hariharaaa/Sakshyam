"""Past-data replay. Every week is judged using only what was known by the end of that week.

    .venv/bin/python analytics/replay.py            REAL monthly headline counts (news volume)
    .venv/bin/python analytics/replay.py --demo     SIMULATED weekly events, through my checks

"send_to_review" means only that the surge, Break-the-Alert and coverage checks did not
hold it. Other Passport checks and a person's decision still come after.
"""
import csv, datetime as dt, sys
from pathlib import Path

from alert_checks import break_the_alert, coverage
from surge import COUNTED_LABELS, SETTINGS, detect, parse_day, weekly_counts

HERE = Path(__file__).resolve().parent
MONTHLY = HERE.parent / "narcotics-data" / "toi_output" / "monthly_counts.csv"


def _by(text, cutoff):
    day = parse_day(text)
    return day is not None and day <= cutoff


def _first_reported(event):
    """The event's own first_reported, or else the earliest readable publish date of its sources
    (the form the pipeline's merged events have). None if neither exists.
    """
    if event.get("first_reported"):
        return event["first_reported"]
    days = [d for s in event.get("sources") or [] if (d := parse_day(s.get("published_at")))]
    return min(days).isoformat() if days else None


def _as_known(event, cutoff):
    """The event with only the sources published by the cutoff.
    Sources with no readable date are left out.
    """
    sources = [s for s in event.get("sources") or [] if _by(s.get("published_at"), cutoff)]
    outlets = {(s.get("outlet") or "").strip().lower() for s in sources} - {""}
    return {**event, "sources": sources,
            "independent_origins": min(event.get("independent_origins") or 0, len(outlets))}


def replay_events(events, area, first_day, last_day, weekly_articles=None, missing_weeks=()):
    """One area. Each event needs incident_date, and first_reported (YYYY-MM-DD) or sources with
    published_at. Events with neither are left out, because we cannot tell when they became known.
    Unreadable dates and unknown area names are listed in data_problems and hold any candidate.
    decision "watch_slow_rise" is a prompt to look. It is not an alert.

    weekly_articles: {Monday date: article count or None}, as collected at the time.
    Limit: evidence_label is used as stored. A label changed later (say, Corroborated or
    Debunked) carries hindsight, so pass the labels as they stood at the time if you have them.
    """
    weeks, _ = weekly_counts([], area, first_day, last_day)
    events = [{**e, "first_reported": _first_reported(e)} for e in events]
    articles = weekly_articles or {}
    unreadable = [{"event": e.get("event_id") or f"event number {n + 1}", "problem": "unreadable first_reported"}
                  for n, e in enumerate(events)
                  if e.get("first_reported") and parse_day(e["first_reported"]) is None]
    results = []
    for i, week in enumerate(weeks):
        end = week + dt.timedelta(days=6)
        # Number unnamed events by their place in the full list, so problem names stay stable.
        known = [{**e, "event_id": e.get("event_id") or f"event number {n + 1}"}
                 for n, e in enumerate(events) if _by(e.get("first_reported"), end)]
        problems = list(unreadable)
        _, counts = weekly_counts(known, area, first_day, end, problems=problems,
                                  missing_weeks=[d for d in missing_weeks if d <= end])
        row = detect(counts)[-1]
        row.update(week_index=i, week_start=week, week_end=end, area=area, data_problems=problems,
                   decision="watch_slow_rise" if row["slow_rise"] else "no_candidate")
        if row["candidate"]:
            this_week = [_as_known(e, end) for e in known
                         if e.get("commissionerate") == area and e.get("crime_type") == "narcotics"
                         and e.get("evidence_label") in COUNTED_LABELS
                         and (day := parse_day(e.get("incident_date"))) and week <= day <= end]
            row["break_the_alert"] = break_the_alert(this_week, row["expected"])
            row["coverage"] = coverage([articles.get(w) for w in weeks[:i + 1]])
            held = ["some events could not be read"] if problems else []
            if not row["break_the_alert"]["passed"]:
                held += row["break_the_alert"]["reasons"]
            if row["coverage"]["status"] == "low_data":
                held.append("low data: " + row["coverage"]["reason"])
            row.update(decision="hold" if held else "send_to_review", held_because=held)
        results.append(row)
    return results


def lead_time_days(flagged_week_end, official_report_date, source):
    """Days from the end of the flagged week to an official report. Negative = we were later.
    Needs a source link or document for the date, which a person has checked.
    """
    if not (source or "").strip():
        raise ValueError("lead time needs a checked source for the official date")
    return (official_report_date - flagged_week_end).days


def count_against_reference(flagged_weeks, reference_weeks):
    """Compare flagged weeks with weeks a person verified as real rises. Same-week matches only."""
    if not reference_weeks:
        raise ValueError("no verified reference weeks, so hits and misses cannot be counted")
    flagged, truth = set(flagged_weeks), set(reference_weeks)
    return {"hits": len(flagged & truth), "false_flags": len(flagged - truth), "missed": len(truth - flagged)}


def replay_news_volume(path=MONTHLY):
    """MONTHLY drug-headline counts through the same surge rule (8 earlier months needed).
    Measures news coverage only: not crime, not one police area.
    """
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    # No headlines of any kind in a month means the dataset has nothing there, not zero drug news.
    counts = [int(r["drug_headlines"]) if int(r["all_hyderabad_headlines"]) else None for r in rows]
    return [{"month": r["month"], **result} for r, result in zip(rows, detect(counts, SETTINGS))]


def _demo():
    start = dt.date(2026, 1, 5)
    events = []
    for week, n in enumerate([2, 1, 3, 2, 2, 1, 2, 3, 2, 9, 2, 12]):
        monday = start + dt.timedelta(weeks=week)
        for i in range(n):
            outlet = "Outlet A" if week == 11 else f"Outlet {i}"  # last spike has one source
            events.append({"commissionerate": "Cyberabad", "crime_type": "narcotics", "evidence_label": "Reported",
                           "incident_date": monday.isoformat(), "first_reported": monday.isoformat(),
                           "independent_origins": 1,
                           "sources": [{"outlet": outlet, "published_at": monday.isoformat()}]})
    articles = {start + dt.timedelta(weeks=w): 10 for w in range(12)}
    print("SIMULATED events and article counts. Not real crime or news data.")
    for r in replay_events(events, "Cyberabad", start, start + dt.timedelta(weeks=12, days=-1), articles):
        print(f"week of {r['week_start']}  count {r['observed']}  {r['decision']}"
              + (f"  ({'; '.join(r['held_because'])})" if r.get("held_because") else ""))


def main():
    if "--demo" in sys.argv:
        return _demo()
    results = replay_news_volume()
    flagged = [r for r in results if r["candidate"]]
    tested = sum(r["status"] == "tested" for r in results)
    out = HERE / "replay_news_volume.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows(results)
    print("REAL Times of India drug-headline counts, by MONTH. News coverage, NOT crime, not one police area.")
    print(f"{len(results)} months | {tested} tested | {len(flagged)} flagged as unusual news volume")
    for r in flagged:
        print(f"  {r['month']}  headlines {r['observed']:>3}  usual {r['expected']:.1f}")
    watch = [r["month"] for r in results if r["slow_rise"] and not r["candidate"]]
    print(f"{len(watch)} more months marked 'watch: slow rise'" + (f": {', '.join(watch)}" if watch else ""))
    print("No verified list of real rises exists, so hits, false flags and lead time are not measured.")


if __name__ == "__main__":
    main()
