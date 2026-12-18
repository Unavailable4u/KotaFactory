#!/usr/bin/env bash
# Check one stage folder of a run's result repository with the organizers' harness, into a NEW output folder.
#
#   bash ops/run/check-stage.sh <label> <stage> [--mode host|isolated] [--track exposure|toy]
#   bash ops/run/check-stage.sh <label> --all   [--track exposure|toy]      (see also check-all.sh)
#
# For humans and for practice. In the judged run only the verifier seat runs the check, with the exact command
# the dispatch gives it: nothing in the run may depend on this script.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  cat <<'EOF'
Usage: check-stage.sh <label> <stage 1-4> [--mode host|isolated] [--track exposure|toy]
       check-stage.sh <label> --all [--track exposure|toy]

Runs the harness for one stage folder of $KOTA_RUNS/<label>/result with the kickoff virtual environment:
  python -m harness run --track T --repo <result> --stage N --mode M --out <run>/checks/s<N>-<NN>
NN counts up by itself (s1-01, s1-02, ...), so every run keeps its own folder and the harness never has to
refuse an existing one. The full console log is saved next to it as s<N>-<NN>.console.log.
With --all it runs every stage folder (output all-<NN>/, summary.json inside) and defaults to isolated mode.

When the harness is done it prints a summary (pass rate per stage, failed checks, failing test files, names
only) and, as the LAST two lines, "highest contiguous stage" and "claimed stage". For stage-N/ you want
"claimed stage: N". The exit code is the harness's.

Defaults: track from run.json (or --track; a different --track than run.json is refused);
mode isolated for the exposure track, host for toy. Host mode is for iterating; run the final check isolated.

Read this before you worry:
  * A "stage N+1: fail" line in the output is EXPECTED. After stage N passes, the harness runs the next stage's
    suite as an overshoot check; a stage-N folder that also passes it claims nothing. Stage 4 has no such line.
  * `harness run` does NOT report the Exposure score (the 30% criterion; the held quarters are not in the
    package). A pass here is directional: the shipped checks are only part of the judging suite.
  * The harness builds the working tree of the result repository, not the last commit. Commit first.

Needs: Docker running, the kickoff clone in $KICKOFF, and its virtual environment ($KOTA_HOME/.venv).
Variables: KOTA_HOME (default ~/kota), KOTA_RUNS (default ~/kota-runs), KICKOFF (default
$KOTA_HOME/starfield-buildathon-2026), HARNESS_PYTHON (default $KOTA_HOME/.venv/bin/python).
EOF
}

