"""Pre-judging smoke test: checks every link of the running system and prints PASS / WARN / FAIL.

    backend\\.venv\\Scripts\\python backend\\scripts\\smoke_test.py
    backend\\.venv\\Scripts\\python backend\\scripts\\smoke_test.py --api http://192.168.1.20:8000 --console http://192.168.1.20:3000

Read-only: it never records a review or changes data. Exit code 0 = no FAIL.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from dotenv import dotenv_values

ENV = dotenv_values(Path(__file__).resolve().parent.parent / ".env")
results: list[tuple[str, str, str]] = []


def check(name: str, ok: bool, detail: str = "", warn: bool = False) -> None:
    results.append(("PASS" if ok else ("WARN" if warn else "FAIL"), name, detail))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--console", default="http://localhost:3000")
    a = ap.parse_args()
    admin = {"X-Admin-Token": ENV.get("ADMIN_TOKEN", "")}
    c = httpx.Client(base_url=a.api, timeout=30)

    try:
        h = c.get("/").json()
    except Exception as e:
        print(f"FAIL  backend not reachable at {a.api}: {e}")
        return 1
    check("backend up", h.get("status") == "ok", f"trust_mode={h.get('trust_mode')} store={h.get('backend_store')}")
    check("trust Passport package mounted", bool(h.get("trust_passport_api")), "POST /trust/passport", warn=True)
    check("automatic collection on", bool(h.get("ingest_scheduler")), "INGEST_ENABLED", warn=True)

    ts = c.get("/admin/trust/status", headers=admin)
    if ts.status_code == 200:
        t = ts.json()
        counts = t.get("counts") or {}
        local = t.get("trust_mode") != "mirror"
        check("mirror of teammate's Supabase", t.get("last_error") is None and counts.get("events", 0) > 0,
              "off (local mode: offline MOCK demo)" if local else
              f"{counts.get('events', 0)} events, {counts.get('alerts', 0)} alerts, error={t.get('last_error')}", warn=local)
    else:
        check("mirror of teammate's Supabase", False, f"/admin/trust/status -> HTTP {ts.status_code} (admin token?)")

    st = c.get("/admin/store/status", headers=admin)
    if st.status_code == 200:
        s = st.json()
        check("durable copy in Supabase", s.get("enabled") and s.get("last_error") is None,
              f"last pull {s.get('last_pull_at')}, last push {s.get('last_push_at')}, error={s.get('last_error')}",
              warn=not s.get("enabled"))

    lr = c.get("/admin/last_run", headers=admin).json()
    if lr.get("started_at"):
        age = datetime.now(timezone.utc) - datetime.fromisoformat(lr["started_at"])
        sm = lr.get("summary") or {}
        check("last collection run", lr.get("ok") and age < timedelta(minutes=35),
              f"{int(age.total_seconds() // 60)} min ago, {sm.get('new')} new, failed sources: {sm.get('sources_failed')}",
              warn=True)
    else:
        check("last collection run", False, "no run yet since the backend started", warn=True)

    d = c.get("/ui/data").json()
    check("console data (/ui/data)", len(d.get("EVENTS", [])) > 0 and "ALERTS" in d,
          f"dataset {d['meta']['dataset']}: {len(d['EVENTS'])} events, {len(d['ALERTS'])} alerts, labels {d['meta']['data_labels']}")
    check("every event carries a data label", all(e.get("data_label") for e in d["EVENTS"]))
    check("map coordinates for every event", all(e.get("lat") is not None for e in d["EVENTS"]),
          f"skipped: {d['meta'].get('skipped')}")

    p = d.get("PROTECTED") or {}
    vals = [(v, hid) for cat in p.get("categories", {}).values() for r in cat["rows"] for v, hid in zip(r["values"], r["hidden"])]
    leaked = [v for v, hid in vals if (hid and v is not None) or (v is not None and v < p.get("threshold", 0))]
    check("protected view: small counts withheld by server", not leaked and bool(vals),
          f"threshold {p.get('threshold')}, {sum(1 for _, hid in vals if hid)} withheld")

    pub = c.get("/events?view=public").json()["events"]
    check("public view is coarse", all("police_station" not in e and e.get("geo_precision") == "area" for e in pub))
    pa = c.get("/alerts?view=public").json()["alerts"]
    check("public sees approved alerts only", all(x["status"] == "approved" for x in pa), f"{len(pa)} public alerts")
    check("review queue is police-only", c.get("/alerts/review-queue?view=public").status_code == 403)
    check("admin endpoints need the token", httpx.post(f"{a.api}/admin/export", timeout=10).status_code in (401, 403))

    v = c.get("/changelog/verify").json()
    check("change log hash chain intact", bool(v.get("valid")), f"{v.get('records')} records")

    try:
        r = httpx.get(a.console + "/login", timeout=20)
        check("console reachable", r.status_code == 200, a.console)
    except Exception as e:
        check("console reachable", False, f"{a.console}: {type(e).__name__}", warn=True)

    width = max(len(n) for _, n, _ in results)
    for s, n, det in results:
        print(f"{s:4}  {n:<{width}}  {det}")
    fails = sum(1 for s, *_ in results if s == "FAIL")
    warns = sum(1 for s, *_ in results if s == "WARN")
    print(f"\n{len(results) - fails - warns} passed, {warns} warnings, {fails} failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
