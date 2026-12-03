# Sakshyam: handoff (run the whole project on a Mac)

Team Good Fellas · DATANYX'26 · PS 1702. Hackathon prototype: narcotics in Hyderabad, Cyberabad and Warangal.
This zip holds the whole system: backend, trust pipeline, analytics and the police console.

> **No secrets are in this zip.** `setup.sh` creates your own settings with fresh random tokens.
> It runs fully offline on labelled **MOCK** demo data. Connecting to the team Supabase is optional (step 6).

---

## 1. What you need (once)

| Tool | Version | Install on a Mac |
|---|---|---|
| Xcode command-line tools | any | `xcode-select --install` |
| Homebrew | any | https://brew.sh |
| Python | **3.11 or newer** (macOS's built-in `python3` is too old) | `brew install python@3.12` |
| Node.js | **20.9 or newer** | `brew install node@22` |

Check: `python3.12 --version` and `node --version`.

## 2. Install (once, about 3–5 minutes)

```bash
unzip Sakshyam_GoodFellas_Datanyx26.zip -d sakshyam
cd sakshyam
chmod +x setup.sh start-demo.sh      # only if macOS says "permission denied"
./setup.sh
```

`setup.sh` does everything:
- **Backend:** creates `backend/.venv` and installs the Python packages, including the trust pipeline from `trust/`.
- **Settings:** creates `backend/.env` (local mode, new random tokens) and `frontend/.env.local`.
- **Console:** installs its Node packages with `npm ci`.
- **Demo data:** loads the labelled MOCK demo data into a local database, `backend/sakshyam_dev.db`.

Running it again is safe: it never overwrites an existing `.env` or database.

## 3. Start

```bash
./start-demo.sh
```

Then open **http://localhost:3000/login**. Press **Ctrl+C** in the terminal to stop everything.

- **API docs:** http://localhost:8000/docs
- **A port is busy:** `WEB_PORT=3001 API_PORT=8001 ./start-demo.sh`

## 4. Check it works (optional, read-only)

```bash
backend/.venv/bin/python backend/scripts/smoke_test.py                     # whole running system
cd backend && .venv/bin/python -m pytest -q && cd ..                      # backend tests
cd frontend && ./node_modules/.bin/tsc --noEmit && cd ..                  # console type-check
```

In local mode the smoke test reports 2–3 **WARN** lines. They're expected:
- the Supabase mirror is off;
- automatic collection is off;
- no collection run has happened yet.

There should be **0 FAIL** lines.

## 5. Using the console

1. **Sign in.** On the login page choose a profile:
   - **Crime Analyst** reviews alerts.
   - **Commissioner** sees everything.
   - **SHO** sees approved alerts for their station.
2. **Fingerprint sign-in (Touch ID).** On the login page, choose the profile, click **Set up fingerprint for this profile** (once), then **Sign in with fingerprint**.
   - It only works at `http://localhost:3000`, not at `127.0.0.1` or a network address.
   - A decision made in a fingerprint session is recorded under that verified role.
3. **Screens:**
   - **Dashboard:** this week against the normal level.
   - **Live map:** pins coloured by evidence, area or kind, a **3D** view, and click-for-details.
   - **Alerts & Passport:** the full Passport for each alert, and the place to approve, hold or reject with a reason.
   - **Followed zones:** only approved alerts arrive here.
   - **Trends:** news counts against official figures.
   - **Replay:** a heat-map you can play week by week.
   - **Official figures:** narcotics and organised crime.
4. **Demo script and honest answers for judges:** `docs/DEMO.md`.

## 6. Optional: follow the team Supabase (real pipeline data)

Ask **Harishram B** for the **new** service-role key. The old one leaked and is being rotated. Then edit `backend/.env`:

```
TRUST_MODE=mirror
BACKEND_STORE=supabase
SUPABASE_URL=https://qwoopzpfkeqwuqnqizjs.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<new key>
INGEST_ENABLED=true          # collect real news every 15 minutes
```

Restart `./start-demo.sh`. To show real news instead of MOCK:

```bash
DATASET=replayed_news WEEKS=52 ./start-demo.sh
```

**Rule:** only **one** backend may run against the team Supabase at a time. Two would overwrite each other's copy of the reviews and zones.

## 7. Project map

| Folder | Owner | What |
|---|---|---|
| `backend/` | Harish Ram S | FastAPI: news collection, privacy drop before storage, export to the trust pipeline, Supabase mirror, police/public views, reviews, followed zones, official figures, hash-chained change log, passkey sign-in. See `backend/README.md`. |
| `trust/` | Harishram B | `sakshyam_trust`: extraction, privacy, dedup, Alert Passport, with Guruyugan's geocoder and surge detector connected. See `trust/HANDOFF.md`, `trust/README_INTEGRATED.md` and `trust/ACCURACY_150.md`. |
| `analytics/` | Guruyugan Karthik | Place list (OpenStreetMap), station lists, surge and coverage statistics, official comparison. |
| `frontend/` | Harisharasrinivas T | Next.js police console reading the backend's `/ui/data`. |
| `docs/` | team | Project context and the demo runbook. |

## 8. Real or MOCK? (say it exactly like this)

- **Default console data:** MOCK, 30 made-up press notes. Labelled "MOCK DATA" on every screen.
- **Real:** news collection, when it's turned on, and the `replayed_news` and `live` datasets on Supabase. Also the statewide official figures (narcotics 2,026 → 2,960; organised crime 25 → 451), which are pending verification.
- **MOCK:** the per-commissionerate official figures, and the officer profiles, which are fictional.
- **Measured:** extraction only, on 150 headlines checked by one person: 88% crime/not-crime, 98% crime type, 90% incident vs enforcement, 7% place. **Lead time and false-alarm rate are not measured.**

## 9. Troubleshooting

| Problem | Fix |
|---|---|
| `Python 3.11 or newer is needed` | `brew install python@3.12`, then `./setup.sh` |
| `permission denied: ./setup.sh` | `chmod +x setup.sh start-demo.sh` |
| `Port 3000 is already in use` | `WEB_PORT=3001 ./start-demo.sh` (then open http://localhost:3001) |
| pip fails building `psycopg` or `h3` | `xcode-select --install`, then `./setup.sh` again |
| The map has no street tiles | No internet: events still show on a plain background |
| Fingerprint button missing | Open exactly `http://localhost:3000` (not 127.0.0.1) in Safari or Chrome |
| A review says "Not recorded" | The message says why (for example a held alert can't be approved, or the backend is stopped) |
| Start over with fresh demo data | Stop the app, delete `backend/sakshyam_dev.db`, run `./setup.sh` |
| `node_modules` problems | `rm -rf frontend/node_modules && ./setup.sh` |

## 10. Do not commit

`backend/.env`, `frontend/.env.local`, `backend/sakshyam_dev.db` and `backend/data/outbox/` (exports contain headlines). `.gitignore` already excludes them.
