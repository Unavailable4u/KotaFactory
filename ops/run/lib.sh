#!/usr/bin/env bash
# Shared helpers for the scripts in ops/run/. Source it; it does nothing by itself.
#   source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
# Paths follow the rest of the kit: KOTA_HOME (default ~/kota), KOTA_RUNS (default ~/kota-runs),
# KICKOFF (default $KOTA_HOME/starfield-buildathon-2026).

KOTA_HOME="${KOTA_HOME:-$HOME/kota}"
KOTA_RUNS="${KOTA_RUNS:-$HOME/kota-runs}"
KICKOFF="${KICKOFF:-$KOTA_HOME/starfield-buildathon-2026}"
KIT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

if [[ -t 1 && -z "${NO_COLOR:-}" ]]; then
  C_RED=$'\033[31m' C_GREEN=$'\033[32m' C_YELLOW=$'\033[33m' C_BOLD=$'\033[1m' C_OFF=$'\033[0m'
else
  C_RED="" C_GREEN="" C_YELLOW="" C_BOLD="" C_OFF=""
fi

die() { printf '%serror:%s %s\n' "$C_RED" "$C_OFF" "$*" >&2; exit 1; }
warn() { printf '%swarn:%s %s\n' "$C_YELLOW" "$C_OFF" "$*" >&2; }
ok() { printf '%sok:%s %s\n' "$C_GREEN" "$C_OFF" "$*"; }

# A label becomes a folder name and part of a path given to seats: letters, digits, dot, dash, underscore.
valid_label() { [[ "$1" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]]; }

# Path of a run's folder: run_dir <label>
run_dir() { printf '%s/%s' "$KOTA_RUNS" "$1"; }
