"""Pipeline orchestration (backend).

Two modes:
  * TRUST mode (Supabase, default there): the trust pipeline (sakshyam_trust) owns reports/events/
    event_sources/alerts. The backend collects articles + dated press notes and exports them as JSONL
    for it (app/ingest/export.py). The functions below refuse to write the trust tables.
  * LOCAL mode (SQLite offline dev, tests, mock seed): this runner is a stand-in that writes those tables
    in exactly the trust pipeline's shape:
        articles(new) -> extract -> [drop sensitive] -> reports -> merge -> events/event_sources
        events -> weekly counts per police station -> detect -> passport -> alerts
"""
from __future__ import annotations

import logging
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import changelog
from ..config import sensitive_categories, settings
from ..models import MOCK, Alert, Article, Event, EventSource, Report
from ..review_state import is_final, reviews_for
from . import detect as detect_mod
from .extract import extract
from .locate import locate
from .merge import evidence_label, origin_key, same_event
from .passport import COUNTABLE, run_passport

log = logging.getLogger("sakshyam.pipeline")
PRECISION_RANK = {"exact": 0, "locality": 1, "police_station": 2, "district": 3}


def _local_only() -> dict | None:
    if settings.trust_owns_tables:
        return {"skipped": "trust pipeline owns reports/events/alerts; export records with /admin/export instead"}
    return None


# ------------------------------------------------------------------ extract
def process_articles(db: Session, limit: int = 200) -> dict:
    if (skip := _local_only()):
        return skip
    stats: dict = defaultdict(int)
    for a in db.scalars(select(Article).where(Article.status == "new").limit(limit)).all():
        pub = a.published_at.date() if a.published_at else None
        try:
            result, used = extract(a.title, a.raw_text or "", pub)
        except Exception:
            log.exception("extraction crashed for article %s", a.id)
            a.status = "failed"
            stats["failed"] += 1
            continue
        if result and result.get("sensitive_category"):
            db.delete(a)  # privacy rule: no event, pin, headline, link or stored text
            stats["dropped_sensitive"] += 1
            continue
        if not result:
            a.status, a.raw_text, a.title = "not_crime", None, None
            stats["not_crime"] += 1
            continue
        method = {k.removeprefix("method_"): result.get(k) for k in result if k.startswith("method_")}
        qty = ({"value": result["quantity_value"], "unit": result.get("quantity_unit")}
               if result.get("quantity_value") is not None else None)
        r = Report(
            report_id=a.record_id, publisher=a.outlet, source_type=a.source_type, url=a.url,
            published_at=a.published_at or a.fetched_at, headline=None, is_crime_event=True,  # headlines carry names
            crime_type=result["crime_type"], kind=result.get("kind") or "incident",
            summary=result.get("summary") or "",
            incident_date=date.fromisoformat(result["incident_date"]) if result.get("incident_date") else pub,
            location_text=result.get("location_text"), police_station_text=result.get("police_station_text"),
            district_or_commissionerate=result.get("district_or_commissionerate") or a.commissionerate_hint,
            quantity=qty, attribution=result.get("attribution") or "unspecified",
            hedging=bool(result.get("hedging")), denial=bool(result.get("denial")), method=method,
            extracted_by=used if used in ("llm", "rules") else "rules", validation_flags=[], data_label=a.data_label,
        )
        db.add(r)
        a.origin_key = origin_key(a.outlet, a.raw_text or a.title)
        a.report_id, a.status, a.raw_text, a.title = r.report_id, "extracted", None, None  # text + title deleted
        stats["extracted"] += 1
        stats[f"via_{used}"] += 1
    db.commit()
    return dict(stats)


# ------------------------------------------------------------------ merge
def _origin_display(key: str | None, publisher: str) -> str:
    if key and key.startswith("wire:"):
        return f"{key[5:]} (wire)"
    return publisher


def _loc(r: Report) -> dict:
    return locate(r.location_text, r.police_station_text, r.district_or_commissionerate) or {}


