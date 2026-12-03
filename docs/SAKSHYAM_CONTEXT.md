# Sakshyam: Project Context (Datanyx'26, Team Good Fellas)

> Handoff document summarising a full planning session. Drop it into the repo root (or rename to `CLAUDE.md`) so a Claude Code session starts with every decision already made.
> **Status:** idea, design and pitch deck are final. Nothing is built or tested yet. Never present any accuracy, lead-time or cost figure as a result until it has actually been measured.

---

## 0. Rules for any coding session on this project

1. **Never commit or push code without Harishram's prior knowledge and explicit approval.**
2. **Never show Claude as a contributor anywhere on GitHub**: no `Co-Authored-By` trailers, no Claude session links, no "Generated with Claude Code" lines in commits or PR descriptions.
3. Label any simulated, replayed or made-up data clearly, both in code and on screen.
4. Never claim a feature is working unless it is. Roadmap items stay labelled as roadmap.
5. Privacy rules in section 9 are hard requirements, not nice-to-haves. Build them before any sensitive data enters the system.

---

## 1. Event and team

| Item | Detail |
|---|---|
| Event | **DATANYX'26**, a datathon hosted by the AWS Student Builder Group at MJCET Hyderabad and IEEE SMC MJCET SBC |
| Venue | Muffakham Jah College of Engineering & Technology, Hyderabad |
| Dates | Day 1: Sat 28 Nov 2026 · Day 2: Sun 29 Nov 2026 (24-hour format) |
| Problem Statement | **ID 1702**, *Spatio-Temporal Pattern Detection and Early-Warning System for Emerging Urban Crime Trends* |
| Domain | UrbanTech |
| Team name | **Good Fellas** |
| Team Lead | **Guruyugan Karthik** |
| Members | **Harish Ram S**, **Harishram B**, **Harisharasrinivas T** |
| College | Chennai Institute of Technology |
| Project name | **Sakshyam** (meaning *evidence*). Earlier working names: Drishti, Ripple, Sanketam. All superseded |
| Team's focus | Judged more on the idea than on implementation. Pitch deck submitted as PDF |

### Schedule (key times)
- Day 1: 10:00 AM problem statements released · 12:30 PM ideation · 2:30 PM idea pitching and mentorship · 4:30–8:00 PM mentor check-in · 9:00 PM–12:00 AM development
- Day 2: 1:00–3:00 AM mentoring · 3:00–8:00 AM development · **9:30 AM judging** · 12:00 PM valedictory

### Event rules that matter
- Female participants must leave 6 PM to 6 AM (not applicable to this team).
- No leaving the venue, bring an extension box, formal attire, college ID plus a second ID.
- Honesty and fair play: label simulated data, credit open-source tools and APIs.
- IP stays with the team.

---

## 2. Problem statement (summary of PS 1702)

Some crimes surge rather than rise gradually. A review released after the fact tells a city what already happened, and by then the pattern has had years to grow. The task: **act as a data scientist working on language and location data and build a website or app that turns news into a live safety map.**

Required capabilities:
1. Collect crime-related reports
2. Identify what happened, where and when
3. Classify the incident type
4. Remove duplicate stories about the same event
5. Place each event on a map
6. Judge how reliable each report is, separating confirmed incidents from rumours
7. Compare the live picture with official figures over time
8. Filter by area, type and period
9. Follow important zones
10. Receive alerts when unusual activity appears

Goals behind it: know **when** a trend starts, **where** it is moving, **which crime types are linked**, and analysis by **individual police unit**. The result must be trustworthy, up to date and avoid spreading unverified claims.

Target audience: police leadership and district units · municipal authorities and community safety groups · residents and local businesses.

### Verified figures used in the deck
Telangana three-year crime review, **2023-24 to 2025-26**:
- Overall cases 2,65,377 → 2,84,363 (+7.15%)
- **Organised crime 25 → 451**
- **Narcotics +46.10%** (2,026 → 2,960)
- **Cyberabad narcotics +90.98%**, **Warangal narcotics +142.31%**
- Cybercrime and economic offences declined over the same period (about −13%)

