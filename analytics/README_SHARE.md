# Sakshyam: locations and analytics package

Standalone prototypes, written by an AI assistant at Guruyugan's request. **Not connected** to the
team pipeline, **not independently reviewed**, and real-world accuracy is not established.
Share inside the team only: data reuse terms are not cleared.

## Run (Python 3.11 or newer, from this folder)
    python3 -m venv .venv
    .venv/bin/pip install -r analytics/requirements.txt
    .venv/bin/python -m unittest discover -s analytics -v

Expected: tests pass with 2 skipped (the NCRB spreadsheet and the labelling kit are not included).
Without h3 installed, `h3_cell` stays empty.

## To connect
- After extraction, before events are built: `add_location(report, load_places())` (`geocode.py`).
  `area_info` gives police area, its source, and whether a point is a station or a same-named locality.
  Namesake points are approximate: check their effect on the 2 km duplicate rule.
- Replay: `detect(counts)` (`surge.py`). Check `poisson_tail` means the same as `passport.poisson_sf`
  (this count or more). `replay.py` shows the order with Break-the-Alert and coverage.
- Labels: `labels_to_jsonl.py` (read its notes on "other", "not_crime" and blank fields).
- `settings_draft.toml` is not your `config.toml`: merge by hand.

## Rules
- **Do not ask for or share the 150-row test sheet or its answers with whoever builds the extractor.**
- `dev_headlines_clean.csv` labels are unchecked rule guesses.
- Headlines may contain names: remove them before using any outside AI service.
- Protected-view numbers are simulated. Show "(c) OpenStreetMap contributors" (ODbL) with map data.
- Doing the 40-point location check? Use `location_check_sheet.csv` and do not look at anyone's earlier results.

See `analytics/MY_ROLE_STATUS.md` for limits and `analytics/REVIEW_PACK.md` for review.
