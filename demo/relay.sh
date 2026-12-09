#!/usr/bin/env bash
#
# demo/relay.sh - build & start the GeoQB demo on this Mac and expose it through a
# reverse SSH tunnel to a public relay VM, so a remote colleague can reach it.
#
# Safe to re-run (idempotent): firewall rules are create-or-update, the VM tag and
# the GatewayPorts drop-in are set unconditionally, and `build` is just compose.
#
# No variables needed. After `git pull`, on the Mac that runs the demo (e.g. macpro2):
#
#   ./demo/relay.sh
#
# That single command does everything: prepare the relay (GatewayPorts, keepalive,
# firewall), build + start the demo, free any stale tunnel ports on the relay, open
# the reverse tunnel, and reconnect automatically if it drops (Ctrl-C stops it).
# Every setting below has a working default for the GeoQB relay, so you never pass
# RELAY_* or GEOQB_* yourself - they are optional overrides, not requirements.
#
# The demo's public URL is baked into the dashboard at build time (see
# demo/docker-compose.yml, GEOQB_PUBLIC_*), so this script sets it to the relay
# before building. The containers stay bound to 127.0.0.1; only the tunnel exposes them.
#
# Commands:
#   up (default)  prepare relay + build + start + free stale ports + keep tunnel up
#   build         build + start the demo only (no tunnel)
#   tunnel        run the reverse tunnel once in the foreground (frees stale ports first)
#   keep          keep the tunnel up, reconnecting on drop (demo must already be up)
#   free          free the relay's public ports if a stale tunnel is holding them
#   doctor        measure every hop (local demo, tunnel, firewall, relay, public) + verdict
#   autossh       run the tunnel via autossh over direct SSH (needs autossh installed)
#   setup-vm      relay prep only: GatewayPorts + keepalive + VPC & host firewall
#   status        container status + demo info
#   logs          follow the demo logs
#   down          stop the demo containers
#   url           print the public URL
#
# Overrides (all optional - the defaults target the GeoQB relay on GCP):
#   RELAY_VM RELAY_IP RELAY_ZONE RELAY_PROJECT RELAY_WEB_PORT RELAY_API_PORT RELAY_SRC_RANGE
#   RELAY_SSH_PORT  direct SSH port on the relay (default 2222; used only when RELAY_IAP is empty)
#   RELAY_IAP       reach the relay via `gcloud ... --tunnel-through-iap` (default on; set RELAY_IAP= for
#                   direct SSH). The GeoQB relay only authorises the gcloud key on the IAP (port 22) sshd.
#   GEOQB_WEB_PORT GEOQB_API_PORT  local demo ports (3000 / 8000; must match docker-compose)
set -euo pipefail

RELAY_VM="${RELAY_VM:-intelmac-relay}"
RELAY_IP="${RELAY_IP:-35.207.176.106}"
RELAY_ZONE="${RELAY_ZONE:-europe-west3-a}"
RELAY_PROJECT="${RELAY_PROJECT:-youtubeanalizer23}"
RELAY_WEB_PORT="${RELAY_WEB_PORT:-8080}"      # public port on the relay -> dashboard
RELAY_API_PORT="${RELAY_API_PORT:-8081}"      # public port on the relay -> API
RELAY_SRC_RANGE="${RELAY_SRC_RANGE:-0.0.0.0/0}"  # firewall source for the public ports
RELAY_FW_RULE="${RELAY_FW_RULE:-geoqb-demo-relay}"
RELAY_FW_TAG="${RELAY_FW_TAG:-geoqb-relay}"
RELAY_SSH_PORT="${RELAY_SSH_PORT:-2222}"
RELAY_IAP="${RELAY_IAP-1}"   # default on for the GeoQB relay; RELAY_IAP= forces direct SSH

export GEOQB_WEB_PORT="${GEOQB_WEB_PORT:-3000}"
export GEOQB_API_PORT="${GEOQB_API_PORT:-8000}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

