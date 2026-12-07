#!/usr/bin/env bash
# Start a local GeoQB API for demos and connect an agent to it.
#
# No Docker and no external database: the API runs on SQLite in demo/.data.
# Afterwards an MCP-capable agent started in the repository root (for example
# Claude Code) finds the GeoQB tools through the generated .mcp.json.
#
# Usage: demo/start.sh          start the API (if needed) and connect the agent
#        demo/start.sh stop     stop the API
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA="$ROOT/demo/.data"
PORT="${GEOQB_DEMO_PORT:-8000}"
API_URL="http://127.0.0.1:$PORT"
mkdir -p "$DATA"

if [ "${1:-}" = "stop" ]; then
  if [ -f "$DATA/api.pid" ] && kill "$(cat "$DATA/api.pid")" 2>/dev/null; then
    # Wait until the port is free, so that a start right after a stop works
    for _ in $(seq 1 20); do
      if ! kill -0 "$(cat "$DATA/api.pid")" 2>/dev/null; then break; fi
      sleep 0.5
    done
    echo "GeoQB API stopped."
  else
    echo "GeoQB API was not running."
  fi
  rm -f "$DATA/api.pid"
  exit 0
fi

# The API's pinned dependencies need Python 3.10 to 3.12 and the MCP server
# needs 3.10 or newer, so the demo needs 3.10 to 3.12.
PYTHON=""
for candidate in python3.12 python3.11 python3.10; do
  if command -v "$candidate" >/dev/null 2>&1; then PYTHON="$candidate"; break; fi
done
if [ -z "$PYTHON" ]; then
  echo "Python 3.10 to 3.12 is required, but none was found." >&2
  exit 1
fi

if [ ! -x "$ROOT/geoqb-api/.venv/bin/uvicorn" ]; then
  echo "Installing the API (first run only) ..."
  "$PYTHON" -m venv "$ROOT/geoqb-api/.venv"
  "$ROOT/geoqb-api/.venv/bin/pip" install -q -r "$ROOT/geoqb-api/requirements.txt"
fi

# The MCP server needs newer packages than the API, so it gets its own environment.
if [ ! -x "$ROOT/geoqb-mcp/.venv/bin/geoqb-mcp" ]; then
  echo "Installing the MCP server (first run only) ..."
  "$PYTHON" -m venv "$ROOT/geoqb-mcp/.venv"
  "$ROOT/geoqb-mcp/.venv/bin/pip" install -q -e "$ROOT/geoqb-mcp"
fi

if curl -fs "$API_URL/health" >/dev/null 2>&1; then
  echo "GeoQB API is already running at $API_URL."
else
  echo "Starting the GeoQB API at $API_URL ..."
  (
    cd "$ROOT/geoqb-api"
    # Local demo values only. Do not reuse them for a shared deployment.
    export SECRET_KEY="local-demo-secret-key-not-for-shared-use-0123456789"
    export DATABASE_URL="sqlite:///$DATA/geoqb-demo.db"
    export REDIS_URL="redis://localhost:6379/0"
    export TIGERGRAPH_HOST="localhost" TIGERGRAPH_USERNAME="unused" TIGERGRAPH_PASSWORD="unused"
    # Generous limits, so a demo does not stop at the free plan's quota.
    export FREE_PLAN_LAYER_LIMIT=500 FREE_PLAN_QUERY_LIMIT=100000
    nohup .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port "$PORT" \
      > "$DATA/api.log" 2>&1 &
    echo $! > "$DATA/api.pid"
  )
  for _ in $(seq 1 30); do
    if curl -fs "$API_URL/health" >/dev/null 2>&1; then break; fi
    sleep 1
  done
  if ! curl -fs "$API_URL/health" >/dev/null 2>&1; then
    echo "The API did not start. See $DATA/api.log" >&2
    exit 1
  fi
fi

"$ROOT/geoqb-api/.venv/bin/python" "$ROOT/demo/connect_agent.py" "$API_URL"
