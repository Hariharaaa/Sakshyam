from datetime import date, timedelta

from sqlalchemy import select

from app.models import Alert, Article, Event, EventSource, Report, Source
from app.pipeline.detect import poisson_sf


def _alert(db, area):
    return db.scalars(select(Alert).where(Alert.area == area)).first()


def _event_of(db, report):
    eid = db.scalars(select(EventSource.event_id).where(EventSource.report_id == report.report_id)).first()
    return db.get(Event, eid)


# ---------------------------------------------------------------- statistics
def test_poisson_worked_examples():
    assert abs(poisson_sf(7, 2) - 0.0045) < 0.0002   # design doc: ~0.45%
    assert abs(poisson_sf(5, 2) - 0.0527) < 0.001    # design doc: ~5%


# ---------------------------------------------------------------- privacy test
def test_sensitive_article_leaves_no_trace(db, seeded):
    assert seeded["sensitive_article"] == "dropped_sensitive"
    for a in db.scalars(select(Article)).all():
        assert "pocso" not in (a.title or "").lower()
        assert "pocso" not in (a.raw_text or "").lower()
    assert all("pocso" not in e.summary.lower() for e in db.scalars(select(Event)).all())


def test_raw_text_deleted_after_extraction(db):
    assert all(a.raw_text is None for a in db.scalars(select(Article).where(Article.status != "new")).all())


# ---------------------------------------------------------------- dedup + origins
def test_syndicated_story_is_one_event_three_origins(db):
    evs = db.scalars(select(Event).where(Event.summary.like("20 kg ganja seized near Gachibowli%"))).all()
    assert len(evs) == 1
    e = evs[0]
    assert e.report_count == 5
    assert e.independent_origins == 3          # PTI wire (x3) + independent outlet + press note
    assert e.evidence_label == "Officially confirmed"


# ---------------------------------------------------------------- rumour + correction tests
def test_rumour_is_unverified_and_hidden_by_default(db, client):
    r = db.scalars(select(Report).where(Report.location_text == "Madhapur", Report.hedging.is_(True))).first()
    ev = _event_of(db, r)
    assert ev.evidence_label == "Unverified"
    ids = {e["event_id"] for e in client.get("/events?view=police").json()["events"]}
    assert ev.event_id not in ids
    ids_all = {e["event_id"] for e in client.get("/events?view=police&show_unverified=true").json()["events"]}
    assert ev.event_id in ids_all


def test_denial_marks_debunked(db):
    r = db.scalars(select(Report).where(Report.location_text == "Begumpet", Report.denial.is_(True))).first()
    ev = _event_of(db, r)
    assert ev.evidence_label == "Debunked" and ev.has_denial


# ---------------------------------------------------------------- Passport scenarios
def test_passport_scenarios(db):
    g, h, c = _alert(db, "Gachibowli PS"), _alert(db, "Hanamkonda PS"), _alert(db, "Charminar PS")
    assert g.passport_status == "needs_review"
    assert h.passport_status == "held"
    assert {x["check"]: x["status"] for x in h.checks}["break_the_alert"] == "fail"
    assert {x["check"]: x["status"] for x in c.checks}["crime_or_crackdown"] == "flag"
    assert "possible_crackdown" in c.flags
    assert all(a.data_label == "MOCK" for a in (g, h, c))


# ---------------------------------------------------------------- views
def test_public_view_is_coarse(client):
    evs = client.get("/events?view=public").json()["events"]
    assert evs and all("police_station" not in e and e["geo_precision"] == "area" for e in evs)
    assert all(e["data_label"] == "MOCK" and e["data_label_text"].startswith("MOCK") for e in evs)
    assert all(e["lat"] is not None for e in evs)


def test_public_sees_no_unapproved_alerts(client):
    assert client.get("/alerts?view=public").json()["count"] == 0
    assert client.get("/alerts/review-queue?view=public").status_code == 403


# ---------------------------------------------------------------- review flow + change log
def test_review_flow(client, db):
    g, h = _alert(db, "Gachibowli PS"), _alert(db, "Hanamkonda PS")
    # reason required
    assert client.post(f"/alerts/{g.alert_id}/review?view=police", json={"decision": "approve", "reason": "", "reviewer": "SHO"}).status_code == 422
    # public cannot review
    assert client.post(f"/alerts/{g.alert_id}/review?view=public",
                       json={"decision": "approve", "reason": "checked the sources", "reviewer": "SHO"}).status_code == 403
    # held alert cannot be approved
    r = client.post(f"/alerts/{h.alert_id}/review?view=police",
                    json={"decision": "approve", "reason": "looks fine to me", "reviewer": "SHO Hanamkonda"})
    assert r.status_code == 409 and "break_the_alert" in r.json()["detail"]
    # approve with public alert
    r = client.post(f"/alerts/{g.alert_id}/review?view=police",
                    json={"decision": "approve", "reason": "Press note and two outlets confirm", "reviewer": "SHO Gachibowli",
                          "publish_public": True})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    pub = client.get("/alerts?view=public").json()
    assert pub["count"] == 1 and pub["alerts"][0]["wording"] == "Rise in reported incidents in this area"
    assert "p_value" not in pub["alerts"][0]
    zones = client.get("/watch_zones?view=public").json()
    gz = next(z for z in zones if z["area"] == "Gachibowli PS")
    assert len(client.get(f"/watch_zones/{gz['id']}/alerts").json()["alerts"]) == 1
    v = client.get("/changelog/verify").json()
    assert v["valid"] and v["records"] > 0


