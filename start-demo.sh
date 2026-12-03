#!/usr/bin/env bash
# Start Sakshyam on macOS / Linux:   ./start-demo.sh
#   backend API  http://localhost:8000   (docs at /docs)
#   console      http://localhost:3000
#   data refresh every 5 minutes (also the console's offline backup)
# Options (environment variables):  API_PORT=8000 WEB_PORT=3000 DATASET=MOCK WEEKS=26 ./start-demo.sh
# Press Ctrl+C to stop everything. Run ./setup.sh once before the first start.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(pwd)"

API_PORT="${API_PORT:-8000}"
WEB_PORT="${WEB_PORT:-3000}"
DATASET="${DATASET:-MOCK}"
WEEKS="${WEEKS:-26}"
API="http://localhost:${API_PORT}"
WEB="http://localhost:${WEB_PORT}"

if [ -x backend/.venv/bin/uvicorn ]; then UVICORN="$ROOT/backend/.venv/bin/uvicorn"
elif [ -x backend/.venv/Scripts/uvicorn.exe ]; then UVICORN="$ROOT/backend/.venv/Scripts/uvicorn.exe"
else echo "Run ./setup.sh first (backend/.venv is missing)." >&2; exit 1; fi
[ -d frontend/node_modules/next ] || { echo "Run ./setup.sh first (frontend packages are missing)." >&2; exit 1; }

for p in "$API_PORT" "$WEB_PORT"; do
  if command -v lsof >/dev/null 2>&1 && lsof -iTCP:"$p" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Port $p is already in use. Stop the other program or choose another port, e.g. WEB_PORT=3001 ./start-demo.sh" >&2
    exit 1
  fi
done

PIDS=()
cleanup() { for pid in "${PIDS[@]:-}"; do kill "$pid" 2>/dev/null || true; done; }
trap cleanup EXIT INT TERM

# 1) Backend API (settings from backend/.env; origins follow the chosen console port)
( cd backend && CORS_ORIGINS="$WEB" WEBAUTHN_ORIGINS="$WEB" exec "$UVICORN" app.main:app --host 127.0.0.1 --port "$API_PORT" ) &
PIDS+=($!)
printf 'Waiting for the backend at %s ' "$API"
for _ in $(seq 1 60); do
  if curl -s -m 2 -o /dev/null "$API/"; then echo "ready"; break; fi
  printf '.'; sleep 1
done

# 2) Data refresh: pulls /ui/data into frontend/src/lib/live-data.json now and every 5 minutes
( cd frontend && SAKSHYAM_API="$API" exec npm run -s sync-data -- --dataset "$DATASET" --weeks "$WEEKS" --watch 300 ) &
PIDS+=($!)

# 3) Console (dev mode, so refreshed data appears without a rebuild)
( cd frontend && NEXT_PUBLIC_SAKSHYAM_API="$API" exec ./node_modules/.bin/next dev -p "$WEB_PORT" ) &
PIDS+=($!)

cat <<EOF

Sakshyam is starting:
  Console : $WEB/login   (sign in as "Crime Analyst" to review alerts; Touch ID works for passkeys)
  API     : $API/docs
  Dataset : $DATASET ($WEEKS weeks). Every record shows its data label (MOCK / replayed / live).
  Check   : backend/.venv/bin/python backend/scripts/smoke_test.py --api $API --console $WEB
Press Ctrl+C to stop.
EOF
wait