def _ns(r: Report, loc: dict) -> SimpleNamespace:
    q = r.quantity or {}
    return SimpleNamespace(crime_type=r.crime_type, summary=r.summary, incident_date=r.incident_date,
                           lat=loc.get("lat"), lng=loc.get("lng"), quantity_value=q.get("value"))


def _event_reports(db: Session, event_id: str) -> list[Report]:
    ids = db.scalars(select(EventSource.report_id).where(EventSource.event_id == event_id)).all()
    return db.scalars(select(Report).where(Report.report_id.in_(ids))).all() if ids else []


def _refresh_event(db: Session, ev: Event) -> None:
    reps = _event_reports(db, ev.event_id)
    arts = {a.report_id: a for a in db.scalars(select(Article).where(
        Article.report_id.in_([r.report_id for r in reps]))).all()}
    items = [(r, arts.get(r.report_id) or SimpleNamespace(origin_key=None, is_mock=r.data_label == MOCK)) for r in reps]
    origins = sorted({_origin_display(a.origin_key, r.publisher) for r, a in items})
    km = Counter(r.kind for r in reps)
    label, reasons = evidence_label(items)
    if ev.evidence_label and ev.evidence_label != label:
        changelog.append(db, "pipeline", "evidence_label_changed", "event", ev.event_id,
                         {"from": ev.evidence_label, "to": label})
    ev.report_count, ev.origin_publishers, ev.independent_origins = len(reps), origins, len(origins)
    ev.kind_mix = {"incident": km.get("incident", 0), "enforcement": km.get("enforcement", 0)}
    ev.kind = "enforcement" if km.get("enforcement", 0) >= km.get("incident", 0) else "incident"
    ev.evidence_label, ev.trust_reasons = label, reasons
    ev.has_denial = any(r.denial for r in reps)
    ev.latest_published_at = max(r.published_at for r in reps)
    ev.sources = [{"outlet": r.publisher, "url": r.url, "published_at": r.published_at.isoformat(),
                   "source_type": r.source_type} for r in reps]
    labels = {r.data_label for r in reps}
    ev.data_label = labels.pop() if len(labels) == 1 else "mixed"
    best = min((( _loc(r), r) for r in reps), key=lambda x: PRECISION_RANK.get(x[0].get("geo_precision"), 9))
    loc = best[0]
    if loc:
        ev.lat, ev.lng, ev.geo_precision, ev.h3_cell = loc["lat"], loc["lng"], loc["geo_precision"], loc["h3_cell"]
        ev.location_name, ev.police_station, ev.commissionerate = (loc["location_name"], loc["police_station"],
                                                                   loc["commissionerate"])


def merge_reports(db: Session) -> dict:
    if (skip := _local_only()):
        return skip
    stats: dict = defaultdict(int)
    linked = select(EventSource.report_id)
    pending = db.scalars(select(Report).where(Report.report_id.notin_(linked)).order_by(Report.published_at)).all()
    for r in pending:
        if r.crime_type in sensitive_categories():
            continue  # defence in depth: sensitive reports never become events
        rn = _ns(r, _loc(r))
        q = select(Event).where(Event.crime_type == r.crime_type)
        if r.incident_date:
            q = q.where(Event.incident_date.between(r.incident_date - timedelta(days=3), r.incident_date + timedelta(days=3)))
        match = None
        for e in db.scalars(q).all():
            first = _event_reports(db, e.event_id)
            eq = (first[0].quantity or {}).get("value") if first else None
            en = SimpleNamespace(crime_type=e.crime_type, summary=e.summary, incident_date=e.incident_date,
                                 lat=e.lat, lng=e.lng, quantity_value=eq)
            if same_event(rn, en):
                match = e
                break
        if match is None:
            match = Event(crime_type=r.crime_type, kind=r.kind, summary=r.summary,
                          incident_date=r.incident_date or r.published_at.date(), evidence_label="",
                          latest_published_at=r.published_at, data_label=r.data_label)
            db.add(match)
            db.flush()
            stats["new_events"] += 1
        else:
            stats["merged_into_existing"] += 1
        db.add(EventSource(event_id=match.event_id, report_id=r.report_id))
        db.flush()
        _refresh_event(db, match)
    db.commit()
    return dict(stats)