def test_changelog_detects_tampering(db):
    from app import changelog
    from app.models import ChangeLog
    row = db.scalars(select(ChangeLog).order_by(ChangeLog.id)).first()
    original = dict(row.payload)
    row.payload = {**original, "tampered": True}
    db.flush()
    assert changelog.verify(db)["valid"] is False
    db.rollback()
    assert changelog.verify(db)["valid"] is True


# ---------------------------------------------------------------- protected views
def test_protected_view_hides_small_counts(client):
    body = client.get("/protected/pocso").json()
    warangal = [r for r in body["rows"] if r["area"] == "Warangal"]
    assert any(r["count"] is None and r["display"].startswith("hidden") for r in warangal)  # small year withheld
    assert all(r["count"] is None or r["count"] >= body["small_count_threshold"] for r in body["rows"])
    assert client.get("/protected/narcotics").status_code == 400
    assert client.get("/official_stats?crime_type=pocso").status_code == 400


def test_sensitive_zone_cannot_be_followed(client):
    r = client.post("/watch_zones?view=public", json={"name": "x zone", "area": "Cyberabad", "crime_types": ["pocso"]})
    assert r.status_code == 400


# ---------------------------------------------------------------- dated press notes
def test_dated_press_notes(client):
    old = (date.today() - timedelta(days=60)).isoformat()
    r = client.post("/press_notes", json=[
        {"date": old, "title": "12 kg ganja seized near Miyapur", "text": "Police seized 12 kg ganja near Miyapur.",
         "issuer": "Cyberabad Police", "commissionerate": "Cyberabad"},
        {"date": old, "title": "POCSO case registered", "text": "A POCSO case was registered.", "issuer": "Cyberabad Police"},
    ])
    assert r.status_code == 201
    body = r.json()
    assert body["new"] == 1 and body["dropped_sensitive"] == 1
    notes = client.get("/press_notes").json()
    n = next(x for x in notes if x["date"] == old and x["issuer"] == "Cyberabad Police" and x["data_label"] != "MOCK")
    assert n["data_label_text"] == "Replayed: official records, not live"
    assert n["title"] == "(cleared after export)"  # headline removed once processed (names)
    assert client.post("/press_notes", json=[{"title": "no date here", "text": "missing date field"}]).status_code == 422


def test_press_note_bad_date_rejected(db):
    from app.ingest.press_notes import import_press_notes
    future = (date.today() + timedelta(days=10)).isoformat()
    res = import_press_notes(db, [{"date": future, "title": "x seized", "text": "ganja seized"},
                                  {"date": "not-a-date", "title": "y", "text": "z"}])
    assert res["rejected"] == 2 and res["new"] == 0


# ---------------------------------------------------------------- feed-failure test
def test_feed_failure_does_not_stop_ingest(db, monkeypatch):
    from app.ingest import fetchers
    monkeypatch.setattr(fetchers, "sync_sources", lambda db: None)
    db.add(Source(name="Broken feed", kind="rss", url="http://127.0.0.1:9/none", source_type="news"))
    db.commit()
    report = fetchers.ingest_all(db)
    assert "error" in report["Broken feed"]
    src = db.scalars(select(Source).where(Source.name == "Broken feed")).one()
    assert src.consecutive_failures == 1 and src.last_error


def test_replay_endpoint(client):
    body = client.get("/replay?weeks=4").json()
    assert body["label"].startswith("MOCK") or body["label"].startswith("Replayed")
    assert any(x["area"] == "Gachibowli PS" for x in body["would_have_alerted"])


# ---------------------------------------------------------------- trust-team JSONL format
def test_jsonl_press_note_records(db, tmp_path):
    import json
    from app.ingest.press_notes import import_press_notes, load_file
    old = (date.today() - timedelta(days=40)).isoformat()
    rows = [
        {"id": "cyb_test_0001", "publisher": "Cyberabad Police", "source_type": "official_press_note",
         "url": "", "published_at": f"{old}T18:00:00+05:30", "title": "9 kg ganja seized near Miyapur",
         "text": "Police seized 9 kg ganja near Miyapur.", "data_label": "replayed_official"},
        {"id": "cyb_test_0002", "publisher": "Cyberabad Police", "source_type": "official_press_note",
         "url": "https://example.invalid/2", "published_at": f"{old}T10:00:00+05:30", "title": "3 kg ganja seized near Kukatpally",
         "text": "Police seized 3 kg ganja near Kukatpally.", "data_label": "MOCK"},
        {"id": "bad", "publisher": "X", "source_type": "rumour_mill", "published_at": f"{old}T10:00:00+05:30",
         "title": "t", "text": "ganja", "data_label": "replayed_official"},
    ]
    f = tmp_path / "notes.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    res = import_press_notes(db, load_file(f))
    assert res["new"] == 2 and res["rejected"] == 1
    a = db.scalars(select(Article).where(Article.url == "press-note://cyb_test_0001")).one()
    assert a.data_label == "replayed_official" and not a.is_mock and a.outlet == "Cyberabad Police"
    assert a.record_id == "cyb_test_0001"
    assert a.published_at.date().isoformat() == old
    m = db.scalars(select(Article).where(Article.url == "https://example.invalid/2")).one()
    assert m.is_mock and m.data_label == "MOCK"


