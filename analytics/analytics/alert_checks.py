"""Two Alert Passport statistics: Break-the-Alert and coverage.

A pass means only that this check found no reason to hold. It does not prove that crime
rose. "Not flagged" for coverage never means an area is safe or fully covered.

Try them on made-up inputs:  .venv/bin/python analytics/alert_checks.py
"""
import math
import statistics
import tomllib
from pathlib import Path

from surge import COUNTED_LABELS, SETTINGS as SURGE, check_count, poisson_tail

with open(Path(__file__).resolve().parent / "settings_draft.toml", "rb") as _f:
    COVERAGE = tomllib.load(_f)["coverage"]


def _outlets(event):
    return {name for s in event.get("sources") or [] if (name := (s.get("outlet") or "").strip().lower())}


def _survives(event, removed):
    """Does the event still stand without this outlet?"""
    outlets = _outlets(event)
    if removed not in outlets:
        return True
    # With one origin the other outlets may be copies, so the event goes too.
    return (event.get("independent_origins") or 0) >= 2 and len(outlets) >= 2


def _rerun(count, expected, threshold):
    p = poisson_tail(count, expected)
    return {"count": count, "p_value": p, "still_unusual": p < threshold}


def break_the_alert(events, expected, p_below=SURGE["poisson_p_below"]):
    """events: merged events of ONE area, crime type and candidate week.
    expected: that week's normal level from surge.detect (earlier weeks only).

    Re-runs the test without the most damaging outlet, and separately without one event.
    The normal level is left unchanged. Passes only if every run stays unusual.
    """
    if expected is None:
        return {"passed": False, "reasons": ["no normal level, so the week cannot be tested"]}
    if not (math.isfinite(expected) and expected > 0):
        raise ValueError("the normal level must be a number above 0")
    counted = [e for e in events if e.get("evidence_label") in COUNTED_LABELS]
    # An event with no named outlet cannot be re-checked, so it is left out of the reruns.
    sourced = [e for e in counted if _outlets(e)]

    outlets = sorted(set().union(*map(_outlets, sourced))) if sourced else []
    left = {o: sum(_survives(e, o) for e in sourced) for o in outlets}
    worst = min(outlets, key=left.get) if outlets else None

    full = _rerun(len(counted), expected, p_below)
    no_source = {"removed_outlet": worst, **_rerun(left[worst] if worst else 0, expected, p_below)}
    # Each merged event adds 1 to the count, so removing the biggest one lowers it by 1.
    no_event = _rerun(max(len(sourced) - 1, 0), expected, p_below)

    reasons = []
    if not full["still_unusual"]:
        reasons.append("the full count is not unusual")
    if not no_source["still_unusual"]:
        reasons.append(f"not unusual without the source '{worst}'" if worst else "no named source to check")
    if not no_event["still_unusual"]:
        reasons.append("not unusual without the biggest event")
    return {"passed": not reasons, "reasons": reasons, "expected": expected, "full": full,
            "without_biggest_source": no_source, "without_biggest_event": no_event}


def coverage(weekly_articles, settings=COVERAGE):
    """weekly_articles: collected articles for ONE area, oldest first; the last is the week judged.
    None means collection failed or articles could not be assigned to the area (NOT zero).
    """
    for value in weekly_articles or []:
        check_count(value)

    def low(reason, normal=None):
        return {"status": "low_data", "normal": normal, "reason": reason}

    if not weekly_articles or weekly_articles[-1] is None:
        return low("no usable data for this week")
    *earlier, latest = weekly_articles
    known = [n for n in earlier if n is not None]
    if len(known) < settings["min_history_weeks"]:
        return low("not enough earlier weeks with data")
    normal = statistics.median(known)  # median, so one news spike does not move it much
    if normal < settings["min_normal_articles"]:
        return low("this area usually has very few articles", normal)
    if latest < settings["low_below_share_of_normal"] * normal:
        return low("far fewer articles than usual", normal)
    return {"status": "not_flagged", "normal": normal, "reason": "article volume is not unusually low"}


if __name__ == "__main__":
    def made_up(i, *outlets):
        return {"event_id": f"sim{i}", "evidence_label": "Reported", "independent_origins": 1,
                "sources": [{"outlet": o} for o in outlets]}

    print("SIMULATED inputs. Not real crime or news data.\n")
    cases = {
        "7 events, one outlet alone reported 2": [made_up(i, "Outlet A") for i in range(2)]
        + [made_up(i, f"Outlet {i}") for i in range(2, 7)],
        "10 events from 10 different outlets": [made_up(i, f"Outlet {i}") for i in range(10)],
        "10 events, all from one outlet": [made_up(i, "Outlet A") for i in range(10)],
    }
    for name, events in cases.items():
        r = break_the_alert(events, expected=2)
        print(f"Break-the-Alert | {name} (normal 2): {'PASS' if r['passed'] else 'HOLD'}")
        for reason in r["reasons"]:
            print("    -", reason)
    print()
    for name, series in {"usual 10, now 9": [10] * 8 + [9], "usual 10, now 3": [10] * 8 + [3],
                         "usual 1": [1] * 9, "collection failed": [10] * 8 + [None]}.items():
        r = coverage(series)
        print(f"Coverage | {name}: {r['status']} ({r['reason']})")
