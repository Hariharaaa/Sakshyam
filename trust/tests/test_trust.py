"""Privacy, rumour, correction, dedup, break-the-alert and feed-failure tests. All fixtures here are MOCK data."""
import json
from types import SimpleNamespace

import anthropic
import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from sakshyam_trust import api, extract as ex
from sakshyam_trust.dedup import build_events
from sakshyam_trust.passport import poisson_sf, run_passport

NAMES_NOTE = {
    "id": "t1", "data_label": "MOCK", "publisher": "Cyberabad Police", "source_type": "official_press_note",
    "url": "mock://t1", "published_at": "2025-10-06T18:00:00+05:30", "title": "12 kg ganja seized near Madhapur",
    "text": "On 06-10-2025, officials of Madhapur Police Station seized 12 kg of ganja. The accused, Ravi Mallam (27) "
            "S/o Venkataiah and Kiran Edla (31), students of Sunrise Model College, were arrested under the NDPS Act."}


def note(**kw):
    return {**NAMES_NOTE, **kw}


class FakeClient:
    """Stands in for anthropic.Anthropic: returns a fixed Extraction, or raises."""
    def __init__(self, result=None, error=None):
        self.calls = 0
        self.messages = SimpleNamespace(parse=self._parse)
        self.result, self.error = result, error

    def _parse(self, **_):
        self.calls += 1
        if self.error:
            raise self.error
        return SimpleNamespace(stop_reason="end_turn", parsed_output=self.result)


def llm_output(**kw):
    base = ex.rule_extract(NAMES_NOTE).model_dump()
    return ex.Extraction(**{**base, **kw})


def report(rid, publisher="Cyberabad Police", source_type="official_press_note", day="2025-10-06",
           station="Madhapur PS", hedging=False, denial=False, kind="enforcement", attribution="police_statement"):
    return {"report_id": rid, "publisher": publisher, "source_type": source_type, "url": f"mock://{rid}",
            "published_at": f"{day}T18:00:00+05:30", "headline": "h", "summary": "s", "crime_type": "narcotics",
            "kind": kind, "incident_date": day, "location_text": station.replace(" PS", ""),
            "police_station_text": station, "district_or_commissionerate": "Cyberabad", "hedging": hedging,
            "denial": denial, "attribution": attribution, "data_label": "MOCK"}


def test_poisson_matches_worked_examples():
    assert abs(poisson_sf(7, 2) - 0.0045) < 0.0001   # doc: P(X>=7 | 2) ~ 0.45%
    assert abs(poisson_sf(5, 2) - 0.0527) < 0.0001   # doc: P(X>=5 | 2) ~ 5%


def test_privacy_sensitive_note_leaves_no_trace(tmp_path, monkeypatch):
    monkeypatch.setattr(ex, "CACHE", tmp_path)
    client = FakeClient(llm_output())
    # Keyword path: dropped before the model is ever called.
    assert ex.extract(note(text="A case under the POCSO Act was registered at Miyapur."), client) == \
        (None, "sensitive_category")
    assert client.calls == 0
    # Model path: no keyword, but the model flags it. Still dropped, and nothing is cached.
    flagged = FakeClient(llm_output(sensitive_category=True))
    assert ex.extract(note(text="Officials of Miyapur Police Station booked a case against a neighbour."),
                      flagged) == (None, "sensitive_category")
    assert list(tmp_path.iterdir()) == []


def test_privacy_names_and_institutions_removed(tmp_path, monkeypatch):
    monkeypatch.setattr(ex, "CACHE", tmp_path)
    leaky = FakeClient(llm_output(summary="Ravi Mallam and Kiran Edla of Sunrise Model College held with ganja"))
    for client in (None, leaky):
        r, why = ex.extract(note(), client, use_cache=False)
        blob = json.dumps(r)
        assert why == "ok"
        for leaked in ("Ravi", "Mallam", "Kiran", "Edla", "Venkataiah", "Sunrise Model College", "(27)"):
            assert leaked not in blob, leaked


