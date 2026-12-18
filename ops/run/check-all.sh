#!/usr/bin/env bash
# Check every stage folder of a run's result repository, isolated, into a NEW output folder (all-01, all-02, ...).
#
#   bash ops/run/check-all.sh <label> [--track exposure|toy]
#
# The same as: bash ops/run/check-stage.sh <label> --all --mode isolated
# For humans and for practice, like check-stage.sh. Its --help explains the output and what is expected.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

case "${1:-}" in
  -h | --help)
    cat <<'EOF'
Usage: check-all.sh <label> [--track exposure|toy]

Builds every stage-N/ folder of $KOTA_RUNS/<label>/result in isolated mode (internal network, no outbound access,
the way judging runs it) and reports which folders claim their stage. Output: <run>/checks/all-<NN>/ with
summary.json, and one stage-N/ folder with its own report.json for each stage folder. NN counts up by itself.

It ends with one line per folder ("stage-N/: claims stage N ...") and the summary path. A folder counts only if
every earlier folder does. `harness run` does not report the Exposure score. Each stage's own check shows an
expected "fail" line for the next stage's suite; see check-stage.sh --help.

For humans and for practice: in the judged run only the verifier seat runs checks, with the exact command from
the dispatch. A whole-submission run can take a long time; run it when nothing else is using the machine.
EOF
    exit 0
    ;;
  "") echo "usage: check-all.sh <label> [--track exposure|toy]   (try --help)" >&2; exit 2 ;;
esac
exec bash "$here/check-stage.sh" "$@" --all --mode isolated
