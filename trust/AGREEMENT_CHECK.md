# Agreement check: NOT an accuracy figure (29 Nov 2026, prototype only)

**What this is:** how often the rule-based extractor agrees with labels written by Claude, the AI that
helped build the extractor. Claude labelled the records from the headline and text only, before seeing the
pipeline's output. Nobody else checked the labels. Because the labeller helped build the extractor, this is
a quick sanity check, **not a measured accuracy**. Do not call it accuracy.

**Records:** 40 picked at random (seed 20261129) from Harish Ram S's export `records_20261128T193844.jsonl`
(413 news records). 33 are crime events, 7 are not. Scored with `sakshyam-trust accuracy --no-llm`
(rules only, no Claude).

| Field | Agreement | Note |
|---|---|---|
| is_crime_event | 34/40 = 85% | The rules called 6 of the 7 non-crime records crime (EAGLE set-up, explainer, court update, research, road accident, meeting) |
| crime_type | 31/33 = 94% | |
| kind | 29/33 = 88% | 4 enforcement stories read as incidents |
| location_text | 28/33 = 85% | 5 misses: places not in the locality list (Shivla Nagar, Vattepally, Jangaon, Medchal, Gandhi Hospital) |
| hedging | 38/40 = 95% | "allegedly" about a confirmed case read as hedging |
| incident_date | 40/40 = 100% | Uninformative: no record in the sample states a date |
| denial | 40/40 = 100% | Uninformative: no denial in the sample |
| sensitive_category | 40/40 = 100% | Uninformative: no sensitive record in the sample |

**Safe to say:** "On a 40-record sample, the rule-based extractor agreed with an AI's labels on 85-94% of
the main fields. Accuracy against human labels is not measured yet."

**Do not say:** "accuracy", "94% accurate", or that denial or sensitive detection is 100%.

Extractor code fingerprints at scoring time (SHA-256, first 12): extract.py `b3490a6319b7`,
dedup.py `45dfe15349fc`, privacy.py `9c1b0e89e737`, config.toml `47cd32f083ee`.
Files: `out/agreement/notes.jsonl`, `out/agreement/claude_labels.jsonl`, `out/agreement/scores.txt`.
