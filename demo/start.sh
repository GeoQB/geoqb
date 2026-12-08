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
# The database, the log and the key in here are for you alone
mkdir -p "$DATA"
chmod 700 "$DATA"

# The process of the API this script started, if it is still running
api_pid() {
  local pid
  pid="$(cat "$DATA/api.pid" 2>/dev/null)" || return 0
  if ps -p "$pid" -o args= 2>/dev/null | grep -q "uvicorn app.main:app"; then
    echo "$pid"
  fi
}

# The port that process was started on
api_port() {
  ps -p "$1" -o args= 2>/dev/null | sed -n 's/.*--port \([0-9][0-9]*\).*/\1/p' || true
}

# On a stop the API answers no more requests, but it finishes the layer builds that
# are running or queued first. With slow Overpass servers that can take many minutes.
still_building() {
  echo "The GeoQB API (process $1) stopped answering but is still finishing layer" >&2
  echo "builds that were running or queued; it ends when they are done. Start it again" >&2
  echo "only after that; run 'demo/start.sh stop' again to see whether it has ended." >&2
  echo "To end it now: kill -9 $1" >&2
  echo "Layers it then leaves unfinished stay pending or processing; rebuild them." >&2
}

if [ "${1:-}" = "stop" ]; then
  PID="$(api_pid)"
  if [ -n "$PID" ] && kill "$PID" 2>/dev/null; then
    # Wait until the process has ended, so that a start right after a stop works
    for _ in $(seq 1 20); do
      if ! kill -0 "$PID" 2>/dev/null; then break; fi
      sleep 0.5
    done
    if kill -0 "$PID" 2>/dev/null; then
      still_building "$PID"
      exit 1
    fi
    echo "GeoQB API stopped."
  else
    echo "GeoQB API is not running."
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

# Packages are installed on the first run, and again when requirements.txt or
# pyproject.toml is newer than the last install, for example after a git pull. The
# API's packages are not changed under a running API, nor under a stopped one that is
# still finishing layer builds; that waits for the next start.
API_ENV="$ROOT/geoqb-api/.venv"
if [ ! -x "$API_ENV/bin/uvicorn" ]; then
  echo "Installing the API (first run only) ..."
  "$PYTHON" -m venv "$API_ENV"
  "$API_ENV/bin/pip" install -q -r "$ROOT/geoqb-api/requirements.txt"
  touch "$API_ENV/.installed"
elif [ "$ROOT/geoqb-api/requirements.txt" -nt "$API_ENV/.installed" ] \
  && [ -z "$(api_pid)" ] && ! curl -fs "$API_URL/health" >/dev/null 2>&1; then
  echo "Updating the API's packages to geoqb-api/requirements.txt ..."
  "$API_ENV/bin/pip" install -q -r "$ROOT/geoqb-api/requirements.txt"
  touch "$API_ENV/.installed"
fi

# The MCP server needs newer packages than the API, so it gets its own environment.
MCP_ENV="$ROOT/geoqb-mcp/.venv"
if [ ! -x "$MCP_ENV/bin/geoqb-mcp" ]; then
  echo "Installing the MCP server (first run only) ..."
  "$PYTHON" -m venv "$MCP_ENV"
  "$MCP_ENV/bin/pip" install -q -e "$ROOT/geoqb-mcp"
  touch "$MCP_ENV/.installed"
elif [ "$ROOT/geoqb-mcp/pyproject.toml" -nt "$MCP_ENV/.installed" ]; then
  echo "Updating the MCP server's packages to geoqb-mcp/pyproject.toml ..."
  "$MCP_ENV/bin/pip" install -q -e "$ROOT/geoqb-mcp"
  touch "$MCP_ENV/.installed"
fi

if curl -fs "$API_URL/health" >/dev/null 2>&1; then
  echo "GeoQB API is already running at $API_URL."
elif [ -n "$(api_pid)" ]; then
  # Only one API per database: a second one would race the first. The first may
  # answer on another port, or be stopped and still building layers.
  RUNNING_PID="$(api_pid)"
  RUNNING_PORT="$(api_port "$RUNNING_PID")"
  if [ -n "$RUNNING_PORT" ] && [ "$RUNNING_PORT" != "$PORT" ] \
    && curl -fs "http://127.0.0.1:$RUNNING_PORT/health" >/dev/null 2>&1; then
    echo "The GeoQB demo API (process $RUNNING_PID) already runs on this database at" >&2
    echo "http://127.0.0.1:$RUNNING_PORT. Use GEOQB_DEMO_PORT=$RUNNING_PORT, or run" >&2
    echo "'demo/start.sh stop' first to start it on port $PORT." >&2
    exit 1
  fi
  still_building "$RUNNING_PID"
  exit 1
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

# Make sure the demo login exists and matches the current credentials.
DATABASE_URL="sqlite:///$DATA/geoqb-demo.db" \
  "$ROOT/geoqb-api/.venv/bin/python" "$ROOT/demo/ensure_demo_user.py" \
  || echo "Warning: could not ensure the demo login." >&2

"$ROOT/geoqb-api/.venv/bin/python" "$ROOT/demo/connect_agent.py" "$API_URL"
