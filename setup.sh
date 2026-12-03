#!/usr/bin/env bash
# Sakshyam one-time setup for macOS (and Linux). Run from the project folder:   ./setup.sh
# Installs the backend (Python) and the console (Node), creates local settings with fresh random tokens,
# and fills the local database with the labelled MOCK demo data. Needs no keys and no internet after install.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(pwd)"

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }
fail() { printf '\n\033[31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

# ---- 1. Python 3.11+ (macOS's built-in python3 is too old) ----
PY=""
for c in python3.13 python3.12 python3.11 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    PY="$c"; break
  fi
done
[ -n "$PY" ] || fail "Python 3.11 or newer is needed. On a Mac:  brew install python@3.12   (then run ./setup.sh again)"
say "Python: $($PY --version)"

# ---- 2. Node 20.9+ ----
command -v node >/dev/null 2>&1 || fail "Node.js 20.9 or newer is needed. On a Mac:  brew install node@22   (then run ./setup.sh again)"
node -e 'const [a,b]=process.versions.node.split(".").map(Number); process.exit(a>20||(a===20&&b>=9)?0:1)' \
  || fail "Node.js $(node --version) is too old; 20.9 or newer is needed. On a Mac:  brew install node@22"
say "Node: $(node --version)"

# ---- 3. Backend virtual environment + packages (includes the trust pipeline from ./trust) ----
if [ ! -d backend/.venv ]; then
  say "Creating backend/.venv"
  "$PY" -m venv backend/.venv
fi
if [ -x backend/.venv/bin/python ]; then VPY="$ROOT/backend/.venv/bin/python"; else VPY="$ROOT/backend/.venv/Scripts/python.exe"; fi
say "Installing backend packages (a few minutes the first time)"
"$VPY" -m pip install --quiet --upgrade pip
( cd backend && "$VPY" -m pip install --quiet -r requirements.txt )

# ---- 4. Local settings (never overwrites an existing .env) ----
if [ ! -f backend/.env ]; then
  say "Creating backend/.env (local mode, fresh random tokens)"
  "$VPY" - <<'PYEOF'
import secrets, pathlib
pathlib.Path("backend/.env").write_text(f"""# Sakshyam backend settings (created by setup.sh). Never commit this file.
# Local mode: works offline with the labelled MOCK demo data. See HANDOFF_FOR_TEAMMATE.md to connect the team Supabase.
DATABASE_URL=
TRUST_MODE=local
BACKEND_STORE=local
LLM_ENABLED=false
# true = collect real news every 15 minutes (needs internet)
INGEST_ENABLED=false
INGEST_INTERVAL_MINUTES=15
CORS_ORIGINS=http://localhost:3000
WEBAUTHN_ORIGINS=http://localhost:3000
ADMIN_TOKEN={secrets.token_urlsafe(24)}
REVIEWER_TOKEN={secrets.token_urlsafe(24)}

# --- Optional: follow the team Supabase (ask Harishram B for the NEW service-role key) ---
# TRUST_MODE=mirror
# BACKEND_STORE=supabase
# SUPABASE_URL=https://qwoopzpfkeqwuqnqizjs.supabase.co
# SUPABASE_SERVICE_ROLE_KEY=
""", encoding="utf-8")
PYEOF
else
  say "backend/.env already exists: keeping it"
fi

if [ ! -f frontend/.env.local ]; then
  say "Creating frontend/.env.local"
  "$VPY" - <<'PYEOF'
import pathlib
env = dict(l.split("=", 1) for l in pathlib.Path("backend/.env").read_text(encoding="utf-8").splitlines()
           if "=" in l and not l.lstrip().startswith("#"))
pathlib.Path("frontend/.env.local").write_text(
    "# Console settings (created by setup.sh). NEXT_PUBLIC_* values are visible in the browser.\n"
    "NEXT_PUBLIC_SAKSHYAM_API=http://localhost:8000\n"
    f"NEXT_PUBLIC_REVIEWER_TOKEN={env.get('REVIEWER_TOKEN', '').strip()}\n"
    "# NEXT_PUBLIC_DATA_SOURCE=simulated   # in-browser generator, last-resort fallback\n", encoding="utf-8")
PYEOF
fi

# ---- 5. Console packages ----
say "Installing console packages (npm ci, about a minute)"
( cd frontend && npm ci --no-audit --no-fund )

# ---- 6. Demo data (local mode only; never touches Supabase) ----
if grep -qE '^TRUST_MODE=local' backend/.env && [ ! -f backend/sakshyam_dev.db ]; then
  say "Loading the labelled MOCK demo data"
  ( cd backend && "$VPY" -m scripts.seed_mock --reset >/dev/null )
fi

say "Setup complete. Start everything with:   ./start-demo.sh"