WEB_URL="http://${RELAY_IP}:${RELAY_WEB_PORT}"
API_URL="http://${RELAY_IP}:${RELAY_API_PORT}"

log() { printf '\n\033[1;34m==>\033[0m %s\n' "$*"; }
die() { printf '\n\033[1;31mError:\033[0m %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "$1 not found. $2"; }

compose() { ( cd "$REPO_ROOT" && docker compose "$@" ); }

# gcloud ssh to the relay, honouring RELAY_IAP / RELAY_SSH_PORT. Extra args ($@)
# are passed through (a remote --command, or `-- -N -R ...` for the tunnel).
gssh() {
  if [ -n "$RELAY_IAP" ]; then
    gcloud compute ssh "$RELAY_VM" --zone="$RELAY_ZONE" --project="$RELAY_PROJECT" --tunnel-through-iap "$@"
  else
    gcloud compute ssh "$RELAY_VM" --zone="$RELAY_ZONE" --project="$RELAY_PROJECT" --ssh-flag="-p${RELAY_SSH_PORT}" "$@"
  fi
}

# Create or update a firewall rule - idempotent.
ensure_fw() {
  local rule="$1" ports="$2"
  if gcloud compute firewall-rules describe "$rule" --project="$RELAY_PROJECT" >/dev/null 2>&1; then
    # Re-assert target-tags too: a rule left targeting the wrong tag (or all
    # instances) is a classic reason external traffic is silently dropped.
    gcloud compute firewall-rules update "$rule" --project="$RELAY_PROJECT" \
      --rules="$ports" --source-ranges="$RELAY_SRC_RANGE" --target-tags="$RELAY_FW_TAG" >/dev/null
    echo "firewall '$rule' updated ($ports from $RELAY_SRC_RANGE, tag $RELAY_FW_TAG)"
  else
    gcloud compute firewall-rules create "$rule" --project="$RELAY_PROJECT" \
      --direction=INGRESS --action=ALLOW --rules="$ports" \
      --target-tags="$RELAY_FW_TAG" --source-ranges="$RELAY_SRC_RANGE" >/dev/null
    echo "firewall '$rule' created ($ports from $RELAY_SRC_RANGE, tag $RELAY_FW_TAG)"
  fi
}

# Free the relay's public ports if a previous tunnel session died without releasing
# them - the usual cause of "remote port forwarding failed for listen port ...".
# Runs on the relay over the same SSH path; best-effort, so a missing fuser or an
# unreachable relay is not fatal (the tunnel retry loop will catch up).
free_remote_ports() {
  log "Freeing any stale tunnel on relay ports ${RELAY_WEB_PORT}/${RELAY_API_PORT}"
  gssh --command="sudo fuser -k ${RELAY_WEB_PORT}/tcp ${RELAY_API_PORT}/tcp 2>/dev/null; true" >/dev/null 2>&1 \
    || echo "  (relay not reachable to free ports yet; the reconnect loop will retry)"
}

# ---- doctor: measure the whole path and say exactly where it breaks ---------
ok()   { printf '  \033[1;32m[OK]\033[0m   %s\n' "$*"; }
bad()  { printf '  \033[1;31m[FAIL]\033[0m %s\n' "$*"; }
info() { printf '       %s\n' "$*"; }
hcode(){ local c; c=$(curl -sS -o /dev/null --max-time "${2:-8}" -w '%{http_code}' "$1" 2>/dev/null || true); printf '%s' "${c:-000}"; }

# Remote one-liner: ports substituted locally so there is nothing to escape.
doctor_remote() {
  local web="$RELAY_WEB_PORT" api="$RELAY_API_PORT"
  printf '%s' \
"echo '== listen =='; sudo ss -tlnp 2>/dev/null | grep -E ':${web}|:${api}' || echo NONE; echo '== gatewayports =='; sudo sshd -T 2>/dev/null | grep -i gatewayports; echo -n '== relay->api(tunnel) =='; curl -sS --max-time 8 -o /dev/null -w ' %{http_code}\n' http://localhost:${api}/health || echo ' FAIL'; echo -n '== relay->web(tunnel) =='; curl -sS --max-time 8 -o /dev/null -w ' %{http_code}\n' http://localhost:${web}/ || echo ' FAIL'; echo '== ufw =='; sudo ufw status 2>/dev/null | grep -Ei 'status|${web}|${api}' || echo 'inactive/none'; echo '== iptables INPUT =='; sudo iptables -S INPUT 2>/dev/null | grep -E '${web}|${api}' || echo 'no explicit rule (default ACCEPT)'"
}

doctor() {
  need gcloud "Install the Google Cloud CLI and run: gcloud auth login"
  printf '\n\033[1mGeoQB relay doctor\033[0m  relay=%s  public %s/%s -> local %s/%s\n' \
    "$RELAY_IP" "$RELAY_WEB_PORT" "$RELAY_API_PORT" "$GEOQB_WEB_PORT" "$GEOQB_API_PORT"

  log "[1] Local demo on this Mac"
  local capi cweb
  capi=$(hcode "http://localhost:${GEOQB_API_PORT}/health")
  cweb=$(hcode "http://localhost:${GEOQB_WEB_PORT}/")
  [ "$capi" = 200 ] && ok "API  localhost:${GEOQB_API_PORT}/health -> $capi" \
                     || bad "API  localhost:${GEOQB_API_PORT}/health -> $capi  (start it: $0 build)"
  case "$cweb" in 2??|3??) ok "web  localhost:${GEOQB_WEB_PORT}/ -> $cweb" ;; *) bad "web  localhost:${GEOQB_WEB_PORT}/ -> $cweb" ;; esac

  log "[2] Reverse-tunnel process on this Mac"
  if pgrep -f "${RELAY_WEB_PORT}:localhost:${GEOQB_WEB_PORT}" >/dev/null 2>&1; then
    ok "ssh -R ${RELAY_WEB_PORT}/${RELAY_API_PORT} is running (pid $(pgrep -f "${RELAY_WEB_PORT}:localhost:${GEOQB_WEB_PORT}" | tr '\n' ' '))"
  else
    bad "no 'ssh -R ${RELAY_WEB_PORT}:...' process -> start it in another terminal: $0  (or: $0 keep)"
  fi

  log "[3] VPC firewall '$RELAY_FW_RULE' + VM network tag"
  if gcloud compute firewall-rules describe "$RELAY_FW_RULE" --project="$RELAY_PROJECT" \
       --format='yaml(allowed,sourceRanges,targetTags,disabled)' 2>/dev/null | sed 's/^/       /'; then :; \
  else bad "rule '$RELAY_FW_RULE' not found  (run: $0 setup-vm)"; fi
  local tags
  tags=$(gcloud compute instances describe "$RELAY_VM" --zone="$RELAY_ZONE" --project="$RELAY_PROJECT" \
           --format='value(tags.items.list())' 2>/dev/null || true)
  case ",$tags," in
    *",$RELAY_FW_TAG,"*) ok "VM carries tag '$RELAY_FW_TAG' (tags: ${tags:-none})" ;;
    *) bad "VM is MISSING tag '$RELAY_FW_TAG' (tags: ${tags:-none}) -> rule can't match  (run: $0 setup-vm)" ;;
  esac

  log "[4-6] On the relay: listener bind, GatewayPorts, host firewall, tunnel back to this Mac"
  gssh --command="$(doctor_remote)" 2>/dev/null | sed 's/^/       /' \
    || bad "could not SSH to the relay (check gcloud auth / IAP)"

  log "[7] Public ingress from THIS Mac (subject to this Mac's outbound network)"
  local papi
  papi=$(hcode "http://${RELAY_IP}:${RELAY_API_PORT}/health" 15)
  [ "$papi" = 200 ] && ok "http://${RELAY_IP}:${RELAY_API_PORT}/health -> 200  (public access works!)" \
                    || bad "http://${RELAY_IP}:${RELAY_API_PORT}/health -> $papi"

  printf '\n\033[1mHow to read this\033[0m\n'
  info "- [1]-[6] OK but [7] FAIL      -> relay is healthy; THIS Mac's network blocks outbound ${RELAY_WEB_PORT}/${RELAY_API_PORT}."
  info "                                 Eric on another network still works. Confirm on your PHONE via CELLULAR:"
  info "                                 ${WEB_URL}"
  info "- 'relay->api(tunnel)' not 200 -> the tunnel isn't forwarding; make sure '$0' is running (see [2])."
  info "- 'listen' shows 127.0.0.1 only-> GatewayPorts not in effect; re-run '$0 setup-vm', then restart the tunnel."
  info "- [3] rule/tag wrong           -> re-run '$0 setup-vm' (now also re-asserts the target tag)."
  printf '\n'
}

