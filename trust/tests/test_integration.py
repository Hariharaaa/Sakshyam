"""Tests for how Guru's parts are connected into the pipeline. All fixtures here are MOCK / made up."""
import datetime as dt
import sys
from pathlib import Path

import pytest

from sakshyam_trust import cli, guru
from sakshyam_trust.dedup import build_events
from sakshyam_trust.passport import _without_news_outlet, run_passport

START = dt.date(2025, 1, 6)  # a Monday


def week(i):
    return START + dt.timedelta(weeks=i)


def event(i, day, publisher="Cyberabad Police", source_type="official_press_note", origins=2, **kw):
    return {"event_id": f"e{day}_{i}", "crime_type": "narcotics", "kind": "enforcement", "commissionerate": "Cyberabad",
            "incident_date": day.isoformat(), "latest_published_at": f"{day}T18:00:00+05:30",
            "police_station": f"Unit{i} PS", "evidence_label": "Reported", "has_denial": False,
            "report_count": 1, "independent_origins": origins, "origin_publishers": [publisher, "EAGLE"][:origins],
            "sources": [{"outlet": publisher, "source_type": source_type, "published_at": day.isoformat()}],
            "data_label": "MOCK", **kw}


def history(counts):
    return [event(i, week(n)) for n, c in enumerate(counts) for i in range(c)]


def test_replay_uses_gurus_detector_with_config_values():
    counts = [1, 2, 1, 2, 1, 9]
    [alert] = cli.replay(history(counts))
    expected = guru.load("surge").detect(counts, cli._surge_settings())[-1]
    assert alert["week_start"] == week(5).isoformat() and alert["observed"] == 9
    assert alert["baseline"] == round(expected["expected"], 3)
    assert cli._surge_settings()["min_history_weeks"] == cli.DET["min_history_weeks"]


def test_later_weeks_never_change_an_earlier_alert():
    first = cli.replay(history([1, 2, 1, 2, 1, 9]))
    assert cli.replay(history([1, 2, 1, 2, 1, 9, 2, 14]))[: len(first)] == first


def test_failed_collection_week_is_no_data_not_zero():
    counts = {"Cyberabad": {week(5): None}}
    assert cli.replay(history([1, 2, 1, 2, 1, 9]), counts) == []


def test_slow_rise_is_a_prompt_and_never_an_alert():
    watch = []
    alerts = cli.replay(history([2] * 12 + [4, 4, 5, 5]), None, watch)
    assert watch and not {w["week_start"] for w in watch} & {a["week_start"] for a in alerts}
    assert all("not an alert" in w["note"] for w in watch)


def test_article_counts_reach_the_coverage_check():
    events = history([1, 2, 1, 2, 1, 2, 1, 2, 1, 9])
    detail = lambda alerts: next(c for c in alerts[-1]["checks"] if c["check"] == "coverage")
    assert "no weekly article counts supplied" in detail(cli.replay(events))["detail"]
    low = {"Cyberabad": {week(n): 1 for n in range(10)}}
    got = detail(cli.replay(events, low))
    assert got["status"] == "flag" and "low data, not safe" in got["detail"]
    fine = detail(cli.replay(events, {"Cyberabad": {week(n): 20 for n in range(10)}}))
    assert fine["status"] == "pass" and "not unusually low" in fine["detail"]


def test_coverage_file_blank_means_failed_and_bad_date_stops(tmp_path):
    path = tmp_path / "c.csv"
    path.write_text("area,week_start,articles\nCyberabad,2025-01-06,12\nCyberabad,2025-01-13,\n")
    assert cli.read_coverage(str(path))["Cyberabad"] == {week(0): 12, week(1): None}
    path.write_text("area,week_start,articles\nCyberabad,2025-01-07,12\n")
    with pytest.raises(ValueError):
        cli.read_coverage(str(path))


