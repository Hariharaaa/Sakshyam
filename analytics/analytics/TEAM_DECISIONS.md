# Decisions for the mentor and team

Nothing here is agreed until a person fills the last column. Do not fill it for them.
All "current" values are starting choices unless a note says otherwise.

## Mentor
| # | Question | Current | Answer, who, when |
|---|---|---|---|
| M1 | For protected views, show counts 1-9 as "<10" and a true zero as 0? | Yes | |
| M2 | Is it enough to publish no totals, knowing totals published elsewhere could reveal a hidden count? | No totals shown | |

## Team: protected views
| # | Question | Current | Answer, who, when |
|---|---|---|---|
| T1 | Keep POCSO and domestic-violence views out of the demo? (The older plan required them; the newer handoff dropped them.) | Out of the demo; logic uses simulated numbers only | |

## Team: settings (`settings_draft.toml`)
| # | Setting | Current | Evidence so far | Answer, who, when |
|---|---|---|---|---|
| S1 | Surge cut-off p | below 0.01 | Older plan; not tuned | |
| S2 | EWMA weight / minimum weeks / floor | 0.3 / 8 / 0.5 | Chosen, not tuned | |
| S3 | Flagged weeks kept out of normal level | 4 | Simulation only | |
| S4 | Slow-rise "watch": recent / earlier weeks | 4 / 12 | Simulation: more prompts, including false ones | |
| S5 | Low data: history / usual articles / share | 8 / 3 / 0.5 | Not tuned | |
| S6 | Same name mapped twice: merge within | 3 km | Not tuned | |
| S7 | Nearest-station search limit | 5 km | Not tuned; not jurisdiction | |
| S8 | News vs official difference to check | 50 points | Not tuned | |
| S9 | Use a same-named locality centre when a listed station has no mapped point? | Yes, labelled | Within OpenStreetMap: 28 of 29 pairs within 2 km, one 15 km apart | |
| S10 | Duplicate rules (teammate's part) | 0.85, 48 h, 2 km | Older plan; not tested with this code | |
| S11 | Repeated locality name: use the named station's point if this close to one of them | 3 km | Not tuned. Changes Begumpet and Malakpet when their own station is named | |

Agreement records a choice. It does not show that a value is accurate.
