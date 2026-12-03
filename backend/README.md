# Sakshyam backend (Harish Ram S)

FastAPI + SQLAlchemy. Collects news and dated press notes, hands them to the trust pipeline, mirrors the trust
pipeline's results from Supabase, and serves the police console. See the [project README](../README.md) for the whole
system and [docs/DEMO.md](../docs/DEMO.md) for the demo.

## Run
```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt       # includes ../trust (sakshyam_trust)
copy .env.example .env                               # Supabase URL + service-role key, ADMIN_TOKEN, REVIEWER_TOKEN
.venv\Scripts\uvicorn app.main:app --port 8000       # API docs: http://localhost:8000/docs
.venv\Scripts\python -m pytest -q                    # 39 tests, never touch the real Supabase
.venv\Scripts\python scripts\smoke_test.py           # checks the running system
```

## Data flow
| Step | Code | Notes |
|---|---|---|
| Collect every 15 min | `app/ingest/fetchers.py`, `scheduler.py` | RSS, Google News (paced), GDELT backfill. Sensitive and non-crime articles are dropped **before** storage (our checks + `sakshyam_trust.privacy.is_sensitive`). Duplicates: URL, then a one-way headline fingerprint. |
| Dated press notes | `app/ingest/press_notes.py` | `POST /press_notes`, `POST /press_notes/records` (trust JSONL shape), or `scripts/import_press_notes.py`. Date required. |
| Export | `app/ingest/export.py` | JSONL `{id, publisher, source_type, url, published_at (+05:30), title, text, data_label}` to `data/outbox/` (git-ignored). Text and headline are cleared after export. |
| Trust tables | `app/trust_sync.py` | Read-only mirror of `reports`, `events`, `event_sources`, `alerts` from the team Supabase (service-role key, every 5 min). |
| Backend tables | `app/backend_store.py` | `sources, articles, areas, official_stats, watch_zones, reviews, change_log`: worked on locally, pushed to Supabase every minute and after each review; pulled on startup. No article text or headline is stored remotely. |
| Console API | `app/routers/ui.py` | `GET /ui/data` in the exact shapes of `frontend/src/lib/data.ts`; `/ui/reviews`, `/ui/protected`, `/ui/datasets`. |
| Map positions | `app/geo.py` | Pipeline coordinates, else the analytics OpenStreetMap place list, else the config gazetteer, else commissionerate centre. Read-time only. |

## Main endpoints (`?view=police|public`)
`/events`, `/events/{id}`, `/alerts`, `/alerts/review-queue` (police), `/alerts/{id}` (police: includes a fresh
Passport from `sakshyam_trust`), `POST /alerts/{id}/review` (reviewer token, reason required, held alerts cannot be
approved), `/watch_zones`, `/watch_zones/{id}/alerts` (approved only), `/official_stats`, `/comparison`, `/trends`,
`/coverage`, `/protected/{category}`, `/replay`, `/changelog`, `/changelog/verify`, `POST /trust/passport`.
Admin (header `X-Admin-Token`): `/admin/ingest`, `/admin/export`, `/admin/backfill/gdelt`, `/admin/trust/sync`,
`/admin/trust/status`, `/admin/store/push|pull|status`, `/admin/sources`, `/admin/last_run`, `POST /press_notes`.

## Modes (`.env`)
- `TRUST_MODE=mirror` (team Supabase over REST) · `local` (offline stand-in pipeline, used by tests and `scripts/seed_mock.py`) · `direct` (Postgres URL to the trust database).
- `BACKEND_STORE=supabase` keeps the durable copy; `local` keeps everything on this machine.
- `INGEST_ENABLED=true` turns on 15-minute collection.

Only one backend may run against the same Supabase at a time.
