#!/usr/bin/env bash
#
# demo/relay.sh - build & start the GeoQB demo locally and hand it to the Private
# Connectivity Layer (PCL) host connector.
#
# THIN WRAPPER by design. It does NOT open public ports, run SSH, manage firewalls,
# set GatewayPorts, or handle credentials. PCL owns identity, invitation, transport,
# gateway and revocation (see demo/ARCHITECTURE-relay.md and the PCL spec, sect. 20).
# The demo stays bound to 127.0.0.1; the PCL host connector dials OUT to the PCL
# relay and exposes the single same-origin `web` endpoint. The dashboard is built
# same-origin (no absolute API URL), so one tunnelled endpoint is enough.
#
# Usage (no variables needed), on the host that runs the demo:
#   ./demo/relay.sh            # build + start the same-origin demo, then hand off to
#                              #   `pcl host-private` if the host profile is provisioned
#   ./demo/relay.sh demo       # only build + start the local same-origin demo
#   ./demo/relay.sh host       # only hand off to the PCL host connector
#   ./demo/relay.sh diagnose   # local, read-only checks (demo health + PCL readiness)
#   ./demo/relay.sh status | logs | down
#
# For a customer (e.g. Eric) the entry point is the PCL CLIENT program, not this
# script and not a bash/OpenSSH setup.
#
# Overrides (optional): GEOQB_WEB_PORT (3000), GEOQB_API_PORT (8000) for the local
# loopback ports; PCL_BIN and PCL_STATE for the PCL host connector and its profile.
set -euo pipefail

# Local demo ports, loopback only. Must match demo/docker-compose.yml.
export GEOQB_WEB_PORT="${GEOQB_WEB_PORT:-3000}"
export GEOQB_API_PORT="${GEOQB_API_PORT:-8000}"

# PCL host connector, as PCL installs/provisions it.
PCL_BIN="${PCL_BIN:-pcl}"
PCL_STATE="${PCL_STATE:-$HOME/Library/Application Support/PCL/hosts/geoqb-macpro2}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

