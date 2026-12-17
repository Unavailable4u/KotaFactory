#!/usr/bin/env bash
# Health check, then one tiny completion per model: prints OK or FAIL for each.
# Costs one request per model (Gemini allows 500 a day per project per model).
# Usage: bash ops/proxy/status.sh [--model TEXT] [--url URL]
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KOTA_HOME="${KOTA_HOME:-$HOME/kota}"
py="$KOTA_HOME/.venv-proxy/bin/python"
[[ -x "$py" ]] || py="$(command -v python3)"
exec "$py" "$here/status.py" "$@"
