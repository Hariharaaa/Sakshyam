# Sakshyam frontend

Police console prototype for Sakshyam (DATANYX'26, PS 1702). Next.js 16 + MapLibre + Recharts.

```bash
npm ci           # also copies the MapLibre worker into public/
npm run sync-data   # pull the latest data from the backend
npm run dev      # http://localhost:3000
node --experimental-strip-types scripts/check-stats.mjs   # self-check for the EWMA + Poisson maths (no flag needed on Node 22.18+)
```

## Where the data comes from

- **Backend data (default):** `src/lib/data.ts` exports the same names as before (EVENTS, ALERTS, STATIONS, SERIES, ...)
  built from the backend's `GET /ui/data`: the trust pipeline's events and Passports (Supabase), recorded reviews,
  official figures and protected aggregates. `npm run sync-data` saves it to `src/lib/live-data.json`
  (add `-- --watch 300` to refresh every 5 minutes); that file is also the offline backup.
- **Every record carries its label** (`MOCK`, `replayed_news`, `replayed_official`, `live`); screens show it instead of a fixed "Simulated" pill.
- **Reviews** are recorded on the backend (`POST /alerts/{id}/review`, reviewer token from `NEXT_PUBLIC_REVIEWER_TOKEN`); the
  screen shows "Not recorded" if the backend refuses (e.g. a held alert) or is offline.
- **Protected data:** official aggregates only; small counts are withheld by the backend and arrive as null.
- **Simulated fallback:** `NEXT_PUBLIC_DATA_SOURCE=simulated` switches back to the in-browser generator in `src/lib/simulated.ts` (labelled "Simulated data").
- **Not real security:** demo sign-in and role checks only hide screens in the browser; the reviewer token is visible in the browser. Real login is roadmap.

Settings in `.env.local`: `NEXT_PUBLIC_SAKSHYAM_API` (default http://localhost:8000), `NEXT_PUBLIC_REVIEWER_TOKEN`, optional `NEXT_PUBLIC_DATA_SOURCE`.

## Screens (in order of use during a shift)

Landing → Sign in (SHO / Analyst / Commissioner) → Dashboard → Live map → Alerts & Passport → Followed zones → Trends & official → Replay (analyst, commissioner) → Protected data (commissioner).