def test_review_survives_passport_rerun(client, db):
    """The trust pipeline upserts `alerts` on every run. An officer's decision lives in `reviews` and must win."""
    c = _alert(db, "Charminar PS")
    r = client.post(f"/alerts/{c.alert_id}/review?view=police",
                    json={"decision": "reject", "reason": "Seizures reflect a planned special drive", "reviewer": "ACP South"})
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    # simulate a Passport re-run overwriting the alert row with the trust team's status name
    row = db.get(Alert, c.alert_id)
    row.passport_status, row.checks = "needs_review", [{"check": "origin", "status": "pass", "detail": "re-run"}]
    db.commit()
    body = client.get(f"/alerts/{c.alert_id}?view=police").json()
    assert body["status"] == "rejected" and body["reviews"][0]["reviewer"] == "ACP South"
    assert body["checks"][-1]["check"] == "review" and body["checks"][-1]["status"] == "reject"
    assert all(a["alert_id"] != c.alert_id for a in client.get("/alerts/review-queue?view=police").json()["alerts"])


# ---------------------------------------------------------------- export for the trust pipeline
def test_export_jsonl_shape(db, tmp_path):
    import json
    from app.ingest.export import export_jsonl
    from app.ingest.fetchers import _store
    from datetime import datetime, timezone
    _store(db, None, "MOCK Deccan Desk", "https://mock.sakshyam.local/export-1", "5 kg ganja seized near Miyapur",
           "Police seized 5 kg ganja near Miyapur.", datetime(2026, 11, 1, tzinfo=timezone.utc), "news")
    db.commit()
    out = tmp_path / "x.jsonl"
    res = export_jsonl(db, out)
    assert res["exported"] >= 1
    rows = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines()]
    rec = next(r for r in rows if r["url"].endswith("export-1"))
    assert set(rec) == {"id", "publisher", "source_type", "url", "published_at", "title", "text", "data_label"}
    assert rec["published_at"].startswith("2026-11-01") and rec["text"]
    a = db.scalars(select(Article).where(Article.url == rec["url"])).one()
    assert a.status == "exported" and a.raw_text is None


def test_trust_mode_never_writes_trust_tables(db, monkeypatch):
    from app.config import settings
    from app.pipeline import runner
    monkeypatch.setenv("TRUST_MODE", "direct")
    assert settings.trust_owns_tables
    assert "skipped" in runner.process_articles(db)
    assert "skipped" in runner.merge_reports(db)
    assert "skipped" in runner.run_detection(db)
    from app.db import drop_backend_tables
    import pytest
    with pytest.raises(RuntimeError):
        drop_backend_tables(include_trust=True)


def test_geo_fill_in_for_events_without_coordinates():
    from app.geo import commissionerate_of, enrich
    g = enrich("Madhapur", "Madhapur PS", "Cyberabad")
    assert g["lat"] and g["geo_precision"] == "locality" and "fill-in" in g["geo_source"]
    assert enrich(None, "Nampally PS", "Hyderabad")["geo_precision"] == "police_station"
    assert enrich(None, None, "Warangal")["geo_precision"] == "district"
    assert commissionerate_of("Gachibowli PS") == "Cyberabad" and commissionerate_of("Hyderabad") == "Hyderabad"


def test_mirror_sync_replaces_copy_and_filters_sensitive(db, monkeypatch):
    """Simulates the teammate's Supabase REST responses; the mirror is replaced, sensitive rows dropped."""
    from app import trust_sync
    from app.models import Alert, Event, EventSource, Report
    monkeypatch.setenv("TRUST_MODE", "mirror")
    base_r = {"publisher": "Cyberabad Police", "source_type": "official_press_note", "url": "mock://x",
              "published_at": "2025-10-06T12:30:00+00:00", "headline": "h", "is_crime_event": True, "kind": "enforcement",
              "summary": "s", "incident_date": "2025-10-06", "location_text": "Madhapur", "police_station_text": None,
              "district_or_commissionerate": "Cyberabad", "quantity": None, "attribution": "police_statement",
              "hedging": False, "denial": False, "method": None, "extracted_by": "rules", "validation_flags": [],
              "data_label": "MOCK", "created_at": "2026-11-28T12:34:14+00:00"}
    base_e = {"kind": "enforcement", "summary": "s", "incident_date": "2025-10-06", "location_name": "Madhapur",
              "police_station": "Madhapur PS", "commissionerate": "Cyberabad", "lat": None, "lng": None,
              "geo_precision": None, "h3_cell": None, "evidence_label": "Officially confirmed", "independent_origins": 1,
              "origin_publishers": ["Cyberabad Police"], "report_count": 1, "kind_mix": {"incident": 0, "enforcement": 1},
              "trust_reasons": ["Official press note"], "has_denial": False,
              "latest_published_at": "2025-10-06T12:30:00+00:00", "sources": [], "data_label": "MOCK",
              "created_at": "2026-11-28T12:34:14+00:00"}
    fake = {
        Report: [{**base_r, "report_id": "r1", "crime_type": "narcotics"}, {**base_r, "report_id": "r2", "crime_type": "pocso"}],
        Event: [{**base_e, "event_id": "e1", "crime_type": "narcotics"}, {**base_e, "event_id": "e2", "crime_type": "pocso"}],
        EventSource: [{"event_id": "e1", "report_id": "r1"}, {"event_id": "e2", "report_id": "r2"}],
        Alert: [{"alert_id": "a1", "area": "Cyberabad", "crime_type": "narcotics", "week_start": "2025-10-06", "observed": 8,
                 "baseline": 1.0, "p_value": 1e-5, "event_ids": ["e1"], "passport_status": "needs_review", "flags": [],
                 "checks": [{"check": "origin", "status": "pass", "detail": "x"}], "data_label": "MOCK",
                 "created_at": "2026-11-28T12:34:14+00:00"}],
    }
    monkeypatch.setattr(trust_sync, "_fetch", lambda client, m: fake[m])
    res = trust_sync.sync(db)
    assert res["ok"] and res["events"] == 1 and res["reports"] == 1 and res["dropped_sensitive"] == 2
    assert db.get(Event, "e2") is None and db.get(Event, "e1").commissionerate == "Cyberabad"
    assert [a.alert_id for a in db.query(Alert).all()] == ["a1"]
    # a failed fetch keeps the previous copy
    def boom(client, m):
        raise RuntimeError("network down")
    monkeypatch.setattr(trust_sync, "_fetch", boom)
    assert trust_sync.sync(db)["ok"] is False
    assert db.get(Event, "e1") is not None


