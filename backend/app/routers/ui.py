"""Frontend adapter: the police console's data in EXACTLY the shapes of frontend/src/lib/data.ts.

The console currently generates simulated data in the browser (data.ts). GET /ui/data returns the same
exports (CONFIG, STATIONS, COMMISSIONERATES, WEEKS, CURRENT_WEEK, EVENTS, SERIES, COVERAGE, ALERTS,
REVIEWS, OFFICIAL) built from the real backend: the trust pipeline's events and alerts (mirrored from
Supabase), our reviews table and official figures. Screens keep working unchanged; only the data source
swaps. Reviews are posted to POST /alerts/{id}/review (reviewer token), followed zones to /watch_zones.

Notes
  * dataset selects which data_label to show (MOCK, replayed_news, replayed_official, live, all). Every
    record carries its label; the console must show the MOCK banner for MOCK data.
  * Alert level: the trust pipeline currently raises alerts per COMMISSIONERATE. Those are returned with a
    commissionerate-level pseudo-station ("<name> (all stations)", area_level = "commissionerate") so the
    console's Alert.station field stays valid. Team decision pending on station vs commissionerate.
  * Sensitive categories never appear (not in the mirror, and filtered again here).
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import gazetteer, sensitive_categories, thresholds
from ..db import get_db
from ..geo import OSM_CREDIT, commissionerate_of, enrich, station_point
from ..models import DATA_LABELS, Alert, Area, Event, OfficialStat
from ..pipeline.detect import ewma, poisson_sf, week_start
from ..pipeline.passport import COUNTABLE
from ..review_state import reviews_for

router = APIRouter(prefix="/ui", tags=["frontend adapter"])

COMMS = ("Hyderabad", "Cyberabad", "Warangal")
LANDMARK = {"Hyderabad": "charminar", "Cyberabad": "cyber", "Warangal": "thoranam"}
ZOOM = {"Hyderabad": 11.6, "Cyberabad": 10.6, "Warangal": 11.8}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
CHECK_KEY = {"origin": "origin", "break_the_alert": "break", "crime_or_crackdown": "crackdown", "coverage": "coverage",
             "freshness_and_corrections": "freshness", "audience": "audience", "police_area": "police_area"}
PRECISIONS = {"exact", "locality", "police_station", "district"}
DECISION = {"approve": "approved", "reject": "rejected", "hold": "held"}


def _station_name(ps: str) -> str:
    return re.sub(r"\s+", " ", ps).strip()


def _station_ids(names: list[str]) -> dict[str, str]:
    """'Banjara Hills PS' -> 'banjara' (first word, as the console's own ids); full slug on collision."""
    first = defaultdict(list)
    for n in names:
        w = re.sub(r"[^a-z0-9]", "", (n.split() or [""])[0].lower())
        first[w].append(n)
    out = {}
    for w, ns in first.items():
        for n in ns:
            out[n] = w if len(ns) == 1 else re.sub(r"[^a-z0-9]+", "-", re.sub(r"\bps\b", "", n.lower())).strip("-")
    return out


def _label(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]}"


def _iso(dt) -> str | None:
    if dt is None:
        return None
    if isinstance(dt, datetime):
        return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).isoformat()
    return dt.isoformat()


def _series(counts: list[int]) -> list[dict]:
    det, th = thresholds()["detection"], thresholds()["detection"]["p_value_threshold"]
    out = []
    for i, c in enumerate(counts):
        base = max(ewma(counts[:i]), det["min_lambda"]) if i >= 4 else None  # needs 4 weeks of history
        p = poisson_sf(c, base) if base is not None else None
        out.append({"week": i, "count": c, "baseline": round(base, 3) if base is not None else None, "p": p,
                    "surge": p is not None and p < th})
    return out


PROTECTED_TITLES = {"pocso": "POCSO cases", "domestic_violence": "Domestic violence cases"}