Slide source link: https://www.newkerala.com/news/a/crime-rate-telangana-up-715-pc-narcotics-cases-886.htm (also reported by Siasat and Telangana Today, 28 Aug 2026).

---

## 3. Local context (researched during the session)

- **Commissionerates reorganised (Dec 2025):** Hyderabad, Cyberabad, **Malkajgiri** (formerly Rachakonda) and a new **Future City** commissionerate (Chevella, Moinabad, Shankarpally, Maheshwaram, Ibrahimpatnam). Warangal is its own commissionerate. **Do not use "Rachakonda"** in the gazetteer.
- **Cyberabad Commissioner (2026):** M Ramesh.
- **Cyberabad 2025 annual report:** cybercrime 7,636 FIRs (11,914 in 2024) but **31,569 complaints**; part-time job fraud the largest category (₹80 crore+ losses); NDPS cases **+36.6%** (575 cases).
- **Existing police technology:** Cyberabad geo-tagging all CCTV cameras and upgrading DVR to NVR; the state DGP's AI core team covers CCTNS 2.0, data intelligence, drones, video analytics and traffic safety; AI drone pilots in all four Hyderabad-region commissionerates.
- **Anti-narcotics bureau** is now called **EAGLE** (renamed from TGANB, June 2025).
- **Positioning:** Sakshyam is the *open-source intelligence and evidence layer* that existing systems lack. It plugs in rather than competing.

### Real cases used as inspiration
| Case | Lesson | Feature it inspired |
|---|---|---|
| Bawaria gang, Tamil Nadu (behind the film *Theeran Adhigaaram Ondru*, Telugu dub *Khakee*) | Same method across districts revealed one gang | Method linker ("possibly related", police view only, never by community) |
| Cyanide Mohan, Karnataka | Scattered weak signals (missing persons, unexplained deaths) only made sense once linked | Weak-signal linker (roadmap) |
| Yorkshire Ripper, UK | Duplicate index cards and hoax tapes hid the truth, which led to the HOLMES system | Dedup and trust scoring |
| NYPD CompStat | Unit-level accountability works, but official numbers can be distorted | Police station views and the news-vs-official check |
| Jamtara and Mewat cyber fraud | Victim location differs from where the criminal network operates | Origin-victim flow map (roadmap) |

---

## 4. The solution: Sakshyam

**One line:** Sakshyam turns crime news into a trusted safety map that warns early, with the evidence shown.
**Rule:** *No passport, no alert.*
**What it is not:** it does not predict individuals, identify suspects or replace investigation. It works at area level and reports a news-derived signal compared against official figures.

### Scope (final)
- **Areas:** Hyderabad, Cyberabad and **Warangal** first. Malkajgiri and Future City stay as config entries for later.
- **Headline issue:** **Narcotics** is the full working example (map, trend, Passport, reviewed alerts).
- **Protected views:** **POCSO** (crimes against children) and **domestic violence** use official aggregate totals only, with no news-based or public alerts.
- **Later:** cyber fraud (part-time job fraud) as the second-crime test, then theft/burglary, serious traffic incidents and organised crime.

### Pipeline
```
Reports → clean and merge → map and trend check → Alert Passport → human review → action and outcome
```

Tech-stage view:
```
1 Ingest (RSS, GDELT) → 2 Extract (LLM → JSON) → 3 Locate (gazetteer, H3) → 4 Merge (embeddings)
→ 5 Passport (trust checks) → 6 Detect (EWMA + Poisson) → 7 Review (a person approves)
```

---

## 5. How each stage works

### Stage 1: Collect
- Every 15 minutes: news RSS, Google News RSS searches (e.g. "Gachibowli ganja seized"), police press notes.
- **GDELT** for 6–12 months of history (needed for baselines and replay).
- Store raw articles with outlet, URL, time and **source type** (news / official press note / official statistics). Source types are always labelled separately.
- Multiple replaceable sources, so no single outlet is essential.