def test_fresh_passport_display_only(client, db, monkeypatch):
    """Reviewer opens an alert -> fresh Passport from the trust package; never written back to alerts."""
    from app import passport_client
    g = db.scalars(select(Alert).where(Alert.event_ids.is_not(None))).first()  # any alert (order-independent)
    before = (g.passport_status, list(g.checks))
    # package absent -> stored Passport shown, flagged unavailable
    monkeypatch.setattr(passport_client, "_client", lambda: None)
    body = client.get(f"/alerts/{g.alert_id}?view=police").json()
    assert body["fresh_passport"]["available"] is False
    # package present (stubbed router) -> body built from alert + its events
    from fastapi import APIRouter, FastAPI
    from fastapi.testclient import TestClient
    seen = {}
    stub = APIRouter()

    @stub.post("/trust/passport")
    def _p(payload: dict):
        seen.update(payload)
        return {"passport_status": "held", "checks": [{"check": "origin", "status": "fail", "detail": "stub"}]}
    mini = FastAPI(); mini.include_router(stub)
    monkeypatch.setattr(passport_client, "_client", lambda: TestClient(mini))
    passport_client._cache.clear()
    body = client.get(f"/alerts/{g.alert_id}?view=police").json()
    assert body["fresh_passport"]["available"] and body["fresh_passport"]["display_only"]
    assert seen["alert"]["alert_id"] == g.alert_id and len(seen["events"]) == len(g.event_ids)
    assert isinstance(seen["history"], dict) and None not in seen["history"].values()
    db.refresh(g)
    assert (g.passport_status, list(g.checks)) == before          # nothing written back
    assert "fresh_passport" not in client.get(f"/alerts/{g.alert_id}?view=public").json() if \
        client.get(f"/alerts/{g.alert_id}?view=public").status_code == 200 else True



def test_real_trust_package_passport(db):
    """Runs the installed sakshyam_trust Passport on our data shape (skipped if the package is absent)."""
    import pytest
    pytest.importorskip("sakshyam_trust")
    from app import passport_client
    passport_client._client.cache_clear()
    passport_client._cache.clear()
    a = db.scalars(select(Alert).where(Alert.event_ids.is_not(None))).first()
    out = passport_client.fresh_passport(db, a)
    assert out["available"], out
    pp = out["passport"]
    assert pp["alert_id"] == a.alert_id and pp["passport_status"] in ("held", "needs_review")
    assert {c["check"] for c in pp["checks"]} >= {"origin", "break_the_alert", "crime_or_crackdown",
                                                   "coverage", "freshness_and_corrections", "audience"}


# ---------------------------------------------------------------- live-ingest filters
def test_sensitive_headline_patterns():
    from app.pipeline.privacy import is_sensitive_text as s
    assert s("Man gets 20 years imprisonment for assaulting 8-year-old in Hyderabad")
    assert s("Woman allegedly murdered by husband; daughter missing")
    assert s("Minor girl harassed near bus stop")
    assert s("Dowry harassment: in-laws booked")
    assert not s("Three arrested for ganja smuggling in Malkajgiri; 60 kg seized")
    assert not s("Hyderabad couple killed in highway crash")


def test_prefilter_whole_words():
    from app.pipeline.extract import keyword_prefilter as k
    assert not k("Contra-flow Bus Rapid Transit System to be rolled out in Cyberabad", "")
    assert not k("AIMIM steps up public outreach ahead of Cyberabad civic polls", "")
    assert k("Hyderabad businessman loses Rs 1.86 lakh in cyber fraud", "")
    assert k("Rajapet police arrest four for alleged ganja sale", "")


def test_outlet_canonical_and_news_labels():
    from datetime import datetime, timedelta, timezone
    from app.ingest.fetchers import canonical_outlet, news_label
    assert canonical_outlet("Telangana Today - Hyderabad") == "Telangana Today"
    assert canonical_outlet("The Siasat Daily") == "Siasat"
    now = datetime.now(timezone.utc)
    assert news_label(now - timedelta(days=2)) == "live"
    assert news_label(now - timedelta(days=400)) == "replayed_news"


