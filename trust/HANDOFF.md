# Sakshyam trust layer: handoff (Harishram B)

This folder holds extraction, privacy filtering, dedup and the Alert Passport, with Guru's geocoder and surge detector connected (`analytics/`, see `README_INTEGRATED.md`). It turns press notes and news records into name-free reports, merges them into events, replays them week by week and attaches a Passport to every candidate alert. The project is in hybrid mode: official records plus archived and recent news.

## Status (29 Nov 2026)

| Works | Not done yet, or weak |
|---|---|
| Rule-based extraction, sensitive-note drop, name stripping | Claude extraction ran live once (Haiku, 30 mock notes). It now runs on `MOCK` notes only, because real text carries names. Everything in the database is rule-based |
| Extraction scored on Guru's 150 held-out headlines: crime or not 88%, crime type 98%, incident vs enforcement 90% (`ACCURACY_150.md`) | Place extraction: 7% exact match. Labels were drafted by an AI and checked by one person, not two |
| Dedup with independent-origin counting, evidence labels. One outlet under two names ("Siasat" / "siasat.com") counts once | Headline-only records about one story are not merged (similarity can be as low as 0.27). See the false Cyberabad alert below |
| Alert Passport, all checks, plus Guru's police-area and article-coverage checks | Every threshold is an untuned default. Surge minimum: 4 weeks here, 8 in Guru's draft (team decision open) |
| Guru's geocoder (map points) and surge detector (slow-rise "watch" list) | Cyberabad station list unconfirmed, so its police area stays "Unclear" |
| Supabase write, `POST /trust/passport` route. 31 pipeline tests and 126 analytics tests pass | No lead time or false-alarm rate measured |

## What is in Supabase (all rule-based, `--no-llm`)

| Dataset (`data_label`) | Source | Reports | Events | Alerts |
|---|---|---|---|---|
| `MOCK` | 30 made-up press notes, `data/mock/press_notes.jsonl` | 28 | 27 | 2 (1 needs review, 1 held) |
| `replayed_news` | Guru's Times of India headlines, 2001-2022 | 349 | 348 | 9 (all held) |
| `replayed_news` + `live` | Harish Ram S's three news exports (526 records), `records_20261128T*.jsonl` | 493 | 484* | 8 (1 needs review, 7 held) |

\* 479 current events plus 5 stale ones from an earlier write of the first export (kept on purpose; IDs in `out/records_all/stale_event_ids.json`). They show as duplicates.

**Known false alert:** `alt_cyberabad_narcotics_2026-03-30` (needs review) counts one pub raid near Kondapur/Gachibowli, covered by six outlets, as six events. A reviewer should reject it. Fix planned: hold alerts built mostly from headline-only records.

Filter on `data_label`, and never show `MOCK` rows without the mock banner. `live` means published in the 14 days before the export; it is still a batch replay, not a live feed.

## Run it

```bash
uv sync --extra embed                                    # once
uv run pytest -q                                         # pipeline tests
uv run --with h3==4.5.1 python -m unittest discover -s analytics   # Guru's tests
uv run --with h3==4.5.1 sakshyam-trust run data/mock/press_notes.jsonl --out out --no-llm
uv run --env-file .env --with h3==4.5.1 sakshyam-trust run notes.jsonl --out out/x --no-llm --db
uv run sakshyam-trust accuracy notes.jsonl labels.jsonl --no-llm
uv run sakshyam-trust import-headlines dev_headlines_clean.csv data/toi/headlines.jsonl
```

- Copy `.env.example` to `.env` and fill it in. If `ANTHROPIC_API_KEY` is set, Claude is still only called for `MOCK` notes, and that costs money; add `--no-llm` unless you mean to.
- Without `--with h3==4.5.1`, map points still work but `h3_cell` stays empty.
- `--db` upserts. Re-running a dataset whose grouping changed leaves old events behind; check before writing.

## Harish Ram S (data and backend)

**Input file:** JSONL, one record per line:

```json
{"id": "cyb_2025_0412", "publisher": "Cyberabad Police", "source_type": "official_press_note",
 "url": "https://...", "published_at": "2025-10-06T18:00:00+05:30",
 "title": "...", "text": "...", "data_label": "replayed_official"}
```