def news(i, *outlets, origins=1, official=False):
    sources = [{"outlet": o, "source_type": "news"} for o in outlets]
    if official:
        sources.append({"outlet": "Police", "source_type": "official_press_note"})
    return {"event_id": str(i), "independent_origins": origins, "sources": sources}


def test_copied_news_story_does_not_survive_removing_one_outlet():
    copied = [news(i, "Outlet A", "Outlet B", origins=1) for i in range(3)]
    independent = [news(i, "Outlet A", "Outlet B", origins=2) for i in range(3)]
    assert _without_news_outlet(copied, "Outlet A") == 0
    assert _without_news_outlet(independent, "Outlet A") == 3


def test_official_source_keeps_an_event_when_a_news_copy_is_removed():
    assert _without_news_outlet([news(1, "Outlet A", official=True)], "Outlet A") == 1


def test_official_only_alerts_have_no_news_trial():
    p = run_passport({"alert_id": "x", "area": "Cyberabad", "crime_type": "narcotics",
                      "week_start": week(0).isoformat(), "baseline": 1.0}, history([8]), {"usual_weekly_records": 2.0})
    detail = next(c for c in p["checks"] if c["check"] == "break_the_alert")["detail"]
    assert "news outlet" not in detail and "biggest police unit" in detail


def test_map_points_add_facts_without_changing_the_area():
    reports = [{"report_id": "a", "location_text": "Hanamkonda", "police_station_text": "Subedari PS",
                "district_or_commissionerate": "Cyberabad"},
               {"report_id": "b", "location_text": "Hyderabad", "police_station_text": None,
                "district_or_commissionerate": "Hyderabad"}]
    cli.add_map_points(reports)
    assert [r["district_or_commissionerate"] for r in reports] == ["Cyberabad", "Hyderabad"]
    assert reports[0]["lat"] is not None and reports[1]["lat"] is None
    assert reports[1]["police_area"] == "Unclear"  # the word Hyderabad does not settle the police area


def test_events_carry_police_area_only_when_reports_agree():
    base = {"publisher": "P", "source_type": "official_press_note", "published_at": "2025-01-06T10:00:00+05:30",
            "summary": "s", "crime_type": "narcotics", "kind": "enforcement", "incident_date": "2025-01-06",
            "location_text": "Madhapur", "police_station_text": "Madhapur PS", "hedging": False, "denial": False,
            "attribution": "police_statement", "district_or_commissionerate": "Cyberabad", "data_label": "MOCK"}
    pair = lambda a, b: build_events([{**base, "report_id": "1", "police_area": a},
                                      {**base, "report_id": "2", "police_area": b}], [[1, 0], [1, 0]])[0]
    assert pair("Cyberabad", "Unclear")["police_area"] == "Cyberabad"
    assert pair("Cyberabad", "Hyderabad")["police_area"] == "Unclear"
    assert "police_area" not in build_events([{**base, "report_id": "1"}], [[1, 0]])[0]


def test_unsupported_police_area_is_flagged_but_never_holds():
    events = [{**e, "police_area": "Unclear"} for e in history([1, 2, 1, 2, 1, 9])]
    [alert] = cli.replay(events)
    check = next(c for c in alert["checks"] if c["check"] == "police_area")
    assert check["status"] == "flag" and "0 of 9" in check["detail"] and "police_area" in alert["flags"]
    [plain] = cli.replay(history([1, 2, 1, 2, 1, 9]))
    assert alert["passport_status"] == plain["passport_status"]


def test_missing_analytics_folder_stops_the_run(monkeypatch, tmp_path):
    monkeypatch.setenv("SAKSHYAM_ANALYTICS", str(tmp_path))
    with pytest.raises(SystemExit):
        guru.load("surge")


def test_api_does_not_need_the_analytics_folder():
    source = (Path(cli.__file__).parent / "passport.py").read_text() + (Path(cli.__file__).parent / "api.py").read_text()
    assert "guru" not in source.lower().replace("guru's", "")
    assert "sakshyam_trust.passport" in sys.modules
