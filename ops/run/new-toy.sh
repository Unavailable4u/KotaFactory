#!/usr/bin/env bash
# Create a toy-track run folder: the same as new-run.sh with --track toy.
#
#   bash ops/run/new-toy.sh <label>
#
# It does NOT copy the toy scaffold from the kickoff folder into stage-1/: the kickoff guide section that says
# how was not available when this was written. Copy it by hand as the guide says, after this script, and commit
# it in the result repository under your own identity.
set -euo pipefail
here="$(dirname "${BASH_SOURCE[0]}")"

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
fi
[[ $# -eq 1 ]] || { echo "usage: bash ops/run/new-toy.sh <label>" >&2; exit 2; }

bash "$here/new-run.sh" "$1" --track toy
echo
echo "Toy track: the scaffold is NOT copied. Put it into <result>/stage-1/ as the kickoff guide says, then commit."