def test_llm_failure_falls_back_to_rules(tmp_path, monkeypatch):
    monkeypatch.setattr(ex, "CACHE", tmp_path)
    down = FakeClient(error=anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com")))
    r, why = ex.extract(note(), down, use_cache=False)
    assert why == "ok" and r["extracted_by"] == "rules" and r["crime_type"] == "narcotics"
    assert down.calls == 2  # cheap model, then the larger one, then rules


def test_dedup_merges_and_counts_independent_origins():
    rs = [report("a"), report("b", publisher="EAGLE"), report("c", publisher="Wire copy"),
          report("d", day="2025-10-10")]  # same station but 4 days later: a different event
    vecs = [[1, 0, 0], [0.9, 0.43, 0], [0.9, 0.43, 0.01], [1, 0, 0]]  # c is a near-identical copy of b
    events = build_events(rs, vecs)
    assert len(events) == 2
    merged = next(e for e in events if e["report_count"] == 3)
    assert merged["independent_origins"] == 2  # a + (b, c syndicated)
    assert merged["evidence_label"] == "Officially confirmed"


def test_rumour_is_unverified_and_never_counts():
    rumour = report("r", publisher="Mock Daily News", source_type="news", hedging=True,
                    attribution="social_media", kind="incident")
    [event] = build_events([rumour], [[1, 0]])
    assert event["evidence_label"] == "Unverified"
    p = run_passport({"alert_id": "x", "area": "Cyberabad", "crime_type": "narcotics", "week_start": "2025-10-06",
                      "baseline": 0.5}, [event], {"usual_weekly_records": 1.0})
    assert p["observed"] == 0 and p["passport_status"] == "held"


def test_official_denial_debunks_and_holds():
    denial = report("d", denial=True, kind="incident")
    [event] = build_events([denial], [[1, 0]])
    assert event["evidence_label"] == "Debunked"
    seizures = build_events([report(f"s{i}", station=f"Unit{i} PS", publisher=["Cyberabad Police", "EAGLE"][i % 2])
                             for i in range(6)], [[1, 0, i] for i in range(6)])
    p = run_passport({"alert_id": "x", "area": "Cyberabad", "crime_type": "narcotics", "week_start": "2025-10-06",
                      "baseline": 1.0}, seizures + [event], {"usual_weekly_records": 1.0})
    status = {c["check"]: c["status"] for c in p["checks"]}
    assert status["freshness_and_corrections"] == "fail" and p["passport_status"] == "held"
    assert status["break_the_alert"] == "pass" and status["origin"] == "pass"


def test_break_the_alert_doc_example():
    # Doc: 7 events at baseline 2; one outlet alone reported 2 of them -> 5 remain, p ~ 5% -> held.
    rs = [report(f"e{i}", station=f"Unit{i} PS", source_type="news", attribution="unspecified",
                 publisher="Outlet A" if i < 2 else f"Outlet {i}") for i in range(7)]
    events = build_events(rs, [[1, 0, i] for i in range(7)])
    p = run_passport({"alert_id": "x", "area": "Cyberabad", "crime_type": "narcotics", "week_start": "2025-10-06",
                      "baseline": 2.0}, events, {"usual_weekly_records": 7.0})
    check = next(c for c in p["checks"] if c["check"] == "break_the_alert")
    assert check["status"] == "fail" and "Outlet A" in check["detail"] and "p=0.0527" in check["detail"]


def test_sensitive_category_never_alerts():
    p = run_passport({"alert_id": "x", "area": "Cyberabad", "crime_type": "pocso", "week_start": "2025-10-06",
                      "baseline": 1.0}, [], {})
    assert p["passport_status"] == "held"


def test_api_router_runs_passport():
    app = FastAPI()
    app.include_router(api.router)
    events = build_events([report("a")], [[1, 0]])
    r = TestClient(app).post("/trust/passport", json={
        "alert": {"alert_id": "x", "area": "Cyberabad", "crime_type": "narcotics", "week_start": "2025-10-06",
                  "baseline": 1.0}, "events": events, "history": {"usual_weekly_records": 1.0}})
    assert r.status_code == 200 and r.json()["passport_status"] in {"held", "needs_review"}


def headline(title, **kw):
    return {"id": "h1", "publisher": "Times of India", "source_type": "news", "url": "mock://h1",
            "published_at": "2017-07-25T00:00:00+05:30", "title": title, "text": "", "area_hint": "Hyderabad",
            "data_label": "MOCK", **kw}


def test_headline_never_stored_even_with_uncued_names(tmp_path, monkeypatch):
    monkeypatch.setattr(ex, "CACHE", tmp_path)
    r, why = ex.extract(headline("Drug case: Actor Kiran Mallam quizzed by SIT"), use_cache=False)
    assert why == "ok" and r["headline"] is None
    assert "Kiran" not in json.dumps(r) and "Mallam" not in json.dumps(r)
    assert r["district_or_commissionerate"] == "Hyderabad" and r["kind"] == "enforcement"


def test_out_of_state_headline_dropped_unless_telangana_named(tmp_path, monkeypatch):
    monkeypatch.setattr(ex, "CACHE", tmp_path)
    assert ex.extract(headline("Vizag cops nab 4 in ganja smuggling"), use_cache=False) == \
        (None, "outside_coverage_area")
    r, why = ex.extract(headline("Mumbai drug circuit high on Telangana cannabis crop"), use_cache=False)
    assert why == "ok"


def test_keywords_match_whole_word_starts_only():
    from sakshyam_trust.privacy import has_any, is_sensitive
    assert has_any("police raids in madhapur", ["raid"]) and not has_any("residents afraid", ["raid"])
    assert not is_sensitive("Grape farmers protest") and is_sensitive("POCSO case registered")
    r = ex.rule_extract(note(text="Officials of Cyberabad seized 2 kg of ganja near Madhapur on 06-10-2025."))
    assert r.crime_type == "narcotics"
    assert ex.rule_extract(note(title="Bike theft in Cyberabad", text="A bike was stolen.")).crime_type == \
        "theft_burglary"


def test_identical_wording_keeps_each_notes_own_id(tmp_path, monkeypatch):
    monkeypatch.setattr(ex, "CACHE", tmp_path)
    first = headline("Two arrested; ganja seized", id="a", published_at="2021-09-23T00:00:00+05:30")
    again = headline("Two arrested; ganja seized", id="b", published_at="2022-02-06T00:00:00+05:30")
    same_day = headline("Two arrested; ganja seized", id="c", published_at="2021-09-23T00:00:00+05:30")
    ids = [(r["report_id"], r["published_at"][:10]) for r in (ex.extract(n)[0] for n in (first, again, same_day))]
    assert ids == [("a", "2021-09-23"), ("b", "2022-02-06"), ("c", "2021-09-23")]


def test_llm_denial_note_is_kept_and_area_filled(tmp_path, monkeypatch):
    # Found in the one live Haiku run (29 Nov): it marked the official denial "not a crime event" and left the area
    # empty, so the note was dropped and the rumour could never be debunked.
    monkeypatch.setattr(ex, "CACHE", tmp_path)
    denial = note(id="d1", publisher="Hyderabad City Police", title="Police deny viral drug-sale claim near Banjara Hills",
                  text="Police clarified that a viral video claiming drug sale near Banjara Hills is fake news.")
    client = FakeClient(llm_output(is_crime_event=False, denial=True, district_or_commissionerate=None,
                                   location_text="near Banjara Hills", police_station_text=None))
    r, why = ex.extract(denial, client, use_cache=False)
    assert why == "ok" and r["denial"] and r["district_or_commissionerate"] == "Hyderabad"
    assert client.calls == 1  # passes validation, so no escalation


def test_place_names_match_across_wordings():
    from sakshyam_trust.dedup import same_place
    a, b, c = report("a", station="Begumpet PS"), report("b", station="Begumpet Police Station"), report("c")
    assert same_place(a, b) and not same_place(a, c)
    assert same_place({"location_text": "near Charminar, Hyderabad"}, {"location_text": "Charminar"})


def test_one_outlet_under_two_names_is_one_origin():
    # Found in the first real export (29 Nov): "Siasat" and "siasat.com" would have counted as two sources.
    from sakshyam_trust.dedup import outlet_key
    assert outlet_key("siasat.com") == outlet_key("Siasat") == outlet_key("www.siasat.com")
    assert outlet_key("timesofindia.indiatimes.com") == outlet_key("Times of India")
    assert outlet_key("thehindubusinessline.com") != outlet_key("The Hindu")
    rs = [report("a", publisher="Siasat", source_type="news", attribution="unspecified"),
          report("b", publisher="siasat.com", source_type="news", attribution="unspecified")]
    [event] = build_events(rs, [[1, 0], [0.9, 0.43]])  # same event, but not near-identical copies (< 0.95)
    assert event["independent_origins"] == 1 and event["origin_publishers"] == ["Siasat"]
    assert event["evidence_label"] != "Corroborated"
