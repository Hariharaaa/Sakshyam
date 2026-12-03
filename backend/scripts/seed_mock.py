"""Seed CLEARLY LABELLED MOCK data for the demo and for the frontend to build against.

Every article, event, alert and official figure created here is labelled MOCK, with MOCK outlet names.

On Supabase (TRUST_OWNS_TABLES=true) only the backend's own tables are seeded (official figures, followed
zones, areas); reports/events/alerts there belong to the trust pipeline and are never touched.
Articles go through the REAL pipeline (rule-based extractor, merge, detection, Passport), so the
scenarios below are produced by the system, not hard-coded:

  1. Gachibowli PS  - narcotics surge, 6 events, includes one story syndicated 3x (PTI) + 1 independent
                      outlet + 1 police press note -> 1 event, 3 independent origins.  -> pending_review
  2. Hanamkonda PS  - surge that rests on ONE outlet -> fails break-the-alert          -> held
  3. Charminar PS   - every event is a "special drive" seizure -> crackdown flag       -> pending_review (flagged)
  4. A rumour (hedged, single source) -> Unverified, never counts toward an alert
  5. A police denial -> Debunked
  6. A sensitive-category article -> dropped at ingest, leaves no trace

Usage (from backend/):  .venv/Scripts/python -m scripts.seed_mock --reset
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete  # noqa: E402

from app import changelog  # noqa: E402
from app.areas import load_areas  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import SessionLocal, drop_backend_tables, init_db  # noqa: E402
from app.ingest.fetchers import _store  # noqa: E402
from app.models import (Alert, Area, Article, ChangeLog, Event, EventSource, OfficialStat, Report,  # noqa: E402
                        Review, Source, WatchZone)
from app.pipeline import runner  # noqa: E402
from app.pipeline.detect import week_start  # noqa: E402

HERALD, DESK, TIMES, WWEEKLY = "MOCK Hyderabad Herald", "MOCK Deccan Desk", "MOCK Cyberabad Times", "MOCK Warangal Weekly"
PRESS = "MOCK Cyberabad Police Press Note"
CITY_OUTLETS = [HERALD, DESK, TIMES]

STATIONS = {  # locality used in text -> commissionerate (for background density)
    "Gachibowli": "Cyberabad", "Madhapur": "Cyberabad", "Kukatpally": "Cyberabad", "Miyapur": "Cyberabad",
    "Banjara Hills": "Hyderabad", "Begumpet": "Hyderabad", "Charminar": "Hyderabad", "Secunderabad": "Hyderabad",
    "Hanamkonda": "Warangal", "Kazipet": "Warangal", "Warangal": "Warangal",
}


def _art(db, n: int, outlet: str, title: str, text: str, day: date, source_type: str = "news") -> str:
    url = f"https://mock.sakshyam.local/{n:04d}"  # made-up URLs, clearly not real outlets
    res = _store(db, None, outlet, url, f"[MOCK] {title}", text, datetime.combine(day, datetime.min.time(),
                 tzinfo=timezone.utc).replace(hour=10), source_type)
    if res == "new":
        db.flush()
        a = db.query(Article).filter(Article.url == url).one()
        a.data_label = "MOCK"
    return res


def seed(reset: bool = True, today: date | None = None) -> dict:
    today = today or date.today()
    if reset:
        drop_backend_tables(include_trust=settings.trust_mode != "direct")
    init_db()
    db = SessionLocal()
    if settings.trust_owns_tables:
        return _seed_backend_tables(db, today, trust_mode=True)
    rng = random.Random(42)
    n = 0

    def add(outlet, title, text, day, st="news"):
        nonlocal n
        n += 1
        return _art(db, n, outlet, title, text, day, st)

    wk = week_start(today)
    days_in_week = (today - wk).days

    def this_week(offset: int) -> date:
        return wk + timedelta(days=min(offset, days_in_week))

    # ---------------- background: 8 weeks of ordinary activity
    for w in range(8, 0, -1):
        base = wk - timedelta(weeks=w)
        for loc, comm in STATIONS.items():
            p = 0.25 if comm == "Warangal" else 0.6
            if rng.random() > p:
                continue
            day = base + timedelta(days=rng.randint(0, 6))
            outlets = rng.sample(CITY_OUTLETS if comm != "Warangal" else [WWEEKLY, DESK], k=1 if comm == "Warangal" else 2)
            if rng.random() < 0.5:
                q = rng.choice([2, 3, 4, 5, 7, 9, 11, 14])
                title, text = f"{q} kg ganja seized near {loc}", f"Police seized {q} kg ganja near {loc} and arrested two peddlers, police said."
            else:
                topic = rng.choice(["ganja", "drugs", "hashish"])
                title, text = f"Residents report {topic} peddling near {loc}", f"Residents of {loc} complained about {topic} peddling in the area."
            for o in outlets:
                add(o, title, text, day)

    # ---------------- 1. Gachibowli surge (this week)
    wire = "(PTI) Cyberabad police seized 20 kg ganja near Gachibowli on Monday and arrested two men, police said."
    for o in CITY_OUTLETS:
        add(o, "20 kg ganja seized near Gachibowli", wire, this_week(0))                  # 3 wire copies = 1 origin
    add("The Hindu (MOCK copy)", "20 kg ganja seized near Gachibowli",
        "Police seized 20 kg ganja near Gachibowli; two arrested, police said.", this_week(0))  # independent
    add(PRESS, "20 kg ganja seized near Gachibowli", "Press note: 20 kg ganja seized near Gachibowli. Two persons arrested.",
        this_week(0), "official_press_note")                                              # official
    add(HERALD, "15 g MDMA seized near Kondapur", "Police seized 15 g MDMA near Kondapur, police said.", this_week(1))
    add(TIMES, "15 g MDMA seized near Kondapur", "Police seized 15 g MDMA near Kondapur.", this_week(1))
    add(DESK, "Residents report ganja peddling near Gachibowli", "Residents of Gachibowli complained about ganja peddling near hostels.", this_week(2))
    add(HERALD, "Drugs sold openly in Kondapur lanes, say residents", "Residents say drugs are sold openly in Kondapur lanes at night.", this_week(3))
    add(TIMES, "Drugs sold openly in Kondapur lanes, say residents", "Residents say drugs are sold in Kondapur lanes.", this_week(3))
    add(TIMES, "8 kg ganja seized near Gachibowli", "Police seized 8 kg ganja near Gachibowli, police said.", this_week(4))
    add(DESK, "8 kg ganja seized near Gachibowli", "Police seized 8 kg ganja near Gachibowli.", this_week(4))
    add(DESK, "Hashish oil sale reported near Gachibowli", "Residents of Gachibowli reported hashish oil sale near a bus stop.", this_week(5))

    # ---------------- 2. Hanamkonda: surge resting on ONE outlet -> break-the-alert fails
    for i, q in enumerate([3, 12, 6]):
        add(WWEEKLY, f"{q} kg ganja seized near Hanamkonda", f"Police seized {q} kg ganja near Hanamkonda, police said.", this_week(i))
    add(WWEEKLY, "Residents report ganja peddling near Hanamkonda", "Residents of Hanamkonda complained of ganja peddling.", this_week(3))
    add(WWEEKLY, "Drugs sale complaint near Hanamkonda", "Residents of Hanamkonda complained about drugs sale.", this_week(5))
    add(DESK, "Drugs sale complaint near Hanamkonda", "Residents of Hanamkonda complained about drugs sale.", this_week(5))

    # ---------------- 3. Charminar: crackdown pattern (all enforcement, "special drive")
    for i, q in enumerate([4, 9, 13, 6, 18]):
        t = f"{q} kg ganja seized in special drive near Charminar"
        x = f"In a special drive, police seized {q} kg ganja near Charminar, police said."
        add(HERALD, t, x, this_week(i))
        add(DESK, t, x, this_week(i))

    # ---------------- 4. rumour, 5. denial, 6. sensitive (dropped at ingest)
    add(TIMES, "Viral video claims ganja sold near Madhapur", "A viral video allegedly shows ganja being sold near Madhapur; unconfirmed.", this_week(2))
    add(HERALD, "Police deny drugs racket claim near Begumpet", "Police denied a viral claim of a drugs racket near Begumpet, calling it fake news.", this_week(3))
    sensitive_result = add(DESK, "POCSO case registered in city", "A POCSO case was registered after a complaint.", this_week(1))
    db.commit()

    # ---------------- run the real pipeline (rules only, no LLM calls for mock data)
    llm_was = settings.llm_enabled
    settings.llm_enabled = False
    try:
        extract_stats = runner.process_articles(db, limit=5000)
        merge_stats = runner.merge_reports(db)
        detect_stats = runner.run_detection(db, "narcotics", as_of=today, actor="seed_mock")
    finally:
        settings.llm_enabled = llm_was

    _seed_backend_tables(db, today)
    db.close()
    return {"articles_written": n, "sensitive_article": sensitive_result, "extract": extract_stats,
            "merge": merge_stats, "detect": detect_stats}


def _seed_backend_tables(db, today, trust_mode: bool = False):
    wk = week_start(today)
    n = 0
    # ---------------- official figures
    db.add_all([
        # From news reports of the Telangana three-year crime review (newkerala / Siasat / Telangana Today, 28 Aug 2026).
        # Period boundaries of "2023-24" and "2025-26" still to be confirmed against the official release.
        OfficialStat(crime_type="narcotics", area="Telangana", period_start=date(2023, 4, 1), period_end=date(2024, 3, 31),
                     count=2026, source_name="Telangana three-year crime review (as reported by NewKerala)",
                     source_url="https://www.newkerala.com/news/a/crime-rate-telangana-up-715-pc-narcotics-cases-886.htm",
                     verified=False, notes="Figure from news coverage; confirm period and value with the official review."),
        OfficialStat(crime_type="narcotics", area="Telangana", period_start=date(2025, 4, 1), period_end=date(2026, 3, 31),
                     count=2960, source_name="Telangana three-year crime review (as reported by NewKerala)",
                     source_url="https://www.newkerala.com/news/a/crime-rate-telangana-up-715-pc-narcotics-cases-886.htm",
                     verified=False, notes="Figure from news coverage; confirm period and value with the official review."),
    ])
    db.add(OfficialStat(crime_type="narcotics", area="Cyberabad", period_start=date(2025, 1, 1), period_end=date(2025, 12, 31),
                        count=575, source_name="Cyberabad Police annual report 2025 (as summarised in SAKSHYAM_CONTEXT.md)",
                        verified=False, notes="NDPS cases; change +36.6% on 2024. Confirm against the official report."))
    q_start = wk - timedelta(weeks=8)
    for comm, cnt in {"Hyderabad": 61, "Cyberabad": 74, "Warangal": 23}.items():
        db.add(OfficialStat(crime_type="narcotics", area=comm, period_start=q_start, period_end=today, count=cnt,
                            source_name="MADE-UP figure for demo", is_mock=True, verified=False,
                            notes="Made-up figure. Replace with verified official data."))
    add_protected_mock(db)
    add_official_fy(db)
    db.add(WatchZone(name="Gachibowli (demo)", area="Gachibowli PS", crime_types=["narcotics"], view="public"))
    db.add(WatchZone(name="Hanamkonda (demo)", area="Hanamkonda PS", crime_types=["narcotics"], view="police"))
    load_areas(db)
    changelog.append(db, "seed_mock", "seed", "system", "mock", {"note": "MOCK backend tables seeded", "trust_mode": trust_mode})
    db.commit()
    if trust_mode:
        db.close()
        return {"trust_mode": True, "seeded": ["official_stats", "watch_zones", "areas"],
                "note": "reports/events/alerts belong to the trust pipeline"}


# Protected categories: aggregate-only, MADE-UP, three financial years per commissionerate. Includes small
# counts (Warangal) so the server-side suppression is visible on screen.
PROTECTED_MOCK = {
    "pocso": {"Hyderabad": [212, 236, 251], "Cyberabad": [188, 205, 231], "Warangal": [41, 3, 47]},
    "domestic_violence": {"Hyderabad": [640, 702, 688], "Cyberabad": [590, 611, 655], "Warangal": [122, 131, 4]},
}
FYS = [(date(2023, 4, 1), date(2024, 3, 31)), (date(2024, 4, 1), date(2025, 3, 31)), (date(2025, 4, 1), date(2026, 3, 31))]


def add_protected_mock(db):
    for cat, areas in PROTECTED_MOCK.items():
        for comm, counts in areas.items():
            for (start, end), cnt in zip(FYS, counts):
                db.add(OfficialStat(crime_type=cat, area=comm, period_start=start, period_end=end, count=cnt,
                                    source_name="MADE-UP figure for demo", is_mock=True, verified=False,
                                    notes="Made-up aggregate. Replace with verified official totals."))



# Official yearly figures shown on the "Official figures" screen (narcotics + organised crime).
NEWKERALA = "https://www.newkerala.com/news/a/crime-rate-telangana-up-715-pc-narcotics-cases-886.htm"
REAL_STATE_FY = {  # Telangana three-year crime review, as reported (pending verification of periods)
    "organised_crime": {0: 25, 2: 451},
}
MOCK_FY = {
    "narcotics": {"Hyderabad": [612, 688, 794], "Cyberabad": [498, 560, 702], "Warangal": [131, 166, 247]},
    "organised_crime": {"Hyderabad": [7, 52, 141], "Cyberabad": [9, 70, 186], "Warangal": [2, 14, 39]},
}


def add_official_fy(db):
    for cat, by_year in REAL_STATE_FY.items():
        for i, cnt in by_year.items():
            start, end = FYS[i]
            db.add(OfficialStat(crime_type=cat, area="Telangana", period_start=start, period_end=end, count=cnt,
                                source_name="Telangana three-year crime review (as reported by NewKerala)",
                                source_url=NEWKERALA, verified=False,
                                notes="Figure from news coverage; confirm period and value with the official review."))
    for cat, areas in MOCK_FY.items():
        for comm, counts in areas.items():
            for (start, end), cnt in zip(FYS, counts):
                db.add(OfficialStat(crime_type=cat, area=comm, period_start=start, period_end=end, count=cnt,
                                    source_name="MADE-UP figure for demo", is_mock=True, verified=False,
                                    notes="Made-up yearly figure. Replace with verified official data."))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="drop and recreate all tables first")
    args = ap.parse_args()
    import json
    print(json.dumps(seed(reset=args.reset), indent=2, default=str))