def _period_label(s: OfficialStat) -> str:
    if s.period_start.month == 4 and s.period_end.month == 3 and s.period_end.year == s.period_start.year + 1:
        return f"{s.period_start.year}-{str(s.period_end.year)[2:]}"  # financial year, e.g. 2023-24
    if s.period_start.year == s.period_end.year:
        if (s.period_start.month, s.period_end.month) == (1, 12):
            return str(s.period_start.year)
        return f"{MONTHS[s.period_start.month - 1]}-{MONTHS[s.period_end.month - 1]} {s.period_end.year}"
    return f"{s.period_start.isoformat()} to {s.period_end.isoformat()}"


def protected_payload(db: Session) -> dict:
    """POCSO / domestic violence: official aggregate totals only, commissionerate x period.

    Small counts are suppressed HERE, on the server: a value below the threshold is sent as null, so the
    real number never reaches the browser. No news, no pins, no alerts for these categories."""
    k = thresholds()["privacy"]["small_count_threshold"]
    rows = db.scalars(select(OfficialStat).where(OfficialStat.crime_type.in_(list(PROTECTED_TITLES)))
                      .order_by(OfficialStat.period_start)).all()
    periods = []
    for s in rows:
        if _period_label(s) not in periods:
            periods.append(_period_label(s))
    cats = {}
    for cat, title in PROTECTED_TITLES.items():
        table = []
        for area in COMMS:
            vals = []
            for p in periods:
                m = next((s for s in rows if s.crime_type == cat and s.area == area and _period_label(s) == p), None)
                vals.append(None if m is None else ("hidden" if m.count < k else m.count))
            table.append({"area": area,
                          "values": [v if isinstance(v, int) else None for v in vals],
                          "hidden": [v == "hidden" for v in vals]})  # null + hidden=False means "no figure"
        cats[cat] = {"title": title, "rows": table}
    srcs = sorted({s.source_name for s in rows})
    is_mock = bool(rows) and all(s.is_mock for s in rows)
    return {"threshold": k, "periods": periods, "categories": cats, "is_mock": is_mock,
            "verified": bool(rows) and all(s.verified for s in rows), "sources": srcs,
            "label": "MOCK: made-up figures" if is_mock else "Official aggregates",
            "note": "Official aggregate totals only. Counts below the threshold are withheld by the server."}


OFFICIAL_TITLES = {"narcotics": "Narcotics cases", "organised_crime": "Organised crime cases"}
FY_LABELS = ["2023-24", "2024-25", "2025-26"]


def official_table(db: Session) -> dict:
    """Official yearly totals for narcotics and organised crime: Telangana (real, pending verification) plus the
    three commissionerates (MOCK until verified figures arrive). Every row says which it is."""
    rows_db = db.scalars(select(OfficialStat).where(OfficialStat.crime_type.in_(list(OFFICIAL_TITLES)))).all()
    fy = [s for s in rows_db if _period_label(s) in FY_LABELS]
    cats = {}
    for cat, title in OFFICIAL_TITLES.items():
        rows = []
        for area in ("Telangana", *COMMS):
            cells = [next((s for s in fy if s.crime_type == cat and s.area == area and _period_label(s) == y), None)
                     for y in FY_LABELS]
            if not any(cells):
                continue
            vals = [c.count if c else None for c in cells]
            first = next((v for v in vals if v is not None), None)
            last = next((v for v in reversed(vals) if v is not None), None)
            src = next(c for c in cells if c)
            rows.append({"area": area, "values": vals, "is_mock": src.is_mock, "verified": src.verified,
                         "change": (f"{(last - first) / first * 100:+.0f}%" if first and last is not None and first != last else None),
                         "source": src.source_name, "source_url": src.source_url})
        cats[cat] = {"title": title, "rows": rows}
    return {"periods": FY_LABELS, "categories": cats,
            "note": "Official figures, never mixed with news-derived counts. State totals come from news coverage of the "
                    "official review and await verification; commissionerate rows are MOCK until verified data arrives."}


@router.get("/official")
def ui_official(db: Session = Depends(get_db)):
    return official_table(db)


@router.get("/protected")
def ui_protected(db: Session = Depends(get_db)):
    return protected_payload(db)


@router.get("/reviews")
def ui_reviews(db: Session = Depends(get_db)):
    """Latest recorded decision per alert, in the console's Review shape {decision, reason, reviewer, at}."""
    ids = list(db.scalars(select(Alert.alert_id)).all())
    revs = reviews_for(db, ids)
    return {aid: {"decision": DECISION[rs[-1].decision], "reason": rs[-1].reason, "reviewer": rs[-1].reviewer,
                  "at": _iso(rs[-1].created_at)} for aid, rs in revs.items() if rs}


