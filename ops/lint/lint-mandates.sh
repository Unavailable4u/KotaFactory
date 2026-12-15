#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
KOTA_HOME="${KOTA_HOME:-$HOME/kota}"
KICKOFF="${KICKOFF:-$KOTA_HOME/starfield-buildathon-2026}"

exec python3 "$SCRIPT_DIR/lint_mandates.py" \
  --dir "$REPO_ROOT/mandates" \
  --kickoff "$KICKOFF" \
  "$@"
