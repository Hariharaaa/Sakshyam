# Code review pack (for a teammate who did not write this code)

The code was written by an AI assistant at Guruyugan's request. **No independent review has
been done.** The assistant's own tests are not one.

## Run first (from `sakshyam-datanyx`)
```
.venv/bin/python -m unittest discover -s analytics -v
.venv/bin/python analytics/check_real_data.py
.venv/bin/python analytics/check_settings.py
```
New machine: Python 3.11 or newer; `pip install -r analytics/requirements.txt`.

## Review in this order
| File | Try to break | Result |
|---|---|---|
| `geocode.py` | Wrong city for a repeated name; station vs place disagreement; real headline spellings | |
| `surge.py` | A later week changing an earlier result; gaps; very large or odd counts | |
| `alert_checks.py` | One wire story under many outlet names; wrong `independent_origins` | |
| `replay.py` | Any use of later knowledge, especially labels changed after the week | |
| `protected_view.py` | Working out a hidden number | |
| `comparison.py` | A comparison across different areas, periods or measures | |
| `check_real_data.py` | A check that would still pass with wrong data | |

## Weak points already known
- Evidence labels in replay are used as stored (possible hindsight).
- Court and jail rule works only if the word is still in the extracted place.
- A namesake point is a locality centre, not a station or incident position.
- Official station lists have no update date; Cyberabad is unconfirmed.
- Very gradual or small rises can be missed; slow-rise prompts add false ones.
- Values typed by hand: NCRB 2024 figures, official station lists.

## Full-product test (needs the team's pipeline; NOT run)
Use clearly labelled simulated reports.
| # | Test | Expected | Result |
|---|---|---|---|
| P1 | One report end to end | Place and area correct or "Unclear"; nothing invented | |
| P2 | Same story from copies of one source | One event, one origin | |
| P3 | Single-source or Unverified spike | Not approved | |
| P4 | Report later marked Debunked | Removed from counts | |
| P5 | Sensitive report | No event, text, link or log of its content | |
| P6 | Failed collection week | "No data", not zero | |
| P7 | Alert that passes these checks | Waits for a person's decision | |
| P8 | `poisson_tail` vs `passport.poisson_sf` | Same meaning: this count or more | |

Reviewer name, date and verdict:
