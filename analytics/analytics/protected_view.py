"""Protected view: official area totals only for sensitive categories, small counts hidden.

POCSO and domestic-violence views were dropped from the current demo scope. No real data
for them is used here. Keep this off the demo unless the team brings the view back.

Try it on made-up totals:  .venv/bin/python analytics/protected_view.py
"""
import tomllib
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
with open(HERE / "settings_draft.toml", "rb") as _f:
    _S = tomllib.load(_f)
PRIVACY = _S["privacy"]
AREAS = [a["label"] for a in _S["areas"]]
FIELDS = {"area", "period", "category", "count"}  # nothing else may come in


def shown(count, threshold):
    if count is None:
        return "not available"
    return f"<{threshold}" if 0 < count < threshold else str(count)


def protected_view(rows, threshold=PRIVACY["small_count_threshold"]):
    """rows: official aggregates, {area, period, category, count}. count None = not available.

    No totals or percentages are produced: either could let someone work out a hidden count.
    This cannot protect against totals that are already published somewhere else.
    """
    seen, clean = set(), []
    for r in rows:
        # Error messages never repeat the input, so nothing sensitive reaches a log.
        if set(r) != FIELDS:
            raise ValueError("a row must have exactly: area, period, category, count")
        if r["area"] not in AREAS:
            raise ValueError("only whole configured areas are allowed, no smaller places")
        if r["category"] not in PRIVACY["drop_categories"]:
            raise ValueError("category is not one of the protected categories")
        period = r["period"]
        if not (isinstance(period, int) and not isinstance(period, bool) and 1900 <= period <= 2100):
            raise ValueError("period must be a whole year")
        count = r["count"]
        if count is not None and not (type(count) is int and count >= 0):
            raise ValueError("count must be a whole number, 0 or more, or None")
        key = (r["area"], period, r["category"])
        if key in seen:
            raise ValueError("the same area, year and category appears twice")
        seen.add(key)
        clean.append(r)

    out, previous = [], {}
    for r in sorted(clean, key=lambda r: (r["category"], r["area"], r["period"])):
        count, group = r["count"], (r["category"], r["area"])
        before = previous.get(group)
        trend = "not shown"
        if before and before[0] == r["period"] - 1:
            old = before[1]
            if all(v is not None and (v == 0 or v >= threshold) for v in (old, count)):
                trend = "up" if count > old else "down" if count < old else "same"
        out.append({"area": r["area"], "period": r["period"], "category": r["category"],
                    "count": shown(count, threshold), "trend_from_previous_year": trend})
        previous[group] = (r["period"], count)
    return out


def build_page(view, simulated):
    banner = "SIMULATED NUMBERS. Not real data." if simulated else "Official aggregate totals."
    body = "".join("<tr>" + "".join(f"<td>{escape(str(r[k]))}</td>" for k in
                                    ("category", "area", "period", "count", "trend_from_previous_year")) + "</tr>"
                   for r in view)
    return ("<!doctype html><meta charset='utf-8'><title>Protected view</title>"
            "<style>body{font:15px system-ui;margin:24px}td,th{border:1px solid #bbb;padding:5px 10px}"
            "table{border-collapse:collapse}.b{padding:10px;border:2px solid #b45309;font-weight:700}</style>"
            f"<p class='b'>{banner}</p><h1>Protected view</h1>"
            "<p>Area-level yearly totals only. No events, places, links or alerts. Small counts are hidden.</p>"
            "<table><tr><th>Category</th><th>Area</th><th>Year</th><th>Count</th><th>Change from year before</th></tr>"
            f"{body}</table>")


if __name__ == "__main__":
    made_up = [{"area": a, "period": y, "category": "pocso", "count": c}
               for a, counts in zip(AREAS, ([24, 31, 7], [0, 4, 12], [40, None, 35]))
               for y, c in zip((2022, 2023, 2024), counts)]
    view = protected_view(made_up)
    (HERE / "protected_view_SIMULATED.html").write_text(build_page(view, simulated=True), encoding="utf-8")
    print("SIMULATED NUMBERS. Not real data.")
    for r in view:
        print(f"{r['area']:<10} {r['period']}  {r['count']:<14} {r['trend_from_previous_year']}")