log()  { printf '\n\033[1;34m==>\033[0m %s\n' "$*"; }
ok()   { printf '  \033[1;32m[OK]\033[0m   %s\n' "$*"; }
warn() { printf '  \033[1;33m[..]\033[0m   %s\n' "$*"; }
die()  { printf '\n\033[1;31mError:\033[0m %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "$1 not found. $2"; }
compose() { ( cd "$REPO_ROOT" && docker compose "$@" ); }

build_and_start() {
  need docker "Install Docker Desktop and start it."
  docker info >/dev/null 2>&1 || die "Docker is not running. Start Docker Desktop and retry."
  log "Building & starting the GeoQB demo (same-origin, bound to 127.0.0.1)"
  # Deliberately NOT setting GEOQB_PUBLIC_API_URL: that would bake an absolute API
  # address into the dashboard and defeat same-origin. The web proxies to the API
  # server-side (demo/docker-compose.yml, GEOQB_API_INTERNAL).
  ( cd "$REPO_ROOT" && docker compose up -d --build )
  wait_health
  compose ps
}

wait_health() {
  log "Waiting for the API (http://localhost:${GEOQB_API_PORT}/health)"
  local i
  for i in $(seq 1 90); do
    curl -fsS "http://localhost:${GEOQB_API_PORT}/health" >/dev/null 2>&1 && { ok "API healthy"; return 0; }
    sleep 2
  done
  die "API did not become healthy in time. Inspect: $0 logs"
}

find_pcl() {
  if command -v "$PCL_BIN" >/dev/null 2>&1; then command -v "$PCL_BIN"; return 0; fi
  local mac="$HOME/Library/Application Support/PCL/bin/pcl"
  [ -x "$mac" ] && { printf '%s' "$mac"; return 0; }
  return 1
}

# True if a PCL host connector is already running. PCL may keep one alive itself
# (a launchd agent dev.pcl.host.<instance> that it installs on host-apply), in which
# case the demo is already exposed and starting a second host-private just collides
# on its local gateway port. Checked before any handoff.
connector_running() {
  command -v launchctl >/dev/null 2>&1 && launchctl list 2>/dev/null | grep -qi 'pcl\.host' && return 0
  pgrep -f 'host-private' >/dev/null 2>&1 && return 0
  return 1
}

remote_not_ready() {
  printf '\n\033[1;33mApp is running LOCALLY only - the remote PCL channel is NOT ready.\033[0m\n'
  printf '  reason : %s\n' "$1"
  printf '  local  : http://localhost:%s  (same-origin; login pre-filled)\n' "$GEOQB_WEB_PORT"
  printf '  remote : reachable only once the PCL host connector is provisioned (profile + key).\n'
  printf '           PCL owns identity, keys and transport; a customer connects with the PCL\n'
  printf '           client program - not this script, not SSH. See demo/ARCHITECTURE-relay.md.\n'
}

start_pcl_host() {
  local bin
  if connector_running; then
    printf '\n\033[1;32mPCL host connector already running (managed) - not starting a second.\033[0m\n'
    printf '  A host-private connector is already active (e.g. launchd agent dev.pcl.host.*),\n'
    printf '  so the demo is already exposed through PCL; a second one would only collide.\n'
    printf '  Inspect : launchctl list | grep pcl   ·   lsof -nP -iTCP -sTCP:ESTABLISHED | grep -i pcl\n'
    printf '  App only: %s demo\n' "$0"
    return 0
  fi
  if ! bin="$(find_pcl)"; then
    remote_not_ready "PCL host connector ('pcl') is not installed"
    return 0
  fi
  if [ ! -d "$PCL_STATE" ]; then
    remote_not_ready "PCL host profile not provisioned (state dir missing: $PCL_STATE)"
    return 0
  fi
  log "Handing off to the PCL host connector: $bin host-private --state \"$PCL_STATE\""
  # Not exec: if the connector exits (e.g. profile or key access not ready) we surface
  # that and leave the local demo running, instead of silently dropping the shell.
  if ! "$bin" host-private --state "$PCL_STATE"; then
    remote_not_ready "PCL host connector exited (profile or key access not ready)"
    return 0
  fi
}

# LOCAL, READ-ONLY diagnosis. No gcloud, no SSH, no firewall - PCL owns the remote side.
diagnose() {
  log "Local diagnosis (read-only)"
  if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then ok "docker running"; else warn "docker not running"; fi
  local capi cweb copenapi
  capi=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "http://localhost:${GEOQB_API_PORT}/health" 2>/dev/null || echo 000)
  [ "$capi" = 200 ] && ok "API  localhost:${GEOQB_API_PORT}/health -> 200" || warn "API  localhost:${GEOQB_API_PORT}/health -> $capi (start: $0 demo)"
  cweb=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "http://localhost:${GEOQB_WEB_PORT}/" 2>/dev/null || echo 000)
  case "$cweb" in 2??|3??) ok "web  localhost:${GEOQB_WEB_PORT}/ -> $cweb" ;; *) warn "web  localhost:${GEOQB_WEB_PORT}/ -> $cweb" ;; esac
  copenapi=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "http://localhost:${GEOQB_WEB_PORT}/openapi.json" 2>/dev/null || echo 000)
  [ "$copenapi" = 200 ] && ok "same-origin proxy  /openapi.json -> 200" || warn "same-origin proxy  /openapi.json -> $copenapi"
  if find_pcl >/dev/null 2>&1; then
    ok "PCL binary found ($(find_pcl))"
    if [ -d "$PCL_STATE" ]; then ok "PCL host profile present ($PCL_STATE)"; else warn "PCL host profile NOT provisioned ($PCL_STATE) - remote channel not ready"; fi
  else
    warn "PCL binary not installed - remote channel not ready (local demo only)"
  fi
  if connector_running; then ok "PCL host connector already running (managed) - link active"; else warn "no running host connector (start it / let PCL's launchd agent run)"; fi
}

case "${1:-up}" in
  up)        build_and_start; start_pcl_host ;;
  demo)      build_and_start; log "Local demo up at http://localhost:${GEOQB_WEB_PORT} (same-origin, login pre-filled)." ;;
  host)      start_pcl_host ;;
  diagnose)  diagnose ;;
  status)    compose ps; docker exec geoqb-demo geoqb-demo info || true ;;
  logs)      compose logs -f ;;
  down)      compose down ;;
  *)         die "Unknown command '${1:-}' (use: up | demo | host | diagnose | status | logs | down)" ;;
esac