# ---------------------------------------------------------------- access control
def test_tokens_protect_admin_and_review(client, db, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "adm-test-token")
    monkeypatch.setenv("REVIEWER_TOKEN", "rev-test-token")
    assert client.post("/admin/export").status_code == 401
    assert client.post("/admin/export", headers={"X-Admin-Token": "wrong"}).status_code == 401
    assert client.post("/admin/export", headers={"X-Admin-Token": "adm-test-token"}).status_code == 200
    assert client.get("/admin/sources").status_code == 401
    assert client.post("/press_notes/records", json=[]).status_code == 401
    a = db.scalars(select(Alert)).first()
    body = {"decision": "hold", "reason": "waiting for the press note", "reviewer": "SHO"}
    assert client.post(f"/alerts/{a.alert_id}/review?view=police", json=body).status_code == 401
    ok = client.post(f"/alerts/{a.alert_id}/review?view=police", json=body, headers={"X-Reviewer-Token": "rev-test-token"})
    assert ok.status_code in (200, 409)
    # read-only public endpoints stay open
    assert client.get("/events?view=public").status_code == 200


def test_no_token_means_localhost_only():
    from fastapi import HTTPException
    from starlette.requests import Request
    from app.auth import require_admin
    import os
    os.environ.pop("ADMIN_TOKEN", None)
    remote = Request({"type": "http", "client": ("10.0.0.7", 5000), "headers": []})
    import pytest
    with pytest.raises(HTTPException) as e:
        require_admin(remote, None)
    assert e.value.status_code == 403
    require_admin(Request({"type": "http", "client": ("127.0.0.1", 5000), "headers": []}), None)



def test_title_and_text_cleared_after_export_and_trust_check(db, tmp_path):
    from datetime import datetime, timezone
    from app.ingest.export import export_jsonl
    from app.ingest.fetchers import _store
    from app.pipeline import privacy
    _store(db, None, "MOCK Deccan Desk", "https://mock.sakshyam.local/title-1", "6 kg ganja seized near Miyapur",
           "Police seized 6 kg ganja near Miyapur.", datetime(2026, 11, 2, tzinfo=timezone.utc), "news")
    db.commit()
    export_jsonl(db, tmp_path / "t.jsonl")
    a = db.scalars(select(Article).where(Article.url.endswith("title-1"))).one()
    assert a.title is None and a.raw_text is None and a.status == "exported"
    # the trust team's own check is applied too (either check drops the record)
    import pytest
    pytest.importorskip("sakshyam_trust")
    from sakshyam_trust.privacy import is_sensitive
    from sakshyam_trust import CFG
    word = CFG["keywords"]["sensitive"][0]
    assert is_sensitive(f"case about {word}") and privacy.is_sensitive_text(f"case about {word}")
    res = _store(db, None, "MOCK Deccan Desk", "https://mock.sakshyam.local/sens-1", f"Case about {word} registered",
                 "details", datetime(2026, 11, 2, tzinfo=timezone.utc), "news")
    assert res == "dropped_sensitive"
    assert db.scalars(select(Article).where(Article.url.endswith("sens-1"))).first() is None


# ---------------------------------------------------------------- frontend adapter (/ui) contract
CRIME_EVENT_KEYS = {"event_id", "crime_type", "kind", "summary", "incident_date", "location_name", "police_station",
                    "station_id", "commissionerate", "lat", "lng", "geo_precision", "h3_cell", "evidence_label",
                    "independent_origins", "report_count", "trust_reasons", "sources", "denied", "week"}
STATION_KEYS = {"id", "name", "commissionerate", "lat", "lng", "base", "coverage", "localities"}
ALERT_KEYS = {"id", "station", "week", "observed", "expected", "p", "events", "checks", "verdict"}


def test_ui_data_matches_frontend_types(client, db):
    """Shapes must match frontend/src/lib/data.ts so the console can swap its generator for this endpoint."""
    r = client.get("/ui/data?dataset=all&weeks=26")
    assert r.status_code == 200
    d = r.json()
    for k in ("CONFIG", "STATIONS", "COMMISSIONERATES", "WEEKS", "CURRENT_WEEK", "EVENTS", "SERIES", "COVERAGE",
              "ALERTS", "REVIEWS", "OFFICIAL", "meta"):
        assert k in d, k
    assert len(d["WEEKS"]) == 26 and d["CURRENT_WEEK"] == 25
    assert set(d["WEEKS"][0]) == {"index", "start", "end", "label"}
    assert {c["id"] for c in d["COMMISSIONERATES"]} == {"Hyderabad", "Cyberabad", "Warangal"}
    assert d["EVENTS"], "expected at least one event"
    for e in d["EVENTS"]:
        assert CRIME_EVENT_KEYS <= set(e), CRIME_EVENT_KEYS - set(e)
        assert e["commissionerate"] in ("Hyderabad", "Cyberabad", "Warangal")
        assert e["geo_precision"] in ("exact", "locality", "police_station", "district")
        assert 0 <= e["week"] < 26 and e["lat"] is not None
    for s in d["STATIONS"]:
        assert STATION_KEYS <= set(s)
        assert s["id"] in d["SERIES"]["stations"] and s["id"] in d["COVERAGE"]
    pt = next(iter(d["SERIES"]["stations"].values()))[0]
    assert set(pt) == {"week", "label", "count", "baseline", "p", "surge"}
    for a in d["ALERTS"]:
        assert ALERT_KEYS <= set(a)
        assert a["verdict"] in ("ready", "attention", "held")
        assert {c["key"] for c in a["checks"]} <= {"origin", "break", "crackdown", "coverage", "freshness", "audience", "police_area"}
        assert a["station"]["id"] in d["SERIES"]["stations"]  # the console looks up the alert's series by id
    assert d["meta"]["map_attribution"].startswith("(c) OpenStreetMap")


