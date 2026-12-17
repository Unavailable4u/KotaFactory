#!/usr/bin/env bash
# Install the pinned LiteLLM proxy into its own venv: $KOTA_HOME/.venv-proxy
# Usage: bash ops/proxy/install.sh        (safe to run again)
set -euo pipefail

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  sed -n '2,3p' "$0" | sed 's/^# \{0,1\}//'
  echo "Variables: KOTA_HOME (default ~/kota). Versions are pinned in ops/proxy/requirements.txt."
  exit 0
fi

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KOTA_HOME="${KOTA_HOME:-$HOME/kota}"
venv="$KOTA_HOME/.venv-proxy"

py=""
for cand in "$KOTA_HOME/.venv/bin/python" python3.12 python3; do
  if command -v "$cand" >/dev/null 2>&1; then py="$(command -v "$cand")"; break; fi
done
[[ -n "$py" ]] || { echo "error: no python found. Run bash ops/platform/setup-wsl.sh first." >&2; exit 1; }
echo "Using $("$py" --version 2>&1) from $py"

if [[ ! -x "$venv/bin/python" ]]; then
  mkdir -p "$KOTA_HOME"
  "$py" -m venv "$venv" || { echo "error: could not create $venv. On Ubuntu try: sudo apt install python3-venv" >&2; exit 1; }
  echo "Created $venv"
fi

echo "Installing the pinned packages (a few minutes the first time)..."
"$venv/bin/python" -m pip install --quiet --disable-pip-version-check -r "$here/requirements.txt"
"$venv/bin/python" -m pip freeze > "$venv/freeze.txt"

got="$("$venv/bin/python" -c 'import importlib.metadata as m; print(m.version("litellm"))')"
want="$(sed -n 's/^litellm\[proxy\]==\(.*\)$/\1/p' "$here/requirements.txt")"
[[ "$got" == "$want" ]] || { echo "error: litellm $got installed, expected $want" >&2; exit 1; }

PYTHONPATH="$here" "$venv/bin/python" -c 'import kota_usage; print("usage callback loads")'
echo "OK: litellm $got in $venv (full package list: $venv/freeze.txt)"
echo "Next: python ops/proxy/gen_config.py, then bash ops/proxy/start.sh"