wait_health() {
  log "Waiting for the API (http://localhost:${GEOQB_API_PORT}/health)"
  local i
  for i in $(seq 1 90); do
    curl -fsS "http://localhost:${GEOQB_API_PORT}/health" >/dev/null 2>&1 && { echo "API is healthy."; return 0; }
    sleep 2
  done
  die "API did not become healthy in time. Inspect: $0 logs"
}

build_and_start() {
  need docker "Install Docker Desktop and start it."
  docker info >/dev/null 2>&1 || die "Docker is not running. Start Docker Desktop and retry."
  log "Building & starting the demo with public URL $WEB_URL"
  ( cd "$REPO_ROOT" && GEOQB_PUBLIC_WEB_URL="$WEB_URL" GEOQB_PUBLIC_API_URL="$API_URL" \
      docker compose up -d --build )
  wait_health
  compose ps
}

# The remote one-liner for setup-vm: ports are substituted here so there are no
# remote shell variables to escape. Idempotent (tee overwrites, ufw/iptables checked).
vm_setup_remote() {
  local web="$RELAY_WEB_PORT" api="$RELAY_API_PORT"
  printf '%s' \
"printf 'GatewayPorts yes\nClientAliveInterval 30\nClientAliveCountMax 3\n' | sudo tee /etc/ssh/sshd_config.d/10-geoqb-relay.conf >/dev/null && (sudo systemctl reload ssh 2>/dev/null || sudo systemctl reload sshd) && if command -v ufw >/dev/null 2>&1 && sudo ufw status 2>/dev/null | grep -qi active; then sudo ufw allow ${web}/tcp && sudo ufw allow ${api}/tcp; elif command -v iptables >/dev/null 2>&1; then sudo iptables -C INPUT -p tcp --dport ${web} -j ACCEPT 2>/dev/null || sudo iptables -I INPUT -p tcp --dport ${web} -j ACCEPT; sudo iptables -C INPUT -p tcp --dport ${api} -j ACCEPT 2>/dev/null || sudo iptables -I INPUT -p tcp --dport ${api} -j ACCEPT; fi; echo -n 'sshd: ' && sudo sshd -T | grep -iE '^(gatewayports|clientaliveinterval)'"
}

