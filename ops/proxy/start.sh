#!/usr/bin/env bash
# Start the LiteLLM proxy in the background on 127.0.0.1:4000.
# Usage: bash ops/proxy/start.sh [--disable cloudflare|gemini|groq[,..]]
#   --disable   replace that provider's keys by an invalid value, to watch the fallback work
# Variables: KOTA_HOME KOTA_RUNS KOTA_SECRETS RUN_LABEL (names the usage log folder, default dev),
#            KOTA_PROXY_PORT (default 4000)
set -euo pipefail

disable=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --disable) disable="${2:-}"; shift 2 ;;
    -h|--help) sed -n '2,6p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1 (try --help)" >&2; exit 2 ;;
  esac
done

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KOTA_HOME="${KOTA_HOME:-$HOME/kota}"
KOTA_RUNS="${KOTA_RUNS:-$HOME/kota-runs}"
KOTA_SECRETS="${KOTA_SECRETS:-$HOME/kota-secrets}"
RUN_LABEL="${RUN_LABEL:-dev}"
port="${KOTA_PROXY_PORT:-4000}"
state="$KOTA_RUNS/proxy"
venv="$KOTA_HOME/.venv-proxy"
pidfile="$state/proxy.pid"
log="$state/proxy.log"

fail() { echo "error: $*" >&2; exit 1; }

[[ -x "$venv/bin/python" ]] || fail "no proxy venv at $venv. Run: bash ops/proxy/install.sh"
[[ -f "$KOTA_SECRETS/litellm.config.yaml" ]] || fail "no config. Run: python ops/proxy/gen_config.py"
[[ -f "$KOTA_SECRETS/keys.env" ]] || fail "no key file at $KOTA_SECRETS/keys.env. Run: bash ops/keys/extract-from-minime.sh"
# refuse if the key file or its folder can be read by group or others
for p in "$KOTA_SECRETS/keys.env" "$KOTA_SECRETS"; do
  mode="$(stat -c %a "$p")"
  if (( (8#$mode & 8#077) != 0 )); then
    fail "$p has mode $mode (group or others can read it). Run: chmod $([[ -d $p ]] && echo 700 || echo 600) $p"
  fi
done

mkdir -p "$state"
if [[ -f "$pidfile" ]]; then
  old="$(cat "$pidfile")"
  if kill -0 "$old" 2>/dev/null && tr '\0' ' ' < "/proc/$old/cmdline" 2>/dev/null | grep -q run_proxy.py; then
    fail "the proxy is already running (pid $old). Stop it first: bash ops/proxy/stop.sh"
  fi
  rm -f "$pidfile"
fi
if (echo >"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
  fail "something is already listening on 127.0.0.1:$port"
fi

args=(--port "$port" --run-label "$RUN_LABEL")
[[ -n "$disable" ]] && args+=(--disable "$disable")
RUN_LABEL="$RUN_LABEL" KOTA_HOME="$KOTA_HOME" KOTA_RUNS="$KOTA_RUNS" KOTA_SECRETS="$KOTA_SECRETS" \
  setsid nohup "$venv/bin/python" "$here/run_proxy.py" "${args[@]}" >"$state/launcher.log" 2>&1 < /dev/null &
launcher=$!

echo "Starting the proxy (the first start takes up to a minute)..."
for i in $(seq 1 90); do
  sleep 1
  if (( i > 5 )) && ! kill -0 "$launcher" 2>/dev/null && [[ ! -f "$pidfile" ]]; then
    echo "error: the proxy stopped while starting." >&2
    cat "$state/launcher.log" >&2 || true
    tail -n 15 "$log" 2>/dev/null >&2 || true
    exit 1
  fi
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 "http://127.0.0.1:$port/health/liveliness" || true)"
  if [[ "$code" == "200" ]]; then
    echo "OK: proxy listening on http://127.0.0.1:$port (pid $(cat "$pidfile" 2>/dev/null || echo "$launcher"))"
    echo "Usage log: $KOTA_RUNS/$RUN_LABEL/proxy-usage.jsonl   Proxy log: $log"
    echo "Seats use base URL http://127.0.0.1:$port/v1 and the placeholder key local-seat-key."
    exit 0
  fi
done
echo "error: the proxy did not answer within 90 seconds. Last log lines:" >&2
tail -n 15 "$log" >&2 || true
exit 1
