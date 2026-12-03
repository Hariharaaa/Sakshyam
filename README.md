<h1 align="center">Sakshyam</h1>

<p align="center">
  <b>Evidence-checked early warning for emerging urban crime trends.</b><br>
  Crime news in, a safety map out: it warns early and always shows its evidence.
</p>

<p align="center">
  <img alt="Status: hackathon prototype" src="https://img.shields.io/badge/status-hackathon%20prototype-orange">
  <img alt="Backend: FastAPI" src="https://img.shields.io/badge/backend-FastAPI-009688">
  <img alt="Console: Next.js" src="https://img.shields.io/badge/console-Next.js-black">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776AB">
  <img alt="Node 20.9+" src="https://img.shields.io/badge/node-20.9%2B-339933">
</p>

<p align="center">
  Team Good Fellas · DATANYX'26 · PS 1702 (UrbanTech)
</p>

<p align="center">
  <img src="docs/screenshots/dashboard.jpg" alt="Sakshyam police console dashboard" width="900">
</p>

<p align="center">
  <b><a href="demo-video/Sakshyam_demo.mp4">▶ Watch the 2-minute demo video</a></b>
  <sub>(voice and subtitles; <a href="demo-video/captions_for_upload.srt">subtitle file</a>)</sub>
</p>

> **Rule: no passport, no alert.** Sakshyam works at area level, never predicts individuals, and a person approves
> every alert.

