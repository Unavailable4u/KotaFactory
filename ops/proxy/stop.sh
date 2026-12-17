#!/usr/bin/env bash
# Stop the proxy that start.sh started (by its pid file; nothing else is touched).
# Usage: bash ops/proxy/stop.sh
set -euo pipefail
[[ "${1:-}" == "--help" || "${1:-}" == "-h" ]] && { sed -n '2,3p' "$0" | sed 's/^# \{0,1\}//'; exit 0; }
KOTA_RUNS="${KOTA_RUNS:-$HOME/kota-runs}"
pidfile="$KOTA_RUNS/proxy/proxy.pid"
if [[ ! -f "$pidfile" ]]; then echo "The proxy is not running (no pid file)."; exit 0; fi
pid="$(cat "$pidfile")"
if ! kill -0 "$pid" 2>/dev/null || ! tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | grep -q run_proxy.py; then
  echo "The proxy is not running (stale pid file removed)."; rm -f "$pidfile"; exit 0
fi
kill -TERM "$pid"
for _ in $(seq 1 20); do
  kill -0 "$pid" 2>/dev/null || { rm -f "$pidfile"; echo "Proxy stopped."; exit 0; }
  sleep 1
done
kill -KILL "$pid" 2>/dev/null || true
pkill -KILL -P "$pid" 2>/dev/null || true
rm -f "$pidfile"
echo "Proxy stopped (forced)."
