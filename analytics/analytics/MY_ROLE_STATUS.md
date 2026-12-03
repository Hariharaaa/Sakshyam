# My role: status (Guruyugan Karthik, locations and analytics)

As of 29 Nov 2026. "Built" means the code works. It is connected only in a copy of the team
pipeline that the team has not reviewed yet (see "Fit with the team pipeline"). Last full run: 126 tests pass. Tests use simulated inputs or project files and
do not measure real-world accuracy.

Run every command from the `sakshyam-datanyx` folder.

| Role item | Status | Show it with | Still open |
|---|---|---|---|
| Area place list and geocoding | Code built; partly confirmed | `analytics/check_real_data.py`, tests | Police area is found from a station name for official Hyderabad and Warangal lists. Cyberabad and localities stay "Unclear". Station points: 20 of 72 Hyderabad, 7 of 45 Warangal; 30 and 8 more get only a same-named locality centre. Accuracy not measured until `location_check_sheet.csv` is checked by a person |
| Surge detection | Built; simulated tests | `.venv/bin/python analytics/surge.py` | Settings untuned. Slow-rise "watch" is a prompt to look, not an alert. It adds false prompts and still misses small rises |
| Coverage and Break-the-Alert statistics | Built; simulated tests | `.venv/bin/python analytics/alert_checks.py` | Coverage limits untuned. Real coverage for the three areas not measured |
| Settings: areas, categories, thresholds | Built as a draft, with a checker | `.venv/bin/python analytics/check_settings.py` | Team and mentor to confirm values |
| Official comparison | Built, with stated limits | `open analytics/comparison.html` | Against NCRB: 2022 areas match; 2024 only state total and Hyderabad city checked; 2023 areas unchecked. See `narcotics-data/official/OFFICIAL_CHECK.md`. Reuse terms cleared for all three areas, including Railway Police (29 Nov) |
| Protected views (logic) | Built; simulated numbers only | `.venv/bin/python analytics/protected_view.py` | Dropped from demo scope: team to decide. Mentor to confirm small-count rule |
| Past-data replay (my checks) | Built | `.venv/bin/python analytics/replay.py` and the same with `--demo` | Real replay is monthly news volume only. No verified rises, so no lead time or accuracy. Now also reads the pipeline's events (uses the earliest source date); its saved mock data has 6 weeks, fewer than the 8 needed |
| Tests for my parts | Built | `.venv/bin/python -m unittest discover -s analytics -v` | Extraction accuracy and full-pipeline tests are not covered |

## Police areas
`official_stations.csv` holds the law-and-order stations read on 28 Nov 2026 from
https://hyderabadpolice.gov.in/know_your_ps.html (72; page shows no update date) and
https://tspolice.gov.in/warangal/know-your-ps (45; the commissionerate's own station page).
Renames come from https://hyderabadpolice.gov.in/history.html. Traffic and women stations are left out.
Cyberabad: not confirmed. Its website did not open for the page reader or the built-in browser.
A pasted search summary (23 stations) is in `cyberabad_stations_unconfirmed.csv`. The code ignores a
row until `confirmed_by` is filled after comparing it with the live official page; add the date in
`read_on`. These are CURRENT areas; do not
apply them to 2022-2024 statistics. A station list does not say which localities it covers.
For a locality, a person may fill `place_confirmations.csv` with an official source.

## Still open, with the file to use
| Item | File | Needs |
|---|---|---|
| Location accuracy | `location_check_sheet.csv`, then `location_accuracy.py score` | A person checking 40 points on a second map |
| Alert accuracy and warning time | `DATA_REQUEST_DRAFT.md` | Weekly area data and independently recorded rises |
| 2023 areas; 2024 Cyberabad, Warangal, Railway Police | `DATA_REQUEST_DRAFT.md` | An official area table |
| Mentor and team decisions | `TEAM_DECISIONS.md` | Their answers |
| Independent review and full-product tests | `REVIEW_PACK.md` | A teammate and the team pipeline |

## Labelled-data format
`labels_to_jsonl.py` turns `export_labels.py` answers CSV into JSONL. Tested on simulated rows only.
`reports_to_notes.py` turns the matching reports CSV into the notes file the accuracy command reads.
On simulated rows, both files went through the pipeline's accuracy function, offline, with stand-ins
for two packages that were not installed; later re-run with the real packages.
`run_accuracy.py` does the whole run in one command and writes a totals-only score file.
No person has labelled any of the 150 test rows yet.
Neither the unseen-split notes nor their answers may reach the extractor builder. Use `--keep-blanks`
so an invented date or place counts as wrong; matching blanks count as right, so say so with the score.

## AI-made labels (29 Nov 2026), NOT accuracy
Guruyugan said the team had changed its no-AI rule and asked the assistant (Claude) to label the 150
rows. They are stored apart from the human sheet, which is still blank, with no person named as
labeller or checker. Nobody has checked them, and the assistant had read the extractor's code first,
so a comparison with them is not accuracy. A cue-based name filter ran before the AI read the
headlines; it removed no personal names. Anyone labelling by hand should not look at the AI labels.

## Fit with the team pipeline (29 Nov 2026)
Connected in a copy of Harishram B's shared code: map points, police-area facts, surge detection,
slow-rise prompts, the news part of Break-the-Alert, article-volume coverage and weekly replay.
Checked offline with a word-count stand-in for the text-matching model. Harishram B has not yet
reviewed or run it. The comparison and protected views still need the frontend. See
`README_INTEGRATED.md` in the connected copy.

## Real-data checks (repeatable)
`.venv/bin/python analytics/check_real_data.py` checks government figures against NCRB,
official station coverage, dev-headline coverage and news-replay stability. It does not
measure location, extraction or alert accuracy.

Spellings in `spelling_aliases.csv` work only after `confirmed_by` is filled.

## Not code, still mine
Slides 1-3 and 7, rehearsal, backup demo, my share of test labelling, mentor question,
team scope decision.

## Rules the code now follows
- An unknown area, unreadable incident date or impossible count is reported, not counted as zero.
- A location text mentioning a court, jail or prison gets no locality point. This only works if the
  extracted place text keeps that word.

## Safe to say
"My location and analytics components have passing tests. They are connected in a copy of our
pipeline, checked offline on mock data and headlines. Their real-world accuracy is not measured."
Once the team runs that copy itself, say what the team actually ran.

## Do not say
Live early warning, measured accuracy, proven scalable, crime prediction, or that a
news-volume flag shows crime rose.

Map data: (c) OpenStreetMap contributors (ODbL).
