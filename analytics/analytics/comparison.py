"""Official comparison: government figures with sources, plus a guarded news coverage ratio.

Run from the project folder:  .venv/bin/python analytics/comparison.py
Writes analytics/comparison.json (for the frontend) and analytics/comparison.html (one screen).
All figures are read from narcotics-data/hybrid/gov_three_areas.csv. None are typed in here.
Areas, years, notes and sources come from settings_draft.toml.
"""
import csv, json, tomllib
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "narcotics-data" / "hybrid"


def load_config(path=HERE / "settings_draft.toml"):
    with open(path, "rb") as f:
        settings = tomllib.load(f)
    config = {**settings["official"], "areas": [a["official_series"] for a in settings["areas"]]}
    config["years"] = sorted(config["years"])
    if len(config["years"]) < 2:
        raise ValueError("official.years needs at least two years")
    return config


CONFIG = load_config()
AREAS = CONFIG["areas"]


def load_official(path=DATA / "gov_three_areas.csv", config=CONFIG):
    """{area: {year: row}}. Stops if a row is missing or its parts do not add up."""
    areas, years = config["areas"], config["years"]
    table = {a: {} for a in areas}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["area"] in table and int(r["year"]) in years:
                row = {k: int(r[k]) for k in ("personal_use", "trafficking", "total")}
                if row["personal_use"] + row["trafficking"] != row["total"]:
                    raise ValueError(f"{r['area']} {r['year']}: parts do not add up to the total")
                row.update(source=r["source"], note=r["note"])
                table[r["area"]][int(r["year"])] = row
    missing = [(a, y) for a in areas for y in years if y not in table[a]]
    if missing:
        raise ValueError(f"missing official rows: {missing}")
    return table


def percent_change(old, new):
    return None if not old else round(100 * (new - old) / old, 1)


def coverage_ratio(news, official):
    """News events per registered case, only when the two sides can be compared.

    Each side: {"count", "area", "start", "end", "crime_type"}; dates are YYYY-MM-DD.
    Even when computed, a headline-based event is not a case: this is NOT the share of
    crime that the news covered.
    """
    reasons = []
    if news is None:
        reasons.append("no news count")
    else:
        if news["area"] in ("", "Unclear", None) or news["area"] != official["area"]:
            reasons.append("news area does not match the official police area")
        if (news["start"], news["end"]) != (official["start"], official["end"]):
            reasons.append("periods differ")
        if news["crime_type"] != official["crime_type"]:
            reasons.append("crime types differ")
        if news["count"] is None:
            reasons.append("no news count")
    if not official["count"]:
        reasons.append("no official count, or it is zero")
    if reasons:
        return {"ratio": None, "reasons": reasons}
    return {"ratio": round(news["count"] / official["count"], 3), "reasons": [],
            "label": "news events per registered case (news-derived, not official)"}


def change_pairs(years):
    """Each year to the next, then first to last."""
    pairs = list(zip(years, years[1:]))
    if len(years) > 2:
        pairs.append((years[0], years[-1]))
    return pairs


def _max_gap():
    with open(HERE / "settings_draft.toml", "rb") as f:
        return tomllib.load(f)["comparison_check"]["max_gap_points"]


def trend_check(news_old, news_new, official_old, official_new, max_gap_points=None):
    """Do news and official figures move very differently between two matching periods?
    Sides are as in coverage_ratio. "check" asks a person to look. It accuses nobody.
    """
    gap_limit = _max_gap() if max_gap_points is None else max_gap_points
    reasons = []
    for news, official in ((news_old, official_old), (news_new, official_new)):
        reasons += coverage_ratio(news, official)["reasons"]
    if not reasons:
        if official_old["area"] != official_new["area"]:
            reasons.append("the two periods are for different areas")
        if not official_old["end"] < official_new["start"]:
            reasons.append("the old period must end before the new one starts")
        if not news_old["count"]:
            reasons.append("old news count is zero, so there is no percent change")
    if reasons:
        return {"status": "not_computed", "reasons": sorted(set(reasons))}
    news_change = percent_change(news_old["count"], news_new["count"])
    official_change = percent_change(official_old["count"], official_new["count"])
    opposite = news_change * official_change < 0
    differs = opposite or abs(news_change - official_change) > gap_limit
    return {"status": "check" if differs else "no_flag", "reasons": [],
            "news_change_pct": news_change, "official_change_pct": official_change}