# ------------------------------------------------------------------ detect + passport
def weekly_counts(events: list[Event]) -> dict[date, int]:
    out: dict[date, int] = defaultdict(int)
    for e in events:
        if e.incident_date:
            out[detect_mod.week_start(e.incident_date)] += 1
    return out


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def run_detection(db: Session, crime_type: str = "narcotics", as_of: date | None = None, actor: str = "pipeline") -> dict:
    if (skip := _local_only()):
        return skip
    if crime_type in sensitive_categories():
        return {"skipped": "sensitive category never alerts"}
    as_of = as_of or date.today()
    current = detect_mod.week_start(as_of)
    since = current - timedelta(weeks=12)
    all_events = db.scalars(select(Event).where(Event.crime_type == crime_type, Event.incident_date >= since,
                                                Event.incident_date < current + timedelta(days=7))).all()
    countable = [e for e in all_events if e.evidence_label in COUNTABLE]  # Unverified never counts
    by_area: dict[str, list[Event]] = defaultdict(list)
    for e in countable:
        if e.police_station:
            by_area[e.police_station].append(e)
    usual = _usual_enforcement_share(countable, current)
    created = []
    for area, evs in by_area.items():
        res = detect_mod.detect(weekly_counts(evs), current)
        if not res["is_candidate"]:
            continue
        cur = [e for e in evs if detect_mod.week_start(e.incident_date) == current]
        cov = _area_weekly_avg(all_events, evs[0].commissionerate, current)
        pp = run_passport({**res, "crime_type": crime_type}, cur, {"weekly_avg": cov}, usual,
                          now=datetime.combine(as_of, datetime.max.time(), tzinfo=timezone.utc))
        alert_id = f"alt_{_slug(area)}_{crime_type}_{current.isoformat()}"
        alert = db.get(Alert, alert_id)
        if alert and is_final(alert, reviews_for(db, [alert_id])[alert_id]):
            continue  # a person already decided; keep the evidence they decided on
        if alert is None:
            alert = Alert(alert_id=alert_id, area=area, crime_type=crime_type, week_start=current,
                          observed=0, baseline=0, p_value=1, passport_status="needs_review", data_label=MOCK)
            db.add(alert)
        labels = {e.data_label for e in cur}
        alert.observed, alert.baseline, alert.p_value = res["observed"], res["expected"], res["p_value"]
        alert.event_ids = [e.event_id for e in cur]
        alert.passport_status, alert.flags, alert.checks = pp["passport_status"], pp["flags"], pp["checks"]
        alert.data_label = labels.pop() if len(labels) == 1 else "mixed"
        db.flush()
        changelog.append(db, actor, "alert_candidate", "alert", alert_id,
                         {"passport_status": alert.passport_status, "observed": alert.observed,
                          "baseline": alert.baseline, "p_value": alert.p_value})
        created.append({"id": alert_id, "area": area, "passport_status": alert.passport_status})
    db.commit()
    return {"week_start": current.isoformat(), "alerts": created}


def _usual_enforcement_share(events: list[Event], current: date) -> float | None:
    past = [e for e in events if detect_mod.week_start(e.incident_date) < current]
    return sum(1 for e in past if e.is_enforcement_only) / len(past) if past else None


def _area_weekly_avg(events: list[Event], commissionerate: str | None, current: date, weeks: int = 8) -> float:
    """Coverage at commissionerate level: station-level news volume is always thin."""
    since = current - timedelta(weeks=weeks)
    n = sum(e.report_count for e in events if e.commissionerate == commissionerate and since <= e.incident_date < current)
    return n / weeks


def run_all(db: Session) -> dict:
    if settings.trust_owns_tables:
        from ..ingest.export import export_jsonl
        return {"export": export_jsonl(db)}
    return {"extract": process_articles(db), "merge": merge_reports(db), "detect": run_detection(db)}