- `source_type` is one of `news`, `official_press_note`, `official_statistics`.
- `data_label`: `replayed_official`, `replayed_news`, `live` or `MOCK`. Any label passes through to events and alerts.
- `published_at` needs a time zone (`+05:30`). Without one it is read as UTC.
- Optional `area_hint` (for example `"Hyderabad"`) is used when the note names no place.
- English only for now. Headline-only records (empty `text`) work but merge poorly.
- Raw text and headlines are never stored (`reports.headline` stays empty).

**API:**

```python
from sakshyam_trust.api import router
app.include_router(router)
```

`POST /trust/passport` takes this body and returns a fresh Passport:

```json
{"alert": {"alert_id": "...", "area": "...", "crime_type": "...", "week_start": "...", "baseline": 1.0},
 "events": [...],
 "history": {"usual_enforcement_share": 0.5, "usual_weekly_records": 1.0, "usual_records_per_event": 1.0}}
```

- Build the body from the database: `alert` from the `alerts` row, `events` from `events` rows whose `event_id` is in `alerts.event_ids`, and `history` and `as_of` from the same `alerts` row. The result is for display only; don't write it back over `alerts`.
- Install with `pip install /path/to/sakshyam` (or `uv add` the same path). The API needs neither the `embed` extra nor `analytics/`.

**Supabase** (project `Sakshyam`, ref `qwoopzpfkeqwuqnqizjs`, Mumbai). My tables are in `schema.sql`:

| Table | Holds |
|---|---|
| `reports` | One extracted note, name-scrubbed, with a 384-dim embedding |
| `events` | Merged incidents. This is what goes on the map |
| `event_sources` | Which reports make up each event |
| `alerts` | Passport output: `passport_status` (`held` or `needs_review`) and `checks` |

- Your 7 tables (`backend_tables.sql`) and change 002 are applied. `articles.title` may be empty. `reviews` and `change_log` reject every UPDATE and DELETE, service role included: correct a mistake by adding a new row.
- Row-level security is on with no policies, so only the service-role key can read or write. The service-role key is backend only.
- Review decisions go in `reviews`, never in `alerts` (a re-run overwrites `alerts`). The Passport never approves an alert; a person does, in the console.
- **Keys:** the Anthropic key and the Supabase service-role key leaked in a `sakshyam.zip` on 29 Nov. Both must be rotated.

## Guru (geo and analytics)

- Geocoder, surge detector, police-area and coverage checks: connected. See `README_INTEGRATED.md`.
- Accuracy: your 150-row sheet is scored in `ACCURACY_150.md`. To reach the planned bar, a second person should check each row.
- Without coordinates, dedup still matches places by police station or locality name.
- Show "(c) OpenStreetMap contributors" (ODbL) with map data.
- Reuse terms for the official comparison are cleared for Hyderabad (with Railway Police), Cyberabad and Warangal (reported by Harishram B). The approver's name is still to be added.
- Small counts: `config.toml` sets `small_count_threshold = 10` (counts 1 to 9 show as `<10`). Confirm with a mentor.

## Harisharasrinivas T (frontend)

- **Evidence labels:** `evidence_label` is one of `Unverified`, `Reported`, `Corroborated`, `Officially confirmed`, `Debunked`. Use the agreed colours. Hide `Unverified` by default.
- **Event card:** no headline field. Use `summary` as the title, then `report_count` and `independent_origins` ("2 reports, 2 independent sources"), `trust_reasons` and `sources` (each with a link; many news links are news.google.com redirects).
- **Alert view:** each item in `checks` has `check`, `status` (`pass`, `fail` or `flag`) and `detail`, in plain words. Show held alerts marked as held, not hidden.
- **Labels on screen:** `MOCK` → "Mock data" banner. A low-data coverage flag → "low data, not safe".
- **Location:** `lat`/`lng` are place centres (not incident spots) and are filled for some events only; otherwise use `location_name` and `police_station`. Show the OpenStreetMap credit with the map.

## Privacy rules built in

- Notes about POCSO, any sexual offence, domestic violence or dowry are dropped before any model call. No row, cache file or headline is kept. Only a count of drops is printed.
- Names after cue words ("accused", "S/o", "identified as") or followed by an age, plus school and college names, are removed from every stored text field. This is a heuristic: a name with no cue word and no age can slip through.
- Only `MOCK` notes may go to Claude.
- `out/agreement/notes.jsonl` holds raw headlines with real names: keep it local.