### Stage 2: Extract (LLM)
1. Keyword filter first (cheap) to drop non-crime articles.
2. LLM fills a fixed JSON schema (section 8).
3. Validate: reject or flag impossible values (future dates, places outside Telangana).
4. **Privacy filter:** strip names of accused, victims and relatives. **Sensitive-category articles are dropped entirely** (section 9).
5. Cache every result. **Rule-based fallback** (keywords plus gazetteer lookup) if the LLM fails.
6. Language: English first. Telugu and Urdu later (Warangal coverage will be thinner, so state the low-data warning).

### Stage 3: Locate
1. Match place text against a **config-driven gazetteer** (localities and police stations from OpenStreetMap).
2. Fallback: Nominatim restricted to a Telangana bounding box, cached (rate limit 1 request per second).
3. **Precision label**: exact / locality / police station / district. Drawn as a circle sized by precision.
4. Assign the nearest police station (Voronoi from station points if polygons are unavailable) and an **H3** cell (around resolution 8).

### Stage 4: Merge duplicates
Two reports become one event when **all** of these hold:
- Text meaning very similar (multilingual sentence embeddings, cosine similarity above roughly 0.85)
- Same crime type
- Incident dates within about 48 hours
- Places within about 2 km

Then count **independent origins**: syndicated copies of the same wire story count as one.
*Example:* 5 articles (3 copies of one agency story, 1 independent outlet, 1 police press note) → **1 event, 3 independent origins**.

### Stage 5: Detect surges
1. Weekly counts per area × crime type.
2. Normal level = **EWMA** (moving average weighting recent weeks more).
3. **Poisson test:** P(X ≥ observed | λ = normal level).
4. If p < 0.01 (threshold in config), create a **candidate alert**. It goes to the Passport and is not sent yet.

*Worked example (illustrative):* normal about 2 per week, this week 7 → P(X≥7 | λ=2) ≈ 0.45%, so a candidate alert.
Why not deep learning: sparse, biased data; simple statistics are explainable to officers.

Extras (conditional or roadmap): hotspot status (New / Intensifying / Persistent / Fading), "nearby changes" label (never claim crime *moved*; show routes only when a source reports one), linked crime types.

### Stage 6: Alert Passport (core differentiator)
Every candidate alert runs these checks. **A failed check holds the alert.** Urgent concerns go straight to a person.

| Check | What it does | How it is computed |
|---|---|---|
| **Origin** | Counts original sources, not copies | Independent origins behind the alert's events, plus evidence labels |
| **Break-the-alert** | Re-checks it without the top source | Re-run the Poisson test with the biggest source (and separately the biggest event) removed. Alert must still be significant |
| **Crime or crackdown** | Spots rises caused by raids or media | Share of events tagged *enforcement* vs the usual share, plus a news-volume spike on the topic. If high, flag "may reflect police drive or media attention". This is a heuristic, not proof |
| **Coverage** | Marks thin-data areas as low data | Articles per area vs a normal level. Low means **"low data", never "safe"** |
| **Freshness and corrections** | Checks recency, denials, corrections | Age of the newest supporting report; denials downgrade events and hold alerts |
| **Audience** | Sets who is allowed to see it | Police view (station level) or public view (coarse). Sensitive categories never alert |
| **Review** | Logs the officer's decision and reason | Approve / reject / hold with a required reason |

**Evidence labels:** Unverified (single non-official source or hedging words such as "allegedly" or "viral video claims") · Reported (credible outlet) · Corroborated (2 or more independent origins) · Officially confirmed (police press note, FIR or arrest) · **Debunked** marked separately. **Unverified events never count toward an alert.**

*Break-the-alert example:* 7 events; remove one outlet that alone reported 2 → 5 remain; P(X≥5 | λ=2) ≈ 5%, which is not significant, so the alert is held.
*Crackdown example:* 6 of 7 events are seizures from a "special drive" when the usual share is about 50%, and drug news volume doubled, so the alert is flagged for the reviewer.

### Stage 7: Human review and delivery
- Review queue shows each alert with its Passport and sources. The officer must give a reason.
- **Only approved alerts** reach followed zones (in-app; Telegram is conditional).
- Public alerts: coarse areas, calm wording ("Rise in reported incidents in this area", never "Danger zone").
- **Change log:** append-only, each record stores the hash of the previous one (tamper-evident).

