"""Import dated police press notes from CSV or JSON, then run the pipeline on them.

CSV columns: date,title,text,issuer,commissionerate,url   (date required, YYYY-MM-DD preferred)
JSON: a list of objects with the same keys.

Usage (from backend/):
    .venv/Scripts/python -m scripts.import_press_notes data/press_notes.csv
    .venv/Scripts/python -m scripts.import_press_notes notes.json --origin replayed_official
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import SessionLocal, init_db  # noqa: E402
from app.ingest.press_notes import import_press_notes, load_file  # noqa: E402
from app.pipeline import runner  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--origin", choices=["live", "replayed_official"], default=None,
                    help="override the automatic label (default: older than 7 days => replayed_official)")
    ap.add_argument("--no-pipeline", action="store_true")
    args = ap.parse_args()
    init_db()
    db = SessionLocal()
    result = {"import": import_press_notes(db, load_file(args.path), args.origin)}
    if not args.no_pipeline:
        result["extract"] = runner.process_articles(db, limit=10000)
        result["merge"] = runner.merge_reports(db)
    db.close()
    print(json.dumps(result, indent=2, default=str))