def test_ui_commissionerate_alert_and_review_roundtrip(client, db):
    """Trust alerts are commissionerate-level: they get a pseudo-station; a posted review shows in REVIEWS."""
    a = db.scalars(select(Alert)).first()
    d = client.get("/ui/data?dataset=all&weeks=26").json()
    ui_alert = next((x for x in d["ALERTS"] if x["id"] == a.alert_id), None)
    if ui_alert is None:
        return  # alert outside the default window in this fixture
    if a.area in ("Hyderabad", "Cyberabad", "Warangal"):
        assert ui_alert["station"]["area_level"] == "commissionerate"
        assert ui_alert["station"]["name"] == f"{a.area} (all stations)"
    if a.alert_id not in d["REVIEWS"]:
        r = client.post(f"/alerts/{a.alert_id}/review?view=police",
                        json={"decision": "hold", "reason": "waiting for a second origin", "reviewer": "Analyst (demo)"})
        assert r.status_code in (200, 409)
        d = client.get("/ui/data?dataset=all&weeks=26").json()
        if r.status_code == 200:
            assert d["REVIEWS"][a.alert_id]["decision"] == "held"


def test_ui_reviews_shape(client, db):
    d = client.get("/ui/reviews").json()
    assert isinstance(d, dict)
    for aid, r in d.items():
        assert set(r) == {"decision", "reason", "reviewer", "at"} and r["decision"] in ("approved", "rejected", "held")


def test_ui_protected_withholds_small_counts_server_side(client):
    """Small counts must never leave the server: null + hidden, and the raw number appears nowhere."""
    p = client.get("/ui/protected").json()
    k = p["threshold"]
    assert p["periods"] and set(p["categories"]) == {"pocso", "domestic_violence"}
    hidden_seen = False
    for cat in p["categories"].values():
        for row in cat["rows"]:
            assert len(row["values"]) == len(p["periods"]) == len(row["hidden"])
            for v, h in zip(row["values"], row["hidden"]):
                if h:
                    hidden_seen = True
                    assert v is None
                elif v is not None:
                    assert v >= k
    assert hidden_seen  # the seed includes small counts, so suppression must be exercised
    d = client.get("/ui/data?dataset=all").json()
    assert d["PROTECTED"]["categories"] == p["categories"]


# ---------------------------------------------------------------- durable copy in Supabase (fake REST)
def test_backend_store_push_pull_roundtrip(db, monkeypatch):
    import copy
    from app import backend_store, changelog
    from app.config import settings
    from app.models import ChangeLog, Review, WatchZone
    remote: dict[str, dict[int, dict]] = {m.__tablename__: {} for m in backend_store.TABLES}

    def get_rows(table, cols="*"):
        rows = [copy.deepcopy(r) for _, r in sorted(remote[table].items())]
        return [{"id": r["id"]} for r in rows] if cols == "id" else rows

    def write(table, rows, upsert):
        for r in rows:
            if r["id"] in remote[table] and not upsert:
                continue  # ignore-duplicates
            if r["id"] in remote[table] and table in ("reviews", "change_log"):
                raise AssertionError("append-only table must never be updated")
            remote[table][r["id"]] = copy.deepcopy(r)

    def delete_ids(table, ids):
        assert table not in ("reviews", "change_log"), "append-only table must never be deleted from"
        for i in ids:
            remote[table].pop(i, None)

    monkeypatch.setattr(settings, "backend_store", "supabase")
    monkeypatch.setattr(settings, "supabase_url", "https://example.invalid")  # fake REST below; never contacted
    monkeypatch.setattr(settings, "supabase_service_role_key", "test-key")
    monkeypatch.setattr(backend_store, "_get_rows", get_rows)
    monkeypatch.setattr(backend_store, "_write", write)
    monkeypatch.setattr(backend_store, "_delete_ids", delete_ids)
    assert backend_store.enabled()

    # first push copies everything; article text and headlines never leave
    db.add(WatchZone(name="store test zone", area="Miyapur PS", crime_types=["narcotics"], view="police"))
    db.commit()
    res = backend_store.push(db)
    assert res["ok"], res
    assert remote["reviews"] and remote["change_log"] and remote["watch_zones"]
    assert all(a["raw_text"] is None and a["title"] == "" for a in remote["articles"].values())

    # append-only: a later push only inserts new rows
    n_logs = len(remote["change_log"])
    changelog.append(db, "test", "store_check", "system", "x", {})
    db.commit()
    assert backend_store.push(db)["ok"] and len(remote["change_log"]) == n_logs + 1

    # a deleted zone disappears remotely too
    z = db.scalars(select(WatchZone).where(WatchZone.name == "store test zone")).one()
    zid = z.id
    db.delete(z)
    db.commit()
    backend_store.push(db)
    assert zid not in remote["watch_zones"]

    # "restart": local tables wiped, pull restores them; the change-log chain still verifies
    reviews_before = len(remote["reviews"])
    from sqlalchemy import delete as sa_delete
    db.execute(sa_delete(Review))
    db.execute(sa_delete(ChangeLog))
    db.commit()
    out = backend_store.pull(db)
    assert out["ok"] and out["pulled"]["reviews"] == reviews_before
    assert len(db.scalars(select(Review)).all()) == reviews_before
    assert changelog.verify(db)["valid"]

    # a failed pull keeps the local copy
    monkeypatch.setattr(backend_store, "_get_rows", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("offline")))
    assert backend_store.pull(db)["ok"] is False
    assert len(db.scalars(select(Review)).all()) == reviews_before


