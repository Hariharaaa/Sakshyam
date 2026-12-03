# Sakshyam: pipeline with Guru's parts connected (29 Nov)

Your shared code plus Guru's locations and analytics. Written by an AI assistant at Guruyugan's
request. **Please review it**: `integration.patch` shows every change to your files. If your code has
changed since you shared it, merge that patch instead of copying this folder over yours.

## First
`sakshyam.zip` contained `.env` with the Anthropic and Supabase service-role keys. Revoke both and
make new ones. This zip has no `.env`.

## Run (from this folder)
    uv sync --extra embed
    uv run pytest -q
    uv run --with h3==4.5.1 sakshyam-trust run data/mock/press_notes.jsonl --out out --no-llm
    uv run python -m unittest discover -s analytics

Expected: 30 pipeline tests pass. Analytics tests pass with 8 skipped. The mock run says
"Map points: 24 of 28 reports; police area supported for 9" and, with the word-count stand-in used
for checking, 2 alerts. **The real text-matching model has not been run on this code**, so compare.

Optional: `--coverage weekly.csv` with columns `area,week_start,articles` (week_start is a Monday;
a blank count means collection failed). Use real counts of all collected articles, or leave it out.

Do not add `--db` until the keys are replaced and you have checked the output: it upserts over
existing rows.

## What is connected
| Part | Where | Behaviour |
|---|---|---|
| Map points | `cli.add_map_points` | `lat`, `lng`, `geo_precision`, `h3_cell`, `point_basis`. Place centres, not incident spots |
| Police area | reports, events, Passport | Extra field `police_area`; `district_or_commissionerate` is unchanged. The Passport adds a `police_area` flag. It never holds or releases an alert |
| Surge | `cli.replay` uses `analytics/surge.detect` | Settings from `config.toml [detect]`. Flagged weeks are held out of the usual level (up to 4) |
| Slow rise | `out/watch.jsonl` | A prompt to look. Never an alert, not written to the database |
| Break-the-Alert | `passport.py` | Your agreed official-data rule is kept. The news trial now removes the most damaging outlet, and copied stories no longer survive it |
| Coverage | `passport.py` | Your check, plus Guru's article-volume check when `--coverage` is given. Still a flag |
| Replay | `cli.replay` | Weekly, earlier weeks only; failed weeks are "no data" |
| Poisson, privacy | `passport.py`, `extract.py` | Large-count fix. Only `MOCK` notes may go to Claude |

## Needs the frontend (not a pipeline step)
- `analytics/comparison.html` and `comparison.json`: official comparison. Keep its limits visible.
- `analytics/protected_view.py`: small-count suppression, shown with **simulated** numbers. The team
  has not decided if it is in the demo.
- Show "(c) OpenStreetMap contributors" (ODbL) with map data.
- New event fields `point_basis` and `police_area` are in `out/events.jsonl` but have no database
  column. The alert's `police_area` check is stored with the alert.

## Compared with your shared code (offline, word-count stand-in for the embeddings)
- Mock: the same 2 alerts with the same statuses. Each now also has the `police_area` flag.
- Headlines: 9 alerts instead of 6, all held; 8 slow-rise weeks. The extra ones come from holding
  flagged weeks out of the usual level. Nobody has verified which weeks were real rises.
- Re-running each alert through `POST /trust/passport` with database-style rows gave the same result.

## Still open
- Team decision: `min_history_weeks` is 4 here; Guru's draft uses 8. With 8, the 6-week mock data
  can raise no alert.
- All thresholds are untuned. No alert accuracy or warning time has been measured.
- No person has labelled the extraction test set.
- Replay uses events merged from all reports. In the saved mock and headline alerts, no source was
  dated after the replay date, but the code does not enforce this.
- Kondapur and Charminar get no map point. The Cyberabad station list is unconfirmed.
- Surge and coverage settings exist in both `config.toml` (pipeline) and `analytics/settings_draft.toml`
  (Guru's standalone demos; also coverage and map limits used by the pipeline). Change them with care.