### Stage 8: Official comparison
- Official figures entered by hand with source and period. **Verify every number**, and keep narcotics and POCSO periods separate.
- News-derived vs official counts, giving a **coverage ratio** per crime type and area.
- Sharp disagreement is flagged for review, never treated as an accusation.

### Stage 9: Proving it works
- Accuracy test on **50–80 hand-labelled reports** (150–200 is the ideal), with some kept unseen: extraction, location, duplicate errors.
- **Replay/backtest:** play past months week by week and record when an alert would have fired vs when the official review reported it. The gap is the **lead time**. Count false and missed alerts.
- **Privacy test** (sensitive article leaves no trace) · **rumour test** (single-source claim held) · **correction test** (denial downgrades the label) · **feed-failure test** (fallback works).

### Stage 10: Running at scale
- Config packs for areas, crime categories, sources, languages and thresholds. A new city is a new config plus its gazetteer.
- Cost control: keyword filter, cheap model first, larger model only for unclear cases, cache everything. Cost scales with articles, not users.
- Stateless workers behind a queue; spatial partitioning in PostGIS.

---

## 6. Features

### Locked (must be built)
| # | Feature | Owner |
|---|---|---|
| 1 | Ingestion and backfill (RSS, Google News RSS, GDELT; raw articles stored) for the three areas | Harish Ram S |
| 2 | LLM extraction to JSON, sensitive-category detection, privacy stripping, method fields | Harishram B |
| 3 | Geocoding: config gazetteer (Hyderabad, Cyberabad, Warangal), precision labels, nearest station, H3 cell | Guruyugan Karthik |
| 4 | Dedup into events with independent-origin counting | Harishram B |
| 5 | Alert Passport (origin, evidence label, break-the-alert, crime-or-crackdown, coverage, freshness and corrections) | Harishram B |
| 6 | Narcotics map and filters, event cards, low-data shading | Harisharasrinivas T |
| 7 | Surge detection per area | Guruyugan Karthik |
| 8 | Human review queue with recorded reasons | Harisharasrinivas T (screen) + Harish Ram S (API) |
| 9 | Followed zones and in-app alerts (narcotics only) | Harish Ram S + Harisharasrinivas T |
| 10 | Official comparison for narcotics with coverage ratio | Guruyugan Karthik + Harisharasrinivas T |
| 11 | Protected views for POCSO and domestic violence (official totals, broad trends, small counts hidden) | Harisharasrinivas T + Guruyugan Karthik |
| 12 | Replay and backtest on narcotics | Harishram B + Guruyugan Karthik |
| 13 | Police view vs public view applying the privacy rules | Harisharasrinivas T + Harish Ram S |
| 14 | Config files for areas, crime categories and thresholds | Guruyugan Karthik |
| 15 | Tests: accuracy, privacy, rumour, correction | Harishram B + Guruyugan Karthik |

### Conditional (only if 1–15 work)
1. 2–3 Telugu sources for Warangal (tested on a small labelled sample)
2. "Nearby changes" label on alert cards
3. "Possibly related" method grouping (police view only)
4. Cyber fraud as the second-crime test
5. Hotspot status, Telegram alerts, hash-chained change history, time slider

### Not building (roadmap only, never claim as built)
Displacement arrows, reported-routes layer, police station scorecard, Urdu, WhatsApp, real login and role-based access, CCTV and drone layers, CCTNS 2.0 integration, case-matching suggestions, origin-victim flow map, weak-signal linker, weekly AI brief and plain-English queries, space-time scan statistic, severity weighting, calibrated "estimated real trend".

**Cut order if behind:** conditional items, then Telegram and change history, then map polish. **Never cut** dedup, the Passport, the review queue, privacy rules or tests.

---

## 7. Tech stack