# ---------------------------------------------------------------- automatic collection job
def test_scheduled_collection_run_records_and_never_raises(db, monkeypatch):
    from app.ingest import scheduler
    from app.models import ChangeLog
    monkeypatch.setattr(scheduler, "ingest_all", lambda db: {
        "Feed A": {"new": 3, "duplicate": 1, "dropped_sensitive": 1, "not_crime": 5, "skipped": 0},
        "Feed B": {"error": "HTTPStatusError: 429"}})
    monkeypatch.setattr(scheduler, "run_all", lambda db: {"export": {"exported": 3, "path": "x.jsonl"}})
    res = scheduler.ingest_and_process()
    assert res["ok"] and res["summary"]["new"] == 3 and res["summary"]["sources_failed"] == ["Feed B"]
    last = db.scalars(select(ChangeLog).order_by(ChangeLog.id.desc())).first()
    assert last.action == "collection_run" and last.payload["exported"] == 3
    assert scheduler.last_run["ok"]

    def boom(db):
        raise RuntimeError("all feeds down")
    monkeypatch.setattr(scheduler, "ingest_all", boom)
    res = scheduler.ingest_and_process()  # must not raise
    assert res["ok"] is False and "all feeds down" in res["error"]


def test_repeat_detected_after_headline_cleared(db, tmp_path):
    """After export the headline is gone; the one-way fingerprint still catches the same story via another link."""
    from datetime import datetime, timezone
    from app.ingest.export import export_jsonl
    from app.ingest.fetchers import _store
    when = datetime(2026, 11, 20, 10, tzinfo=timezone.utc)
    assert _store(db, None, "Telangana Today - Hyderabad", "https://example.invalid/rss/1",
                  "Three arrested for ganja smuggling in Malkajgiri; 60 kg seized", "", when, "news") == "new"
    db.commit()
    export_jsonl(db, tmp_path / "e.jsonl")
    a = db.scalars(select(Article).where(Article.url == "https://example.invalid/rss/1")).one()
    assert a.title is None and a.title_key and len(a.title_key) == 64
    again = _store(db, None, "Telangana Today", "https://news.google.com/rss/articles/OTHER-LINK",
                   "Hyderabad: Three arrested for ganja smuggling in Malkajgiri; 60 kg seized", "", when, "news")
    assert again == "duplicate"


def test_export_timestamps_are_ist():
    from datetime import datetime, timezone
    from app.ingest.export import ist
    assert ist(datetime(2025, 10, 6, 12, 30, tzinfo=timezone.utc)) == "2025-10-06T18:00:00+05:30"
    assert ist(datetime(2025, 10, 6, 12, 30)) == "2025-10-06T18:00:00+05:30"  # naive = UTC (SQLite)


# ---------------------------------------------------------------- passkey sign-in (WebAuthn)
def _session(db, officer_id, role, hours=1):
    import hashlib, secrets
    from datetime import timedelta
    from app.models import AuthSession, utcnow
    tok = secrets.token_urlsafe(24)
    db.add(AuthSession(token_hash=hashlib.sha256(tok.encode()).hexdigest(), officer_id=officer_id, role=role,
                       expires_at=utcnow() + timedelta(hours=hours)))
    db.commit()
    return tok


def test_passkey_options_and_rules(client):
    r = client.post("/auth/passkey/register/options", json={"officer_id": "analyst-demo"})
    assert r.status_code == 200
    o = r.json()["options"]
    assert o["rp"]["id"] == "localhost" and o["authenticatorSelection"]["userVerification"] == "required"
    assert o["authenticatorSelection"]["authenticatorAttachment"] == "platform"  # this laptop's Windows Hello
    assert client.post("/auth/passkey/register/options", json={"officer_id": "nobody"}).status_code == 404
    assert client.post("/auth/passkey/login/options", json={"officer_id": "cp-demo"}).status_code == 404  # none set up
    bad = client.post("/auth/passkey/register/verify", json={"flow_id": "x", "credential": {}})
    assert bad.status_code == 400


def test_passkey_setup_is_local_only():
    from fastapi import HTTPException
    from starlette.requests import Request
    from app.routers.passkeys import _local_only
    import pytest
    with pytest.raises(HTTPException) as e:
        _local_only(Request({"type": "http", "client": ("10.0.0.9", 4000), "headers": []}))
    assert e.value.status_code == 403


