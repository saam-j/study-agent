#!/usr/bin/env bash
# Starts Postgres, backend and frontend, runs the browser E2E test, then stops them.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
service postgresql start >/dev/null 2>&1
( cd "$ROOT/backend" && . .venv/bin/activate && exec uvicorn app.main:app --port 8000 > /tmp/api.log 2>&1 ) &
API=$!
( cd "$ROOT/frontend" && exec npm run start -- -p 3000 > /tmp/web.log 2>&1 ) &
WEB=$!
for i in $(seq 1 30); do curl -sf localhost:8000/health >/dev/null && curl -sf localhost:3000 >/dev/null && break; sleep 1; done
( cd "$ROOT" && backend/.venv/bin/python e2e/make_fixtures.py ) || exit 1
/usr/bin/python3 "$ROOT/e2e/phase1_e2e.py"; CODE=$?
echo "=== Phase 2 ==="
/usr/bin/python3 "$ROOT/e2e/phase2_e2e.py" || CODE=$?
kill $API $WEB 2>/dev/null; pkill -f "next start" 2>/dev/null; pkill -f "next-server" 2>/dev/null
exit $CODE