| Layer | Choice |
|---|---|
| Backend | Python, **FastAPI**, APScheduler/Celery (15-minute ingest) |
| Database | **Supabase + PostgreSQL + PostGIS** (Realtime can push new events to the map) |
| NLP | LLM API for JSON extraction (schema-validated, cached), multilingual sentence-transformers for dedup, rule-based fallback |
| Geo | OSM gazetteer, Nominatim (cached), H3, Voronoi police station areas |
| Analytics | pandas, SciPy (EWMA, Poisson) |
| Frontend | **Next.js**, **MapLibre GL**, H3 hexagon layer, Recharts (or similar) |
| Alerts | In-app; Telegram Bot API (conditional) |
| Hosting | Vercel (frontend), Render or Railway (backend) |

---

## 8. Data model

### Tables
`sources`, `articles`, `reports` (extracted), `events`, `event_sources`, `areas` (stations, H3), `official_stats`, `watch_zones`, `alerts`, `reviews`, `change_log`

### Crime categories (NCRB-aligned, in config)
`narcotics, theft_burglary, chain_snatching, cybercrime_fraud, assault, murder, crimes_against_women, organised_crime, other`
Fraud subtypes (later): `part_time_job, investment, digital_arrest`.
Sensitive (protected, aggregate-only): `pocso`, `domestic_violence`, any sexual offence.

### Extraction output (per report)
```json
{
  "is_crime_event": true,
  "crime_type": "narcotics",
  "kind": "enforcement",            // incident | enforcement (raid, seizure, arrest)
  "summary": "20 kg ganja seized near Gachibowli",
  "incident_date": "2026-11-20",
  "location_text": "Gachibowli",
  "police_station_text": "Gachibowli PS",
  "district_or_commissionerate": "Cyberabad",
  "quantity": {"value": 20, "unit": "kg"},
  "attribution": "police_statement", // police_statement | eyewitness | social_media | unspecified
  "hedging": false,                  // "allegedly", "viral video claims", "rumour"
  "denial": false,
  "method": {"time_of_day": null, "target_type": null, "entry_method": null, "weapon": null, "group_size": 2, "vehicle": null, "near_highway": null},
  "sensitive_category": false        // if true, the article is dropped
}
```
No personal names are ever stored.

### Event (what goes on the map)
```json
{
  "event_id": "evt_123",
  "crime_type": "narcotics",
  "summary": "20 kg ganja seized near Gachibowli",
  "incident_date": "2026-11-20",
  "location_name": "Gachibowli",
  "police_station": "Gachibowli PS",
  "commissionerate": "Cyberabad",
  "lat": 17.44, "lng": 78.35,
  "geo_precision": "locality",
  "h3_cell": "88...",
  "evidence_label": "Corroborated",
  "independent_origins": 3,
  "report_count": 5,
  "kind_mix": {"incident": 0, "enforcement": 1},
  "trust_reasons": ["Police statement", "3 independent origins"],
  "sources": [{"outlet": "...", "url": "...", "published_at": "...", "source_type": "news"}]
}
```

---

## 9. Privacy and responsibility rules (hard requirements)

**Sensitive categories (POCSO, domestic violence, any sexual offence):**
- Detected at extraction and the **article is dropped**: no event, pin, headline, link or stored text.
- Show only **official aggregate totals**, by area and period, as broad trends.
- **Small counts hidden** (threshold in config, agree with a mentor).
- No place detail below area level; no family, school or college details.
- No news-based alerts and no public alerts, in either view.

**All categories:** names of accused, victims and relatives removed; no school or college names; minors never identifiable; public view stays coarse.

**Fairness:** link incidents by **method only**, never by caste, religion or community. Wording "possibly related", police view only.
**Transparency:** reasons on every score; label everything "news-derived, not official" where relevant.
**Accountability:** recorded reviewer decisions and a tamper-evident change log.
**Human oversight:** no automatic action against anyone.
**Data minimisation:** keep headline, link and extracted facts; delete raw text after extraction; respect robots.txt and site terms; follow DPDP Act 2023 principles.
**Demo data:** official aggregates or clearly labelled made-up figures only, until the privacy controls are shown working.

---

## 10. The five judging criteria