@router.get("/datasets")
def datasets(db: Session = Depends(get_db)):
    """Which data_labels exist in the mirrored trust tables, with counts and date span."""
    rows = db.execute(select(Event.data_label, func.count(), func.min(Event.incident_date), func.max(Event.incident_date))
                      .group_by(Event.data_label)).all()
    alerts = dict(db.execute(select(Alert.data_label, func.count()).group_by(Alert.data_label)).all())
    return [{"dataset": r[0], "label": DATA_LABELS.get(r[0], r[0]), "events": r[1], "alerts": alerts.get(r[0], 0),
             "from": r[2], "to": r[3]} for r in rows]


@router.get("/data")
def ui_data(dataset: str = Query("MOCK", description="MOCK | replayed_news | replayed_official | live | all"),
            weeks: int = Query(26, ge=8, le=104), end: date | None = Query(None, description="last week shown; default: latest data"),
            db: Session = Depends(get_db)):
    cfg = thresholds()
    sens = sensitive_categories()
    q = select(Event).where(Event.crime_type == "narcotics", Event.crime_type.notin_(sens))
    if dataset != "all":
        q = q.where(Event.data_label == dataset)
    all_events = db.scalars(q).all()
    last = end or max((e.incident_date for e in all_events), default=date.today())
    end_week = week_start(last)
    first = end_week - timedelta(weeks=weeks - 1)
    WEEKS = [{"index": i, "start": (first + timedelta(weeks=i)).isoformat(),
              "end": (first + timedelta(weeks=i, days=6)).isoformat(), "label": _label(first + timedelta(weeks=i))}
             for i in range(weeks)]

    # ---- events
    skipped = defaultdict(int)
    rows = []
    for e in all_events:
        wk = (week_start(e.incident_date) - first).days // 7
        if not 0 <= wk < weeks:
            skipped["outside_window"] += 1
            continue
        comm = e.commissionerate if e.commissionerate in COMMS else commissionerate_of(e.police_station)
        if comm not in COMMS:
            skipped["outside_hyd_cyb_wgl"] += 1
            continue
        geo = enrich(e.location_name, e.police_station, comm, e.lat, e.lng, e.geo_precision, e.h3_cell)
        if geo["lat"] is None:
            skipped["no_location"] += 1
            continue
        rows.append((e, wk, comm, geo))
    station_names = sorted({_station_name(e.police_station) for e, *_ in rows if e.police_station}
                           | {a.name for a in db.scalars(select(Area).where(Area.kind == "police_station",
                                                                         Area.commissionerate.in_(COMMS)))})
    sid = _station_ids(station_names)
    EVENTS = []
    for e, wk, comm, geo in rows:
        ps = _station_name(e.police_station) if e.police_station else f"{comm} (station not stated)"
        EVENTS.append({
            "event_id": e.event_id, "crime_type": "narcotics", "kind": e.kind if e.kind in ("incident", "enforcement") else "incident",
            "summary": e.summary, "incident_date": e.incident_date.isoformat(),
            "location_name": e.location_name or ps, "police_station": ps,
            "station_id": sid.get(ps, f"{comm.lower()}-unassigned"), "commissionerate": comm,
            "lat": geo["lat"], "lng": geo["lng"],
            "geo_precision": geo["geo_precision"] if geo["geo_precision"] in PRECISIONS else "locality",
            "h3_cell": geo["h3_cell"], "geo_source": geo["geo_source"],
            "evidence_label": e.evidence_label, "independent_origins": e.independent_origins,
            "report_count": e.report_count, "trust_reasons": list(e.trust_reasons or []),
            "sources": [{"outlet": s.get("outlet"), "url": s.get("url"), "published_at": s.get("published_at"),
                         "source_type": s.get("source_type")} for s in (e.sources or [])],
            "denied": bool(e.has_denial), "week": wk, "data_label": e.data_label,
        })
    EVENTS.sort(key=lambda x: x["incident_date"], reverse=True)
    countable = [x for x in EVENTS if x["evidence_label"] in COUNTABLE]

    # ---- stations, series, coverage
    def counts(pred):
        c = [0] * weeks
        for x in countable:
            if pred(x):
                c[x["week"]] += 1
        return c

    gz_locs = defaultdict(set)
    for loc in gazetteer().get("localities", []):
        gz_locs[loc["police_station"]].add(loc["name"])
    STATIONS, SERIES_ST = [], {}
    reports8 = {}
    for name in station_names:
        st_events = [x for x in EVENTS if x["police_station"] == name]
        comm = (st_events[0]["commissionerate"] if st_events else None) or commissionerate_of(name)
        if comm not in COMMS:
            continue
        pt = station_point(name) or ((st_events[0]["lat"], st_events[0]["lng"]) if st_events else None)
        if pt is None:
            continue
        c = counts(lambda x, n=name: x["police_station"] == n)
        SERIES_ST[sid[name]] = _series(c)
        reports8[sid[name]] = sum(x["report_count"] for x in st_events if x["week"] > weeks - 1 - 8)
        STATIONS.append({"id": sid[name], "name": name, "commissionerate": comm, "lat": pt[0], "lng": pt[1],
                         "base": round(sum(c) / weeks, 3), "coverage": 1.0,
                         "localities": sorted({x["location_name"] for x in st_events} | gz_locs.get(name, set()))[:8]})
    vals = sorted(reports8.values()) or [0]
    median = vals[len(vals) // 2] or 1
    COVERAGE = {}
    for s in STATIONS:
        ratio = reports8.get(s["id"], 0) / median
        s["coverage"] = round(ratio, 3)
        COVERAGE[s["id"]] = {"articles": reports8.get(s["id"], 0), "ratio": round(ratio, 3),
                             "low": ratio < cfg["passport"].get("coverage_low_ratio", 0.5)}
    SERIES_COMM = {c: _series(counts(lambda x, c=c: x["commissionerate"] == c)) for c in COMMS}
    for pts in list(SERIES_ST.values()) + list(SERIES_COMM.values()):
        for p in pts:
            p["label"] = WEEKS[p["week"]]["label"]

    # ---- alerts (from the trust pipeline) + reviews (from our table)
    by_id = {x["event_id"]: x for x in EVENTS}
    st_by_name = {s["name"]: s for s in STATIONS}
    gz_comms = gazetteer()["commissionerates"]
    aq = select(Alert).where(Alert.crime_type == "narcotics", Alert.crime_type.notin_(sens))  # console scope
    if dataset != "all":
        aq = aq.where(Alert.data_label == dataset)
    ALERTS = []
    trust_alerts = db.scalars(aq).all()
    revs = reviews_for(db, [a.alert_id for a in trust_alerts])
    REVIEWS = {}
    for a in trust_alerts:
        wk = (week_start(a.week_start) - first).days // 7
        if not 0 <= wk < weeks:
            skipped["alerts_outside_window"] += 1
            continue
        if a.area in COMMS:
            c = gz_comms[a.area]
            station = {"id": f"{a.area.lower()}-all", "name": f"{a.area} (all stations)", "commissionerate": a.area,
                       "lat": c["lat"], "lng": c["lng"], "base": round(sum(x["count"] for x in SERIES_COMM[a.area]) / weeks, 3),
                       "coverage": 1.0, "localities": [], "area_level": "commissionerate"}
            SERIES_ST.setdefault(station["id"], SERIES_COMM[a.area])
        else:
            station = {**st_by_name.get(_station_name(a.area), {"id": sid.get(a.area, a.area.lower()), "name": a.area,
                       "commissionerate": commissionerate_of(a.area), "lat": None, "lng": None, "base": 0,
                       "coverage": 1.0, "localities": []}), "area_level": "police_station"}
        checks = [{"key": CHECK_KEY.get(ch.get("check"), ch.get("check")), "status": ch.get("status"),
                   "detail": ch.get("detail", "")} for ch in (a.checks or [])]
        statuses = {ch["status"] for ch in checks}
        verdict = "held" if a.passport_status == "held" or "fail" in statuses else "attention" if "flag" in statuses else "ready"
        ALERTS.append({"id": a.alert_id, "station": station, "week": wk, "observed": a.observed, "expected": a.baseline,
                       "p": a.p_value, "events": [by_id[i] for i in (a.event_ids or []) if i in by_id],
                       "checks": checks, "verdict": verdict, "data_label": a.data_label})
        if revs[a.alert_id]:
            r = revs[a.alert_id][-1]
            REVIEWS[a.alert_id] = {"decision": DECISION[r.decision], "reason": r.reason, "reviewer": r.reviewer,
                                   "at": _iso(r.created_at)}
    ALERTS.sort(key=lambda x: (-x["week"], x["p"]))

    # ---- official figures (labelled; never mixed with news-derived counts)
    OFFICIAL = {}
    tg = db.scalars(select(OfficialStat).where(OfficialStat.crime_type == "narcotics", OfficialStat.area == "Telangana",
                                              OfficialStat.is_mock.is_(False)).order_by(OfficialStat.period_start)).all()
    if len(tg) >= 2:
        a0, a1 = tg[0], tg[-1]
        OFFICIAL["telangana"] = {"label": "Telangana narcotics cases",
                                 "from": {"period": f"{a0.period_start.year}-{str(a0.period_end.year)[2:]}", "value": a0.count},
                                 "to": {"period": f"{a1.period_start.year}-{str(a1.period_end.year)[2:]}", "value": a1.count},
                                 "change": f"{(a1.count - a0.count) / a0.count * 100:+.2f}%", "source": a1.source_url or a1.source_name,
                                 "verified": a1.verified, "notes": a1.notes}
    cy = db.scalars(select(OfficialStat).where(OfficialStat.crime_type == "narcotics", OfficialStat.area == "Cyberabad",
                                              OfficialStat.is_mock.is_(False))).first()
    if cy:
        OFFICIAL["cyberabad"] = {"label": "Cyberabad NDPS cases", "period": str(cy.period_end.year), "value": cy.count,
                                 "change": (m.group(1) if (m := re.search(r"change ([+-]?\d+(?:\.\d+)?%)", cy.notes or "")) else None),
                                 "source": cy.source_url or cy.source_name, "verified": cy.verified}

    CONFIG = {"pThreshold": cfg["detection"]["p_value_threshold"], "ewmaAlpha": cfg["detection"]["ewma_alpha"],
              "h3Res": cfg["h3"]["resolution"], "smallCountThreshold": cfg["privacy"]["small_count_threshold"],
              "freshnessDays": cfg["passport"]["freshness_max_days"], "coverageLowRatio": 0.5,
              "now": (end_week + timedelta(days=6)).isoformat()}
    COMMISSIONERATES = [{"id": c, "landmark": LANDMARK[c], "center": [gz_comms[c]["lng"], gz_comms[c]["lat"]], "zoom": ZOOM[c]}
                        for c in COMMS]
    labels = sorted({x["data_label"] for x in EVENTS})
    return {
        "meta": {"dataset": dataset, "data_labels": labels, "data_label_text": [DATA_LABELS.get(l, l) for l in labels],
                 "show_mock_banner": "MOCK" in labels, "generated_at": _iso(datetime.now(timezone.utc)),
                 "skipped": dict(skipped), "map_attribution": OSM_CREDIT,
                 "alert_level": sorted({x["station"]["area_level"] for x in ALERTS}),
                 "post_review": "POST /alerts/{id}/review?view=police  (header X-Reviewer-Token)",
                 "follow_zone": "POST /watch_zones?view=police"},
        "CONFIG": CONFIG, "STATIONS": STATIONS, "COMMISSIONERATES": COMMISSIONERATES, "WEEKS": WEEKS,
        "CURRENT_WEEK": weeks - 1, "EVENTS": EVENTS,
        "SERIES": {"stations": SERIES_ST, "commissionerates": SERIES_COMM}, "COVERAGE": COVERAGE,
        "ALERTS": ALERTS, "REVIEWS": REVIEWS, "OFFICIAL": OFFICIAL, "PROTECTED": protected_payload(db), "OFFICIAL_TABLE": official_table(db),
    }