def build_summary(table, config=CONFIG):
    years = config["years"]
    areas = []
    for a in config["areas"]:
        t = {y: table[a][y] for y in years}
        areas.append({
            "area": a,
            "years": [{"year": y, **t[y]} for y in years],
            **{f"change_{a_}_{b}_pct": percent_change(t[a_]["total"], t[b]["total"])
               for a_, b in change_pairs(years)},
        })
    return {
        "title": f"Narcotics cases registered, {years[0]}-{years[-1]}",
        "measure": "NCRB cases: possession for personal use + possession for trafficking",
        "areas": areas,
        "news": {"coverage_ratio": None, "reason": config["news_reason"]},
        "notes": config["notes"],
        "sources": config["sources"],
    }


# ---------- one-screen page ----------
def _bar_top(x, y, w, h, cls, tip):
    r = min(4, h, w / 2)
    d = (f"M{x},{y + h}V{y + r}Q{x},{y} {x + r},{y}H{x + w - r}Q{x + w},{y} {x + w},{y + r}V{y + h}Z")
    return f'<path class="{cls}" d="{d}"><title>{escape(tip)}</title></path>'


def _tick_step(largest):
    """A round gridline step (1, 2 or 5 x a power of ten) giving at most about 6 lines."""
    magnitude = 1
    while True:
        for base_step in (1, 2, 5):
            if base_step * magnitude * 5 >= largest:
                return base_step * magnitude
        magnitude *= 10


def _panel(area, scale_max, step, marked):
    W, H, base, top = 340, 184, 158, 22
    px = lambda v: (base - top) * v / scale_max
    slot = (W - 34) / len(area["years"])
    out = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{escape(area["area"])} cases by year">']
    for tick in range(0, scale_max + 1, step):
        y = base - px(tick)
        out.append(f'<line class="grid" x1="34" x2="{W}" y1="{y:.1f}" y2="{y:.1f}"/>'
                   f'<text class="axis" x="28" y="{y + 4:.1f}" text-anchor="end">{tick}</text>')
    for i, r in enumerate(area["years"]):
        w = round(min(52, slot * 0.6), 1)
        x = round(34 + slot * i + (slot - w) / 2, 1)
        p, t = px(r["personal_use"]), px(r["trafficking"])
        name = f'{area["area"]} {r["year"]}'
        gap = 2 if p and t else 0
        if p:
            tip = f'{name}: personal use {r["personal_use"]}'
            if t:
                out.append(f'<rect class="s1" x="{x}" y="{base - p:.1f}" width="{w}" height="{p:.1f}">'
                           f'<title>{escape(tip)}</title></rect>')
            else:
                out.append(_bar_top(x, base - p, w, p, "s1", tip))
        if t:
            height = max(t - gap, 1)
            out.append(_bar_top(x, round(base - p - gap - height, 1), w, round(height, 1), "s2",
                                f'{name}: trafficking {r["trafficking"]}'))
        label_y = base - p - t - 6
        year = f'{r["year"]}*' if r["year"] in marked else str(r["year"])
        out.append(f'<text class="value" x="{x + w / 2}" y="{label_y:.1f}" text-anchor="middle">{r["total"]}</text>'
                   f'<text class="axis" x="{x + w / 2}" y="{base + 18}" text-anchor="middle">{year}</text>')
    out.append("</svg>")
    return "".join(out)


def _signed(v):
    return "n/a" if v is None else f"{v:+.1f}%"