| Criterion | Design | Proof needed | Honest limit |
|---|---|---|---|
| **Feasibility** | Public data, open tools, simple statistics, one web app | Working demo plus accuracy numbers | Indian address matching is imprecise; regional-language coverage comes later |
| **Viability** | Officer-friendly outputs, no-risk shadow pilot, official-vs-news check | Pilot plan: lead time, false-alarm rate, analyst time saved | Officers must trust it, which is why a person reviews every alert |
| **Responsibility** | Human review, no individual prediction, privacy controls, protected views | Privacy, rumour and correction tests | Any crime map can be misread |
| **Scalability** | One engine, area and crime settings in config | A tested second area or crime | Each new language and outlet needs tuning |
| **Sustainability** | Lightweight cached processing, replaceable sources, fallback | Feed-failure test plus an upkeep plan | Outlets may restrict access |

**SDGs (deck wording):** SDG 11 Sustainable Cities (early warning for safer neighbourhoods) · SDG 9 Industry & Innovation (digital public-safety infrastructure) · SDG 16 Peace & Justice (accountable, evidence-checked policing). SDGs 3 and 5 only later, with relevant protected prevention features.

**Industry 4.0:** AI/NLP extraction, big-data ingestion, predictive analytics, light digital twin (replay), tamper-evident log. CCTV, drones and CCTNS are roadmap only.
**Industry 5.0:** human-in-the-loop review, explainable scores, citizen-centred calm alerts in local languages, privacy by design, low-compute sustainability.

---

## 11. Business and rollout

**Go-to-market:** 1) Shadow pilot with 2–3 police units (Hyderabad, Cyberabad, Warangal) → 2) Commissionerate rollout (daily brief, followed-zone alerts) → 3) Other cities (same engine, new config pack).
**Channels:** police command centres · municipal bodies (GHMC) · community groups and RWAs.
**Revenue:** licence per police unit or city · grants and smart-city funding · planning analytics for municipal bodies · open-source core with paid hosting and support. Pricing to be validated in the pilot.

**90-day pilot:** days 1–30 shadow mode at 2 stations (accuracy bar) → days 31–60 officers use the brief and review queue (lead time, false-alarm rate) → days 61–90 second crime type and second area (time saved, feedback).

**Roadmap:** shadow pilot → commissionerate pilot → authorised data (FIR feed, Telugu/Urdu, outcome loop, method linker) → wider rollout.

---

## 12. Team roles

| Member | Role | Owns |
|---|---|---|
| **Guruyugan Karthik** (Lead) | Lead, geo and analytics | Gazetteer and geocoding, surge detection, coverage and break-the-alert statistics, official figures, config; keeps scope and runs check-ins |
| **Harishram B** | AI and trust | LLM extraction, privacy at source, dedup and origin counting, Alert Passport, accuracy/rumour/correction tests; can help with the Passport alert view and review logic |
| **Harish Ram S** | Data and backend | Ingestion and GDELT backfill, FastAPI and database, approved-alert delivery, change log, access rules, fallbacks, deployment |
| **Harisharasrinivas T** | Product and presentation | Frontend, slides, demo flow, backup video |

### Frontend scope (Harisharasrinivas T)
Screens: **Map** (circles by precision, colour by evidence label, H3 shading, low-data grey, filters, "show unverified" off by default) · **Event card** ("5 reports, 3 independent sources", Passport reasons, source links) · **Alert view** (checks passed, failed or flagged; held alerts marked, not hidden) · **Review queue** (police only; reason required) · **Followed zones** (approved alerts only) · **Trends and official comparison** (source and period labelled) · **Protected view** (aggregates only, small counts hidden) · **Replay** (simulated data labelled).
Police vs public: a **toggle** is enough for the prototype. Evidence colours consistent everywhere (e.g. grey Unverified, blue Reported, green Corroborated, gold Officially confirmed, red strike-through Debunked).
Build order: map with mock data → filters and event card → review queue → alert view → view toggle and protected view → charts → replay.

### Pitch split
| Slide | Presenter |
|---|---|
| 1–3 Cover, Team, Problem | Guruyugan Karthik |
| 4 Solution & USP | Harishram B |
| 5 Tech stack | Harish Ram S |
| 6 Business aspect | Harisharasrinivas T |
| 7 Impact & close | Guruyugan Karthik |