label="" stage="" mode="" track="" all=0 npos=0
while (( $# )); do
  case "$1" in
    -h | --help) usage; exit 0 ;;
    --all) all=1 ;;
    --mode)
      shift
      [[ $# -gt 0 ]] || die "--mode needs host or isolated"
      mode="$1"
      ;;
    --track)
      shift
      [[ $# -gt 0 ]] || die "--track needs exposure or toy"
      track="$1"
      ;;
    -*) die "unknown option $1 (try --help)" ;;
    *)
      npos=$((npos + 1))
      if (( npos == 1 )); then label="$1"; elif (( npos == 2 )); then stage="$1"; else die "too many arguments: '$1' (try --help)"; fi
      ;;
  esac
  shift
done
[[ -n "$label" ]] || { usage >&2; exit 2; }
valid_label "$label" || die "label '$label' must be letters, digits, dot, dash or underscore (at most 64, not starting with a dot or dash)"
if (( all )); then
  [[ -z "$stage" ]] || die "--all checks every stage folder, so a stage number ('$stage') has nothing left to select"
else
  [[ -n "$stage" ]] || die "which stage? Give 1, 2, 3 or 4 (or --all)"
  [[ "$stage" =~ ^[1-4]$ ]] || die "stage must be 1, 2, 3 or 4, got '$stage'"
fi

run="$(run_dir "$label")"
result="$run/result"
[[ -d "$run" ]] || die "no run folder $run (create it with: bash ops/run/new-run.sh $label)"
[[ -d "$result/.git" ]] || die "$result is not a git repository"

# Track: run.json knows it. A different --track is almost certainly a typo, so refuse it.
recorded=""
if [[ -f "$run/run.json" ]]; then
  recorded="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("track",""))' "$run/run.json" 2> /dev/null || true)"
fi
if [[ -n "$track" && -n "$recorded" && "$track" != "$recorded" ]]; then
  die "run '$label' was created for track '$recorded', not '$track'"
fi
track="${track:-$recorded}"
if [[ -z "$track" ]]; then
  warn "no track in $run/run.json and no --track: using exposure"
  track="exposure"
fi
[[ "$track" == "exposure" || "$track" == "toy" ]] || die "track must be exposure or toy, got '$track'"

if [[ -z "$mode" ]]; then
  if (( all )) || [[ "$track" == "exposure" ]]; then mode="isolated"; else mode="host"; fi
fi
[[ "$mode" == "host" || "$mode" == "isolated" ]] || die "mode must be host or isolated, got '$mode'"

# What the run needs, found now and not in the middle of a build.
py="${HARNESS_PYTHON:-$KOTA_HOME/.venv/bin/python}"
[[ -x "$py" ]] || die "no Python at $py (the kickoff virtual environment). Set HARNESS_PYTHON or KOTA_HOME"
[[ -d "$KICKOFF/harness" ]] || die "no harness in $KICKOFF (the kickoff clone). Set KICKOFF or KOTA_HOME"
command -v docker > /dev/null 2>&1 || die "docker is not installed here: the harness builds every stage folder in a container"
docker info > /dev/null 2>&1 || die "Docker is installed but not answering. Start it, then run this again (nothing was created)"
if (( all )); then
  compgen -G "$result/stage-*/" > /dev/null || die "$result holds no stage-N/ folder yet"
  prefix="all"
else
  [[ -d "$result/stage-$stage" ]] || die "$result/stage-$stage does not exist yet (the seats create the stage folders)"
  prefix="s$stage"
fi
if [[ -n "$(git --no-optional-locks -C "$result" status --porcelain 2> /dev/null | head -n 1)" ]]; then
  warn "the result repository has uncommitted changes: the harness builds the working tree, not the last commit"
fi

# Next free NN for this prefix (folders and console logs both count, so nothing is ever reused).
checks="$run/checks"
mkdir -p "$checks"
last=0
shopt -s nullglob
for existing in "$checks/$prefix"-*; do
  name="${existing##*/}"
  name="${name%.console.log}"
  if [[ "$name" =~ ^${prefix}-([0-9]+)$ ]] && (( 10#${BASH_REMATCH[1]} > last )); then
    last=$((10#${BASH_REMATCH[1]}))
  fi
done
shopt -u nullglob
out="$checks/$prefix-$(printf '%02d' $((last + 1)))"
log="$out.console.log"

cmd=("$py" -m harness run --track "$track" --repo "$result")
if (( all )); then cmd+=(--all); else cmd+=(--stage "$stage"); fi
cmd+=(--mode "$mode" --out "$out")

echo "${C_BOLD}check${C_OFF}  run $label, $track, $( ((all)) && echo 'every stage folder' || echo "stage $stage" ), $mode mode"
echo "out    $out"
echo "log    $log"
echo

# Run from the kickoff clone (the harness is a package there), and keep its folder free of .pyc files.
set +e
(cd "$KICKOFF" && PYTHONDONTWRITEBYTECODE=1 "${cmd[@]}") 2>&1 | tee "$log"
code="${PIPESTATUS[0]}"
set -e

echo
echo "${C_BOLD}summary${C_OFF}"
report="$out/report.json"
if (( all )); then report="$out/summary.json"; fi
if [[ -f "$report" ]]; then
  python3 "$here/summarize-report.py" "$report" || warn "the summarizer could not read $report"
else
  warn "no report was written: the harness stopped before it began (exit $code). Read $log"
fi
echo
if (( ! all )) && (( stage < 4 )) && grep -qE "^  stage $((stage + 1)): " "$log"; then
  echo "note: the 'stage $((stage + 1)): ...' line above is the overshoot check, not a failure of this folder (a fail there is expected)."
fi
echo "note: the Exposure score is not part of this output."
echo "exit code of the harness: $code"
echo

# The lines that matter go last.
if (( all )); then
  matched="$(grep -E '^  stage-[0-9]/: |^summary: ' "$log" || true)"
  if [[ -n "$matched" ]]; then echo "$matched"; else echo "(the harness printed no per-folder lines; read $log)"; fi
else
  high="$(grep -E '^highest contiguous stage:' "$log" | tail -n 1 || true)"
  claim="$(grep -E '^claimed stage:' "$log" | tail -n 1 || true)"
  if [[ -n "$high" && -n "$claim" ]]; then
    echo "$high"
    echo "$claim"
  else
    echo "(the harness printed no 'highest contiguous stage' / 'claimed stage' lines; read $log)"
  fi
fi
exit "$code"
