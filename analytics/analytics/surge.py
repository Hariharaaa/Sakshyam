"""Weekly surge detector: EWMA baseline + Poisson tail test.

A "candidate" only means a count is unusually high against earlier weeks. It is not an
alert, not proof that crime rose, and still has to go through the Passport and a person.

    weeks, counts = weekly_counts(events, "Cyberabad", first_day, last_day)
    results = detect(counts)

Try it on made-up numbers:  python3 analytics/surge.py
"""
import datetime as dt
import math
import re
import tomllib
from pathlib import Path

with open(Path(__file__).resolve().parent / "settings_draft.toml", "rb") as _f:
    _ALL = tomllib.load(_f)
SETTINGS = _ALL["surge"]
ENABLED = set(_ALL["categories"]["enabled"])
AREAS = {a["label"] for a in _ALL["areas"]}
OTHER_AREAS = set(_ALL["area_rules"]["other_values"])

# Allow-list: Unverified, Debunked and unlabelled events never count toward an alert.
COUNTED_LABELS = {"Reported", "Corroborated", "Officially confirmed"}


def check_count(value):
    """A weekly count is a whole number, 0 or more, or None for no data."""
    if value is not None and not (type(value) is int and value >= 0):
        raise ValueError("a count must be a whole number, 0 or more, or None")


def parse_day(text):
    """date from "YYYY-MM-DD" (a time may follow), or None if it cannot be read."""
    if not isinstance(text, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}([T ].*)?", text):
        return None
    try:
        return dt.date.fromisoformat(text[:10])
    except ValueError:
        return None


def poisson_tail(observed, expected):
    """P(X >= observed) for a Poisson count with mean `expected`. Includes `observed`."""
    if observed <= 0:
        return 1.0
    if expected <= 0:
        return 0.0
    # Add up whichever side is away from the mean. Its first term is worked out with
    # logarithms (exp(-expected) alone becomes 0 near 750) and later terms only shrink.
    upper = observed > expected
    k = observed if upper else observed - 1
    term = total = math.exp(k * math.log(expected) - expected - math.lgamma(k + 1))
    while term > total * 1e-17 and (upper or k > 0):
        if upper:
            k += 1
            term *= expected / k
        else:
            term *= k / expected
            k -= 1
        total += term
    return min(1.0, total) if upper else max(0.0, 1.0 - total)


def detect(counts, settings=SETTINGS):
    """counts: weekly totals, oldest first. None means no data that week (NOT zero).

    Each week is judged only against earlier weeks. Returns one dict per week.

    candidate: this week alone is unusual. While weeks stay flagged, up to max_weeks_held_out
    of them are kept out of the normal level, so a rise that stays high is not accepted at once.
    slow_rise: the last few weeks together are unusual against the weeks before them.
    It is only a prompt to look, not a candidate alert.
    """
    counts = list(counts)
    for value in counts:
        check_count(value)
    weight = settings["ewma_weight"]
    recent_n, reference_n = settings["slow_rise_recent_weeks"], settings["slow_rise_reference_weeks"]
    baseline, history, streak, results = None, 0, 0, []
    for index, observed in enumerate(counts):
        row = {"week_index": index, "observed": observed, "expected": None,
               "p_value": None, "candidate": False, "slow_rise": False, "slow_rise_p": None}
        if observed is None:
            row["status"] = "no_data"
        elif history < settings["min_history_weeks"]:
            row["status"] = "not_enough_history"
        else:
            row["expected"] = max(baseline, settings["expected_floor"])
            row["p_value"] = poisson_tail(observed, row["expected"])
            row["candidate"] = row["p_value"] < settings["poisson_p_below"]
            row["status"] = "tested"
            start = index - recent_n + 1
            recent = counts[max(start, 0):index + 1]
            reference = [n for n in counts[max(start - reference_n, 0):max(start, 0)] if n is not None]
            if (len(recent) == recent_n and None not in recent
                    and len(reference) >= settings["min_history_weeks"]):
                usual = max(sum(reference) / len(reference), settings["expected_floor"])
                row["slow_rise_p"] = poisson_tail(sum(recent), recent_n * usual)
                row["slow_rise"] = row["slow_rise_p"] < settings["poisson_p_below"]
        results.append(row)
        # Update only AFTER judging this week.
        if observed is not None:
            history += 1
            if row["status"] == "tested":
                streak = streak + 1 if row["candidate"] else 0
            if not (row["candidate"] and streak <= settings["max_weeks_held_out"]):
                baseline = observed if baseline is None else weight * observed + (1 - weight) * baseline
    return results


def _monday(day):
    return day - dt.timedelta(days=day.weekday())


def weekly_counts(events, area, first_day, last_day, crime_type="narcotics", missing_weeks=(),
                  problems=None):
    """Counts events per Monday-to-Sunday week. Only weeks fully inside the range are used.

    events: dicts with commissionerate, crime_type, evidence_label, incident_date (YYYY-MM-DD).
    Pass merged events, not raw reports, so copies of one story count once.
    missing_weeks: Mondays (dates) where collection failed. They become None, not zero.
    Events with no date or another area (including "Unclear") are not counted.

    An unreadable date or an unknown area name stops with an error, so a count is never
    silently too low. Pass a list as problems to skip those events and collect them instead.
    """
    if area not in AREAS:
        raise ValueError(f"unknown area; use one of {sorted(AREAS)}")
    if first_day > last_day:
        raise ValueError("first_day is after last_day")
    missing = set(missing_weeks)
    if any(day.weekday() != 0 for day in missing):
        raise ValueError("every missing week must be given as its Monday")
    if crime_type not in ENABLED:
        raise ValueError("crime type is not enabled in settings; sensitive types are never counted")
    start = _monday(first_day)
    if start < first_day:
        start += dt.timedelta(weeks=1)
    weeks = []
    while start + dt.timedelta(days=6) <= last_day:
        weeks.append(start)
        start += dt.timedelta(weeks=1)
    totals = {w: 0 for w in weeks}
    for position, e in enumerate(events):
        if e.get("crime_type") != crime_type or e.get("evidence_label") not in COUNTED_LABELS:
            continue
        place = e.get("commissionerate")
        day = parse_day(e.get("incident_date"))
        fault = None
        if place and place not in AREAS | OTHER_AREAS:
            fault = "unknown area name"
        elif place == area and e.get("incident_date") and day is None:
            fault = "unreadable incident_date"
        if fault:
            # Name the event, never repeat its contents.
            event_name = e.get("event_id") or f"event number {position + 1}"
            if problems is None:
                raise ValueError(f"{event_name}: {fault}")
            problems.append({"event": event_name, "problem": fault})
            continue
        if place == area and day and _monday(day) in totals:
            totals[_monday(day)] += 1
    return weeks, [None if w in missing else totals[w] for w in weeks]


if __name__ == "__main__":
    demo = [2, 1, 3, 2, 2, 1, 2, 3, 2, 7, None, 2]
    print("SIMULATED weekly counts. Not real crime or news data.")
    for r in detect(demo):
        extra = "" if r["p_value"] is None else f"normal {r['expected']:.2f}  p={r['p_value']:.4f}"
        print(f"week {r['week_index'] + 1:>2}  count {str(r['observed']):>4}  {r['status']:<19} {extra}"
              + ("  <-- CANDIDATE" if r["candidate"] else "  (watch: slow rise)" if r["slow_rise"] else ""))