setup_vm() {
  need gcloud "Install the Google Cloud CLI and run: gcloud auth login"
  log "Tagging $RELAY_VM with '$RELAY_FW_TAG' (idempotent)"
  gcloud compute instances add-tags "$RELAY_VM" --zone="$RELAY_ZONE" --project="$RELAY_PROJECT" --tags="$RELAY_FW_TAG"
  log "VPC firewall for the public ports ${RELAY_WEB_PORT}/${RELAY_API_PORT} (idempotent)"
  ensure_fw "$RELAY_FW_RULE" "tcp:${RELAY_WEB_PORT},tcp:${RELAY_API_PORT}"
  log "On the relay: GatewayPorts + keepalive + host firewall (via SSH :${RELAY_SSH_PORT}${RELAY_IAP:+ / IAP})"
  gssh --command="$(vm_setup_remote)"
  log "Relay prepared: GatewayPorts, keepalive, VPC + host firewall for ${RELAY_WEB_PORT}/${RELAY_API_PORT}."
}

run_tunnel() {
  need gcloud "Install the Google Cloud CLI and run: gcloud auth login"
  log "Reverse tunnel: ${RELAY_IP}:${RELAY_WEB_PORT}->local:${GEOQB_WEB_PORT}, ${RELAY_IP}:${RELAY_API_PORT}->local:${GEOQB_API_PORT}"
  echo "Ctrl-C ends the tunnel; the demo containers keep running."
  gssh -- -N -o ServerAliveInterval=30 -o ExitOnForwardFailure=yes \
    -R "${RELAY_WEB_PORT}:localhost:${GEOQB_WEB_PORT}" \
    -R "${RELAY_API_PORT}:localhost:${GEOQB_API_PORT}"
}

