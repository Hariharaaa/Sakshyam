# Demo runbook (judging, Day 2 · 9:30 AM)

## 30 minutes before

1. `.\start-demo.ps1` (or `-Lan` to show on another screen over the Wi-Fi). Three windows open: API, data refresh, console.
2. `backend\.venv\Scripts\python backend\scripts\smoke_test.py` must end with **0 failed**.
3. Choose the dataset and say it out loud during the demo:
   - `MOCK` (default): clearest story, one alert ready for review and one held. **Say "this is made-up demo data".**
   - `replayed_news`: real Telangana news replayed week by week (`.\start-demo.ps1 -Dataset replayed_news -Weeks 52`).
     Most real alerts are held because they rest on one outlet: that is the Passport working.
     **Known false alert:** `alt_cyberabad_narcotics_2026-03-30` (Cyberabad, week of 30 Mar 2026) passes the Passport but
     counts one pub raid, covered by six outlets, as six events. Do not approve it. It is a good live example of why a
     person decides: open it, show the six near-identical headlines, and **reject** it with that reason.
4. Open http://localhost:3000/console/map once and confirm the pins appear.
5. On http://localhost:3000/login choose **Crime Analyst** -> **Set up fingerprint for this profile** (once), then test
   **Sign in with fingerprint**. Passkeys work only on localhost, not on the `-Lan` Wi-Fi address.
5. If a review was recorded during rehearsal, note it: reviews are append-only and are not undone.

## The click-through (about 5 minutes)

| Step | Screen | Say |
|---|---|---|
| 1 | Sign in as **Crime Analyst** with **Sign in with fingerprint** (set it up once before judging) | "The analyst signs in with the laptop's fingerprint: a passkey checked by our server. Their decisions are then recorded under that verified role." |
| 2 | **Dashboard** | "Counted events this week against the 4-week normal level. Low-data areas mean unknown, never safe." Point at the data label in the top bar. |
| 3 | **Live map** → click a circle | "One event, merged from several reports: N reports, M independent sources. Unverified reports are hidden by default and never count." |
| 4 | **Alerts & Passport** → the held alert | "The surge test fired, but the Passport held it: it rests on one source. A held alert cannot be approved." |
| 5 | The ready alert → **Approve** with a reason | "Nothing is sent until a person decides, with a reason. The decision is stored on the server, append-only." |
| 6 | **Followed zones** | "Only approved alerts reach the people following that area." |
| 7 | **Trends & official** | "News-derived counts next to official figures, each labelled with source and verification state." |
| 8 | **Replay** → press play or "Jump to next alert" | "Each week lights up as it is replayed: colour = counted events, a glowing cell = the surge test fired, the dot = what the Passport did. Click a cell for its numbers." |
| 9 | **Official figures** | "Official yearly totals for narcotics and organised crime, kept separate from news counts. The statewide numbers come from coverage of the official review and are pending verification; the area rows are mock." |
| 10 | `http://localhost:8000/changelog/verify` | "Every decision is in a hash-chained log. Change one row and verification fails." |

## If something breaks

| Problem | Do this |
|---|---|
| Wi-Fi or Supabase down | Keep going: the console runs from the last saved data (`frontend/src/lib/live-data.json`). Reviews need the backend. |
| Backend will not start | Console still shows the saved data. Set `NEXT_PUBLIC_DATA_SOURCE=simulated` in `frontend/.env.local` only as a last resort, and say "simulated". |
| Map tiles blank | Events still render on a plain background (offline map style). |
| Review says "Not recorded" | The backend refused or is offline; the message says why (for example, the alert is held). |

## Honest answers (add to the Q&A table in docs/SAKSHYAM_CONTEXT.md)

| Question | Answer |
|---|---|
| Have you built it? | "Yes, as a working prototype: collection, privacy filter, dedup, Passport, review, followed zones, protected view, change log. Lead time and false-alarm rate are not measured yet: that is the 90-day pilot." |
| How accurate is it? | Say exactly: "On 150 held-out headlines, labelled by an AI and checked by a team member, the rule-based extractor got 88% of crime/non-crime calls, 98% of crime types and 90% of incident-vs-enforcement right. Place extraction is weak, 7% exact match." Never say "verified by two people" or quote 100% for sensitive or hedging (no such cases were tested). |
| Can it be fooled by many papers covering one story? | "Yes, sometimes, when we only have headlines: one raid covered by six outlets counted as six events in one Cyberabad week. The Passport alone did not catch it; the human review does, which is why no alert goes out without a person." |
| Is this live data? | Say exactly what the label shows: MOCK, replayed past records, or live news from the last 14 days. |
| Where do the map positions come from? | "The pipeline's geocoder where available, otherwise an OpenStreetMap place list or the police-station point; precision is shown on every circle." |
| Is append-only enforced? | "Yes, by the database: triggers reject any update or delete on reviews and the change log, and each log row also carries the hash of the previous one." |
| Is the login secure? | "Sign-in uses a passkey with the laptop's fingerprint (WebAuthn), verified by the server, and only a verified analyst session can record a decision. The officer profiles are demo roles; real accounts and role management are roadmap." |
| Why are most real alerts held? | "They rest on a single outlet. Break-the-alert removes the biggest source; if the rise disappears, we hold it rather than raise a false alarm." |