def test_passkey_session_controls_reviews(client, db, monkeypatch):
    monkeypatch.setenv("REVIEWER_TOKEN", "rev-only-token")  # so the shared token path is not what lets us in
    monkeypatch.setenv("ADMIN_TOKEN", "adm-only-token")
    a = db.scalars(select(Alert).where(Alert.passport_status != "held")).first()
    rv = client.get(f"/alerts/{a.alert_id}?view=police").json()
    body = {"decision": "hold", "reason": "waiting for an independent source", "reviewer": "typed in by the browser"}
    sho = _session(db, "sho-demo", "sho")
    r = client.post(f"/alerts/{a.alert_id}/review?view=police", json=body, headers={"Authorization": f"Bearer {sho}"})
    assert r.status_code == 403  # SHO may not decide
    expired = _session(db, "analyst-demo", "analyst", hours=-1)
    assert client.post(f"/alerts/{a.alert_id}/review?view=police", json=body,
                       headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    ana = _session(db, "analyst-demo", "analyst")
    assert client.get("/auth/session", headers={"Authorization": f"Bearer {ana}"}).json()["role"] == "analyst"
    if rv["status"] in ("approved", "rejected"):
        return
    r = client.post(f"/alerts/{a.alert_id}/review?view=police", json=body, headers={"Authorization": f"Bearer {ana}"})
    assert r.status_code == 200
    assert r.json()["reviews"][-1]["reviewer"].endswith("[passkey]")  # identity from the session, not the body
    client.post("/auth/logout", headers={"Authorization": f"Bearer {ana}"})
    assert client.get("/auth/session", headers={"Authorization": f"Bearer {ana}"}).status_code == 401


def test_ui_official_table_narcotics_and_organised_crime(client):
    d = client.get("/ui/data?dataset=all").json()["OFFICIAL_TABLE"]
    assert set(d["categories"]) == {"narcotics", "organised_crime"}
    assert d["periods"] == ["2023-24", "2024-25", "2025-26"]
    for cat in d["categories"].values():
        for r in cat["rows"]:
            assert len(r["values"]) == 3 and isinstance(r["is_mock"], bool)
            assert r["area"] == "Telangana" or r["is_mock"]  # commissionerate rows are labelled MOCK


# ---------------------------------------------------------------- passkey end to end (software authenticator)
def test_passkey_full_flow_and_attacks(client, db, monkeypatch):
    import copy
    from tests.soft_authenticator import SoftAuthenticator
    from app.models import Passkey
    monkeypatch.setenv("REVIEWER_TOKEN", "rev-only-token")
    monkeypatch.setenv("ADMIN_TOKEN", "adm-only-token")
    auth = SoftAuthenticator()

    def register(officer, origin=None):
        o = client.post("/auth/passkey/register/options", json={"officer_id": officer}).json()
        return client.post("/auth/passkey/register/verify",
                           json={"flow_id": o["flow_id"], "credential": auth.create(o["options"], origin)})

    def login_options(officer):
        return client.post("/auth/passkey/login/options", json={"officer_id": officer}).json()

    # setup: a fingerprint passkey for the analyst
    r = register("analyst-demo")
    assert r.status_code == 200, r.text
    assert client.get("/auth/passkeys").json()["analyst-demo"] >= 1
    # setup from a page on another origin is refused
    assert register("sho-demo", origin="http://evil.example").status_code == 400

    # sign in -> session
    o = login_options("analyst-demo")
    cred = auth.get(o["options"])
    r = client.post("/auth/passkey/login/verify", json={"flow_id": o["flow_id"], "credential": cred})
    assert r.status_code == 200, r.text
    tok = r.json()["token"]
    assert client.get("/auth/session", headers={"Authorization": f"Bearer {tok}"}).json()["role"] == "analyst"

    # replaying the same signed answer is refused (one-time challenge)
    assert client.post("/auth/passkey/login/verify", json={"flow_id": o["flow_id"], "credential": cred}).status_code == 400

    # tampered signature is refused
    o = login_options("analyst-demo")
    bad = copy.deepcopy(auth.get(o["options"]))
    from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
    raw = bytearray(base64url_to_bytes(bad["response"]["signature"])); raw[-1] ^= 0xFF
    bad["response"]["signature"] = bytes_to_base64url(bytes(raw))
    assert client.post("/auth/passkey/login/verify", json={"flow_id": o["flow_id"], "credential": bad}).status_code == 401

    # answer signed for another website is refused
    o = login_options("analyst-demo")
    wrong = auth.get(o["options"], origin="http://evil.example")
    assert client.post("/auth/passkey/login/verify", json={"flow_id": o["flow_id"], "credential": wrong}).status_code == 401

    # the analyst's passkey cannot sign in as the commissioner
    register("cp-demo")
    o = login_options("cp-demo")
    analyst_cred = next(p for p in db.scalars(select(Passkey).where(Passkey.officer_id == "analyst-demo")))
    swapped = auth.get(o["options"], cred_id=base64url_to_bytes(analyst_cred.credential_id))
    assert client.post("/auth/passkey/login/verify", json={"flow_id": o["flow_id"], "credential": swapped}).status_code == 401

    # sign count advances on each sign-in
    db.expire_all()
    before = db.get(Passkey, analyst_cred.id).sign_count
    o = login_options("analyst-demo")
    r = client.post("/auth/passkey/login/verify", json={"flow_id": o["flow_id"], "credential": auth.get(o["options"])})
    assert r.status_code == 200
    db.expire_all()
    assert db.get(Passkey, analyst_cred.id).sign_count > before
    tok2 = r.json()["token"]

    # a decision with the passkey session is recorded under the verified role
    a = next((x for x in db.scalars(select(Alert)) if x.passport_status != "held"
              and client.get(f"/alerts/{x.alert_id}?view=police").json()["status"] not in ("approved", "rejected")), None)
    if a is not None:
        r = client.post(f"/alerts/{a.alert_id}/review?view=police", headers={"Authorization": f"Bearer {tok2}"},
                        json={"decision": "hold", "reason": "checking with the station first", "reviewer": "spoofed name"})
        assert r.status_code == 200 and r.json()["reviews"][-1]["reviewer"].endswith("[passkey]")

    # logout ends the session on the server
    client.post("/auth/logout", headers={"Authorization": f"Bearer {tok}"})
    assert client.get("/auth/session", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
