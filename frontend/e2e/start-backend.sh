#!/usr/bin/env bash
# Starts the API for end-to-end tests: made-up market data (no network) and a
# throwaway SQLite database, so runs never touch real data or rate limits.
set -euo pipefail
cd "$(dirname "$0")/../../backend"
dir="$(mktemp -d)"
uvicorn=uvicorn
[ -x .venv/bin/uvicorn ] && uvicorn=.venv/bin/uvicorn
export DATA_PROVIDER=fake
export DATABASE_URL="sqlite:///$dir/e2e.db"
export REDIS_URL=""
export ENABLE_JOBS=true
export FINNHUB_API_KEY="" SEC_USER_AGENT="" FRED_API_KEY=""
"$uvicorn" app.main:app --host 127.0.0.1 --port "${E2E_API_PORT:-8765}" &
pid=$!
# Stop the server and delete the database when Playwright stops this script.
trap 'kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null; rm -rf "$dir"' EXIT INT TERM
wait "$pid"