---

## 13. Pitch deck (submitted)

Built on the official Datanyx'26 template (dark navy and gold, AWS Student Builder Group and IEEE SMC logos), 7 slides, Times New Roman:
1. **Cover:** SAKSHYAM, "Evidence-checked early warning for emerging urban crime trends", Team Good Fellas | PS 1702 | UrbanTech
2. **Team details:** names, domain, title, college
3. **Problem statement:** 4 stat cards (25 → 451, +46.10%, +90.98%, +142.31%), "Change from 2023-24 to 2025-26" plus the newkerala source link; the gap chevrons (Surge begins → Grows for years → Annual review reports it); why current views mislead; who is affected
4. **Solution & USP:** six-step flow; Alert Passport with descriptions; "Why it is different" list
5. **Tech stack:** seven-stage pipeline; four tool groups; how we test
6. **Business aspect:** go-to-market in one box with numbered steps and arrows; channels; revenue model
7. **Impacts & benefits:** users, benefits (social, economic, environmental, scalable), success measures, SDG boxes

Files (cloud workspace, download from the chat): `Good_Fellas_Sakshyam_Datanyx26.pdf`, `Good_Fellas_Sakshyam_Datanyx26.pptx`; generator script `build.js` (pptxgenjs, template pages rendered as backgrounds).

### Problem slide pitch (simple words)
"Some crimes don't grow slowly, they jump. In three years, organised crime cases in Telangana went from 25 to 451, and drug cases rose 46%, almost doubling in Cyberabad and more than doubling in Warangal. Police find out from a yearly report, after the problem has grown for years. And live news has two traps: one crime reported by ten papers looks like ten crimes, and rumours spread as fast as facts. So how do we warn early without spreading false alarms? That's Sakshyam."

**Closing line:** "Crime surges don't wait for annual reports. Sakshyam spots them early and shows the evidence, and the doubts, before anyone raises an alarm."

---

## 14. Judge Q&A (short answers)

| Question | Answer |
|---|---|
| News is biased, why trust it? | It's an early signal, not truth. Coverage check marks thin areas low-data; compared against official figures. |
| Why not FIR data? | Not public and late. It's added later through authorisation, labelled separately. |
| How does crime-or-crackdown work? | Tag incident vs enforcement; if enforcement share or media volume spikes, flag it. A heuristic, stated as such. |
| What is break-the-alert? | Re-run detection without the biggest source; if the alert collapses, it rested on one story. |
| Rumour vs fact? | Evidence labels; Unverified never triggers an alert; denials downgrade and hold. |
| LLM hallucinations? | Schema validation, source one click away, human review before any alert. |
| Why not deep learning? | Sparse, biased data; transparent statistics an officer can understand. |
| Isn't this surveillance? | Area-level, public reports, never tracks or predicts people. |
| Profiling communities? | Never; method-only linking, police view only. |
| Victims' privacy? | Names removed; sensitive crimes aggregate-only with small counts hidden. |
| Who's accountable? | Reviewer decisions with reasons, tamper-evident log. |
| How does it scale? | Config packs; a new city is a settings file plus a gazetteer. |
| Cost? | Low; filter, cheap model first, cache; scales with articles, not users. |
| Isn't it a news aggregator? | It merges, tests trends, flags enforcement effects and holds weak alerts. |
| Biggest weakness? | Data quality: news under- and over-reports. We explain signals; we can't prove causes. A person always decides. |
| Have you built it? | State exactly what works. If nothing: "This is the design, and here's the 90-day pilot to prove it." |

---

## 15. Open items

- [ ] Confirm Warangal's current police units and stations from official sources before building its gazetteer
- [ ] Find and verify official POCSO and domestic-violence aggregate sources; record source and period
- [ ] Agree the small-count suppression threshold with a mentor
- [ ] Check that the LLM API is permitted by the event rules
- [ ] Hand-label the accuracy test set
- [ ] Decide whether cyber fraud is locked or stays conditional
