# Extraction score on Guru's 150-row held-out set (29 Nov 2026)

**Labels:** 150 real Times of India headlines (split `unseen`). Every row's labels were **drafted by an AI
(Claude)** and then **checked by one person, Guruyugan Karthik** (`check_status = agreed` on all 150).
That is stronger than unchecked AI labels, but weaker than the planned bar of two people checking each row.

**Scored:** rule-based extractor only (`sakshyam-trust accuracy --no-llm`), no Claude call. The extractor code
was the same as at 01:40 IST (SHA-256 fingerprints matched for all 10 files before scoring). The answers were
read only by the scoring script, never opened by the extractor's builder.

| Field | Score | Read it as |
|---|---|---|
| is_crime_event | 132/150 = 88% | |
| crime_type | 130/132 = 98% | The set has narcotics stories only (plus 18 non-crime), so this is easy |
| kind (incident / enforcement) | 119/132 = 90% | |
| location_text | 4/60 = 7% | Exact-text match. The cause was not examined, to keep the answers unseen; likely different wording of the same place plus places missing from the locality list |
| denial | 149/150 = 99% | Uninformative: only 1 denial in the set |
| hedging | 150/150 = 100% | Uninformative: no hedged headline in the set |
| sensitive_category | 150/150 = 100% | Uninformative: no sensitive headline in the set |
| incident_date | not scored | No row has a date label |

**Safe to say:** "On 150 held-out headlines, labelled by an AI and checked by a team member, the rule-based
extractor got 88% of crime/non-crime calls, 98% of crime types and 90% of incident-vs-enforcement right.
Place extraction is weak (7% exact match)."

**Do not say:** "accuracy verified by two people", "100% on sensitive or hedging" (no such cases were tested),
or any figure for Claude extraction (not scored).

Earlier 40-record check, with labels by the extractor's own builder: see `AGREEMENT_CHECK.md`.