def build_page(s, config=CONFIG):
    years, marked = config["years"], set(config["marked_years"])
    star = lambda y: "*" if y in marked else ""
    largest = max(r["total"] for a in s["areas"] for r in a["years"])
    step = _tick_step(largest)
    scale_max = (largest // step + 1) * step
    panels = "".join(f'<section class="card"><h2>{escape(a["area"])}</h2>{_panel(a, scale_max, step, marked)}</section>'
                     for a in s["areas"])
    pairs = change_pairs(years)
    year_heads = "".join(f"<th>{y}{star(y)}</th>" for y in years)
    change_heads = ""
    for i, (a_, b) in enumerate(pairs):
        span = f" ({b - a_} years)" if len(years) > 2 and i == len(pairs) - 1 else ""
        change_heads += f"<th>{a_}{star(a_)}→{b % 100:02d}{star(b)}{span}</th>"
    sheet_title = escape(s["title"])
    rows = ""
    for a in s["areas"]:
        cells = "".join(f'<td><b>{r["total"]}</b> <span>({r["personal_use"]} + {r["trafficking"]})</span></td>'
                        for r in a["years"])
        changes = "".join(f'<td>{_signed(a[f"change_{x}_{y}_pct"])}</td>' for x, y in pairs)
        rows += f'<tr><th>{escape(a["area"])}</th>{cells}{changes}</tr>'
    notes = "".join(f"<li>{escape(n)}</li>" for n in s["notes"])
    links = " · ".join(f'<a href="{escape(x["url"])}">{escape(x["name"])}</a>' for x in s["sources"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sakshyam: official comparison</title>
<style>
:root{{--bg:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--muted:#898781;--grid:#e1e0d9;--s1:#2a78d6;--s2:#eb6834}}
@media (prefers-color-scheme:dark){{:root{{--bg:#1a1a19;--ink:#f0efec;--ink2:#c3c2b7;--grid:#2c2c2a;--s1:#3987e5;--s2:#d95926}}}}
body{{margin:0;padding:16px 24px;background:var(--bg);color:var(--ink);font:14px/1.4 system-ui,sans-serif}}
h1{{font-size:20px;margin:0}} h2{{font-size:14px;margin:0 0 4px}} p{{margin:4px 0;color:var(--ink2)}}
.legend span{{margin-right:16px;color:var(--ink2)}} .legend i{{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}}
.row{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;margin:8px 0}}
.card{{border:1px solid var(--grid);border-radius:8px;padding:10px}} svg{{width:100%;height:auto}}
.s1{{fill:var(--s1)}} .s2{{fill:var(--s2)}} .grid{{stroke:var(--grid);stroke-width:1}}
.axis{{fill:var(--muted);font-size:12px}} .value{{fill:var(--ink);font-size:13px;font-weight:600}}
.scroll{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
th,td{{text-align:right;padding:4px 8px;border-bottom:1px solid var(--grid);white-space:nowrap}}
th:first-child{{text-align:left}} td span{{color:var(--ink2);font-size:12px}}
.notes{{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px;margin-top:10px}}
ul{{margin:4px 0;padding-left:18px;color:var(--ink2);font-size:12.5px}} a{{color:var(--s1)}} .src{{font-size:12px}}
</style></head><body>
<h1>{sheet_title}: official government figures</h1>
<p>{escape(s["measure"])}. Yearly counts only; no live or monthly data.</p>
<div class="legend"><span><i style="background:var(--s1)"></i>Personal use</span><span><i style="background:var(--s2)"></i>Trafficking</span><span>Number above each bar = total. Same scale in all three.</span></div>
<div class="row">{panels}</div>
<div class="scroll"><table><thead><tr><th>Area: total (personal use + trafficking)</th>{year_heads}{change_heads}</tr></thead><tbody>{rows}</tbody></table></div>
<div class="notes">
<section class="card"><h2>Read with care</h2><ul>{notes}</ul></section>
<section class="card"><h2>News signal: kept separate</h2><p><b>Coverage ratio: not computed.</b></p><p>{escape(s["news"]["reason"].replace("Not computed. ", ""))}</p><p>News does not explain or predict these figures.</p></section>
</div>
<p class="src">Sources: {links}</p>
</body></html>
"""


def main():
    summary = build_summary(load_official())
    (HERE / "comparison.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (HERE / "comparison.html").write_text(build_page(summary), encoding="utf-8")
    first, last = CONFIG["years"][0], CONFIG["years"][-1]
    for a in summary["areas"]:
        print(f'{a["area"]:<28}', [r["total"] for r in a["years"]], f"{first} to {last}",
              _signed(a[f"change_{first}_{last}_pct"]))
    print("Wrote analytics/comparison.json and analytics/comparison.html")


if __name__ == "__main__":
    main()
