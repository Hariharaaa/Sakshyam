"""Upsert batch results into Supabase over its REST API (needs SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY)."""
import json
import os

import httpx

REPORT_COLS = ["report_id", "publisher", "source_type", "url", "published_at", "headline", "is_crime_event",
               "crime_type", "kind", "summary", "incident_date", "location_text", "police_station_text",
               "district_or_commissionerate", "quantity", "attribution", "hedging", "denial", "method",
               "extracted_by", "validation_flags", "data_label"]
EVENT_COLS = ["event_id", "crime_type", "kind", "summary", "incident_date", "location_name", "police_station",
              "commissionerate", "lat", "lng", "geo_precision", "h3_cell", "evidence_label",
              "independent_origins", "origin_publishers", "report_count", "kind_mix", "trust_reasons",
              "has_denial", "latest_published_at", "sources", "data_label"]
ALERT_COLS = ["alert_id", "area", "crime_type", "week_start", "observed", "baseline", "p_value", "event_ids",
              "passport_status", "flags", "checks", "history", "as_of", "data_label"]


def upsert(table: str, rows: list[dict]) -> None:
    if not rows:
        return
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    for i in range(0, len(rows), 100):  # one 3 MB request (349 rows with embeddings) returned a 500
        r = httpx.post(f"{os.environ['SUPABASE_URL']}/rest/v1/{table}", json=rows[i:i + 100], timeout=60, headers={
            "apikey": key, "Authorization": f"Bearer {key}",
            "Prefer": "resolution=merge-duplicates,return=minimal"})
        r.raise_for_status()


def rows(reports: list[dict], vecs: list[list[float]], events: list[dict], alerts: list[dict]
         ) -> list[tuple[str, list[dict]]]:
    """Table rows in insert order (parents before event_sources)."""
    return [
        ("reports", [{**{c: r.get(c) for c in REPORT_COLS}, "embedding": json.dumps(v)}
                     for r, v in zip(reports, vecs)]),
        ("events", [{c: e.get(c) for c in EVENT_COLS} for e in events]),
        ("event_sources", [{"event_id": e["event_id"], "report_id": rid} for e in events for rid in e["report_ids"]]),
        ("alerts", [{c: a.get(c) for c in ALERT_COLS} for a in alerts]),
    ]


def save(reports: list[dict], vecs: list[list[float]], events: list[dict], alerts: list[dict]) -> None:
    for table, data in rows(reports, vecs, events, alerts):
        upsert(table, data)
