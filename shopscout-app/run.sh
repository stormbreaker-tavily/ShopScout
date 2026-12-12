#!/usr/bin/env bash
# Start Shopfront Scout on http://localhost:8000
# SCOUT_DEMO=1 ./run.sh   -> replay data/fixtures/demo_run.json (no network needed)
# SCOUT_RECORD=1 ./run.sh -> record the next live run as the demo fixture
cd "$(dirname "$0")"
for f in .env ../.env; do [ -f "$f" ] && { set -a; . "$f"; set +a; break; }; done
PY=python3
for p in .venv/bin/python ../.venv/bin/python; do [ -x "$p" ] && { PY="$p"; break; }; done
exec "$PY" -m uvicorn app.main:app --port "${PORT:-8000}"