run_autossh() {
  need autossh "Install it (brew install autossh) or use: $0 tunnel"
  need gcloud "Install the Google Cloud CLI and run: gcloud auth login"
  local user="${RELAY_SSH_USER:-$(whoami)}"
  local key="${RELAY_SSH_KEY:-$HOME/.ssh/google_compute_engine}"
  log "Persistent tunnel via autossh to ${user}@${RELAY_IP}:${RELAY_SSH_PORT} (key: $key)"
  AUTOSSH_GATETIME=0 autossh -M 0 -N -p "$RELAY_SSH_PORT" \
    -o ServerAliveInterval=30 -o ServerAliveCountMax=3 -o ExitOnForwardFailure=yes \
    -i "$key" \
    -R "${RELAY_WEB_PORT}:localhost:${GEOQB_WEB_PORT}" \
    -R "${RELAY_API_PORT}:localhost:${GEOQB_API_PORT}" \
    "${user}@${RELAY_IP}"
}

# keep_tunnel runs the reverse tunnel and reconnects when it drops, using the same
# gssh path (IAP or direct). ssh-add your key first to avoid passphrase prompts.
keep_tunnel() {
  trap 'printf "\n"; log "Stopped."; exit 0' INT
  log "Persistent tunnel (reconnects on drop; Ctrl-C to stop)."
  echo "Tip: 'ssh-add --apple-use-keychain ~/.ssh/google_compute_engine' once avoids passphrase prompts."
  while true; do
    free_remote_ports
    run_tunnel || true
    log "Tunnel ended; reconnecting in 5s..."
    sleep 5
  done
}

summary() {
  printf '\n\033[1;32mDemo is exposed via the relay.\033[0m\n'
  printf '  Public dashboard : %s   (login pre-filled: demo@geoqb.io / demodemo)\n' "$WEB_URL"
  printf '  Public API       : %s\n' "$API_URL"
  printf '  (http = clear-text login over the network; fine for the public demo account)\n'
}

case "${1:-up}" in
  up)       setup_vm; build_and_start; summary; keep_tunnel ;;
  build)    build_and_start; summary ;;
  tunnel)   free_remote_ports; run_tunnel ;;
  keep)     keep_tunnel ;;
  free)     free_remote_ports ;;
  autossh)  run_autossh ;;
  setup-vm) setup_vm; log "Relay ready. Now start the demo and tunnel with: $0" ;;
  doctor)   doctor ;;
  status)   compose ps; docker exec geoqb-demo geoqb-demo info || true ;;
  logs)     compose logs -f ;;
  down)     compose down ;;
  url)      echo "$WEB_URL" ;;
  *)        die "Unknown command '${1:-}' (use: up | build | tunnel | keep | free | doctor | autossh | setup-vm | status | logs | down | url)" ;;
esac