> [!NOTE]
> **This is a hackathon prototype.** The working example is narcotics in Hyderabad, Cyberabad and Warangal.
> Every record shows where it came from: `MOCK` (made-up), `replayed_news` / `replayed_official` (real past records,
> replayed) or `live` (collected in the last 14 days). Only extraction has been scored ([see below](#what-has-been-measured));
> no lead-time or false-alarm figure has been measured.

---

## Contents

- [Screenshots](#screenshots)
- [How the parts fit](#how-the-parts-fit)
- [Run it](#run-it)
- [What works](#what-works)
- [Not built yet](#not-built-yet)
- [What has been measured](#what-has-been-measured)
- [Known limits](#known-limits)
- [Privacy and responsibility](#privacy-and-responsibility)

---

## Screenshots

All screenshots show the labelled `MOCK` demo data, signed in as the Crime Analyst profile.

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/map.jpg" alt="Live map with event pins and area circles"><br>
      <b>Live map</b><br>
      <sub>Pins coloured by evidence; amber circles show counted events per area (bigger = more).</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/alerts.jpg" alt="Alerts list with the Alert Passport checks"><br>
      <b>Alerts &amp; Alert Passport</b><br>
      <sub>Every candidate surge carries its Passport; a failed check holds the alert.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/trends.jpg" alt="Weekly trend chart against the usual level"><br>
      <b>Trends &amp; official comparison</b><br>
      <sub>Weekly counts against the usual level; amber bars mark unusually high weeks.</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/login.jpg" alt="Sign-in screen with three demo roles"><br>
      <b>Sign in</b><br>
      <sub>Three fictional roles, each seeing only the screens and actions it is allowed.</sub>
    </td>
  </tr>
</table>

---

## How the parts fit

```
backend (Harish Ram S)          trust (Harishram B)                      backend API               frontend (Harisharasrinivas)
collect news + press notes  ->  extract -> privacy -> dedup -> Passport -> mirror Supabase tables -> police console
privacy drop before storage     + analytics (Guruyugan): places,           /ui/* in console shapes    map, alerts + Passport,
export JSONL every 15 min         police area, surge statistics            reviews, zones, log   <-  reviews, zones, trends,
                                -> Supabase (reports/events/alerts)                                  replay, protected data
```

| Folder | Owner | What it is |
| :--- | :--- | :--- |
| [`backend/`](backend/) | Harish Ram S | FastAPI: collection (RSS, Google News, GDELT, dated press notes), export to the trust pipeline, mirror of the trust tables, police/public views, reviews, followed zones, protected aggregates, tamper-evident change log, durable copy in Supabase. [README](backend/README.md) |
| [`trust/`](trust/) | Harishram B | `sakshyam_trust`: extraction, privacy filter, dedup, Alert Passport, `POST /trust/passport`, with Guruyugan's map points, police area and surge detection connected (`guru.py`). [README](trust/README_INTEGRATED.md) · [Handoff](trust/HANDOFF.md) |
| [`analytics/`](analytics/) | Guruyugan Karthik | Place list (OpenStreetMap), official station lists, surge statistics, coverage and break-the-alert checks, official comparison. [README](analytics/README_SHARE.md) |
| [`frontend/`](frontend/) | Harisharasrinivas T | Next.js police console reading the backend's `/ui/data`. [README](frontend/README.md) |
| [`docs/`](docs/) | Team | Project context and the demo runbook ([DEMO.md](docs/DEMO.md)). |

---

## Run it

The backend runs on port **8000** and the console on **3000**. The console's data refreshes every 5 minutes.

### macOS / Linux

Needs Python 3.11+ and Node.js 20.9+. Setup creates local settings with fresh random tokens and loads the labelled
`MOCK` demo data; it needs no keys.

```bash
./setup.sh
```

```bash
./start-demo.sh
```

Then open **http://localhost:3000/login** and sign in as **Crime Analyst** to review alerts. Options are environment
variables, e.g. `DATASET=replayed_news WEEKS=52 ./start-demo.sh`.

### Windows

One-time setup:

```powershell
cd backend; python -m venv .venv; .venv\Scripts\pip install -r requirements.txt; cd ..
cd frontend; npm ci; cd ..
```

Copy `backend\.env.example` to `backend\.env` and fill in the Supabase URL and service-role key, plus `ADMIN_TOKEN`
and `REVIEWER_TOKEN`. In `frontend\.env.local` set `NEXT_PUBLIC_REVIEWER_TOKEN` to the same reviewer token.

```powershell
.\start-demo.ps1
```

| Option | Command |
| :--- | :--- |
| Share on the venue Wi-Fi | `.\start-demo.ps1 -Lan` |
| Real news instead of `MOCK` | `.\start-demo.ps1 -Dataset replayed_news -Weeks 52` |

### Check and test

| What | macOS / Linux | Windows |
| :--- | :--- | :--- |
| Check every link (read-only) | `backend/.venv/bin/python backend/scripts/smoke_test.py` | `backend\.venv\Scripts\python backend\scripts\smoke_test.py` |
| Backend tests (44) | `cd backend && .venv/bin/python -m pytest -q` | `cd backend; .venv\Scripts\python -m pytest -q` |
| Console type check | `cd frontend && node_modules/.bin/tsc --noEmit` | `cd frontend; node_modules\.bin\tsc --noEmit` |

### Roles

| Role | Sees |
| :--- | :--- |
| **Station House Officer** | Own station and followed zones; **approved alerts only**; map, trends, event evidence (no Replay) |
| **Crime Analyst / Reviewer** | Every screen and every alert; the only role that records decisions (a reason of at least 10 characters is required) |
| **Commissioner / ACP** | Every screen and every alert, including Replay; reads Passports but cannot record decisions |

> [!TIP]
> On a fresh `MOCK` setup no alert has been approved yet, so the Station House Officer's alert list is empty.
> Sign in as the Crime Analyst first and approve an alert to see it reach the station.

---

## What works

Prototype status for each piece:

- **Collection:** news every 15 minutes, with sensitive articles dropped before storage; export to the trust pipeline.
- **Trust pipeline:** events and Passports mirrored from Supabase; a fresh Passport when an alert is opened.
- **Views:** police and public views enforced by the server.
- **Reviews:** a reason is required; held alerts cannot be approved.
- **Followed zones:** receive approved alerts only.
- **Protected data:** POCSO and domestic-violence aggregates, with small counts withheld by the server.
- **Also:** replay; official figures labelled with source and verification state; tamper-evident change log.
- **Storage:** reviews, zones and the log are kept durably in Supabase (reviews and the log are append-only,
  enforced by database triggers); offline backup of the console data.

**Sign-in:** passkey sign-in with this laptop's fingerprint, face or PIN (Windows Hello or Touch ID, using WebAuthn,
checked by the backend). Reviews then carry the signed-in analyst's identity. It works at `http://localhost:3000`;
the Wi-Fi address is plain HTTP, so it falls back to the demo sign-in. Profiles are fictional demo roles.

**Claude extraction (optional):** with `ANTHROPIC_API_KEY` set and `LLM_ENABLED=true`, Claude reads each headline or
press note and fills in a fixed set of fields (crime type, place, date, quantity, hedging, denial). Without a key, a
rule-based extractor is used; the local `setup.sh` configuration uses the rule-based one.

## Not built yet

These are on the roadmap only. **Never claim them:**

- real officer accounts and role management
- Telegram / WhatsApp, Telugu and Urdu sources, CCTV, drones, CCTNS 2.0 integration
- displacement arrows, origin-victim flow map, weak-signal linker
- calibrated "estimated real trend", measured lead time or false-alarm rate
- Claude extraction scores

## What has been measured

Extraction only ([trust/ACCURACY_150.md](trust/ACCURACY_150.md)). On 150 held-out headlines, labelled by an AI and
checked by one team member, the rule-based extractor scored:

| Measure | Correct |
| :--- | ---: |
| Crime / non-crime | 88% |
| Crime type | 98% |
| Incident vs enforcement | 90% |
| Place (exact match) | 7% |

Do not say "verified by two people" or "100% on sensitive/hedging": no such cases were in the set.

## Known limits

- The small-count threshold (10, the same in backend and trust pipeline) and every Passport threshold are untuned
  defaults awaiting a mentor.
- Headline-only news records merge poorly, so one story covered by several outlets can count as several events
  (known false alert `alt_cyberabad_narcotics_2026-03-30`, which a reviewer should reject).
- Official figures are "pending verification".
- Only one backend may run at a time.
- The demo reviewer token is visible in the browser.
- Indian address matching is approximate.

## Privacy and responsibility

- Sensitive categories (POCSO, domestic violence, sexual offences) are dropped before anything is stored, by two
  independent checks, and appear only as official aggregates.
- Names are never stored: headlines and article text are cleared after export, and only metadata is kept in Supabase.
- Linking is by method only, never by community.
- Public views are coarse and use calm wording.

<p align="center"><sub>Map data © OpenStreetMap contributors (ODbL) · Basemap © CARTO</sub></p>
