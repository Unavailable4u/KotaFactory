#!/usr/bin/env bash
# What to run after the judged run: every stage folder checked the way judging runs it, the offline repository check,
# the leak scan, and the list of things still to do by hand.
#
#   bash ops/run/post-run.sh <label> [--no-build]
#
# Read-only on the result repository: it never writes into it or into any stage-N/ folder. The checks write only
# to <run>/checks/. Do NOT touch the stage folders before you run it.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  cat <<'EOF'
Usage: post-run.sh <label> [--no-build]

Steps, in this order (each one runs even if an earlier one failed; exit code 1 if any step is FAIL):
  1  check-all.sh <label>      builds every stage-N/ folder in isolated mode into checks/all-<NN>/ (slow: it is the
                               organizers' run of the whole submission). PASS when every stage folder claims its stage.
  2  harness check             python -m harness check <result> --track <track>: layout, mandates, room log, credential
                               shapes, offline. Until the submission files are written (README.md, FACTORY.md,
                               usage.json) it lists them: those lines are expected, not a defect of the run.
  3  leak scan                 ops/tools/scan-leaks.py on the result repository (room.json is in it when you saved it
                               there) and on any room*.json found in the run folder. FAIL when the scanner is not
                               installed (patch P-A08) or reports anything. It prints names, never values.
  4  to do                     the unchecked items of docs/11-SUBMISSION-CHECKLIST.md, with what steps 1 to 3 found.

--no-build skips step 1 and reads the newest checks/all-<NN>/summary.json instead (steps 2 to 4 are quick, so run
them again after a fix without rebuilding everything).

For humans: the judged run itself never depends on this script.
Variables: KOTA_HOME (default ~/kota), KOTA_RUNS (default ~/kota-runs), KICKOFF, HARNESS_PYTHON
(default $KOTA_HOME/.venv/bin/python).
EOF
}

label="" build=1
while (( $# )); do
  case "$1" in
    -h | --help) usage; exit 0 ;;
    --no-build) build=0 ;;
    -*) die "unknown option $1 (try --help)" ;;
    *)
      [[ -z "$label" ]] || die "only one label, got '$label' and '$1'"
      label="$1"
      ;;
  esac
  shift
done
[[ -n "$label" ]] || { usage >&2; exit 2; }
valid_label "$label" || die "label '$label' must be letters, digits, dot, dash or underscore (at most 64, not starting with a dot or dash)"

run="$(run_dir "$label")"
result="$run/result"
[[ -d "$run" ]] || die "no run folder $run (create it with: bash ops/run/new-run.sh $label)"
[[ -d "$result/.git" ]] || die "$result is not a git repository"

track=""
if [[ -f "$run/run.json" ]]; then
  track="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1])).get("track",""))' "$run/run.json" 2> /dev/null || true)"
fi
if [[ -z "$track" ]]; then
  warn "no track in $run/run.json: using exposure"
  track="exposure"
fi
[[ "$track" == "exposure" || "$track" == "toy" ]] || die "track must be exposure or toy, got '$track'"
py="${HARNESS_PYTHON:-$KOTA_HOME/.venv/bin/python}"

fails=0
build_status="not run" check_status="not run" leak_status="not run"
row() { # status name detail
  local status="$1" name="$2" detail="${3:-}" color=""
  case "$status" in
    PASS) color="$C_GREEN" ;;
    FAIL) color="$C_RED"; fails=$((fails + 1)) ;;
    WARN) color="$C_YELLOW" ;;
  esac
  printf '%s%-4s%s  %-22s  %s\n' "$color" "$status" "$C_OFF" "$name" "$detail"
}
indent() { sed 's/^/      /'; }
last_line() { printf '%s\n' "$1" | awk 'NF { line = $0 } END { print substr(line, 1, 160) }'; }

# Newest checks/all-<NN>/ folder that holds a summary.json (empty when there is none).
newest_all() {
  local best="" bestn=-1 d n
  shopt -s nullglob
  for d in "$run/checks"/all-*/; do
    d="${d%/}"
    n="${d##*/all-}"
    [[ "$n" =~ ^[0-9]+$ && -f "$d/summary.json" ]] || continue
    if (( 10#$n > bestn )); then best="$d"; bestn=$((10#$n)); fi
  done
  shopt -u nullglob
  printf '%s' "$best"
}

echo "${C_BOLD}post-run${C_OFF}  run $label ($track), $(date '+%Y-%m-%d %H:%M %Z')"
echo "Do not touch the stage folders. This script writes only into $run/checks/."
echo

# ---------------------------------------------------------------------------------------------- 1. every stage folder
echo "${C_BOLD}1. check-all${C_OFF}"
all_code=0
before="$(newest_all)"
if (( build )); then
  set +e
  bash "$here/check-all.sh" "$label"
  all_code=$?
  set -e
  echo
fi
summary_dir="$(newest_all)"
# A run that wrote no summary must not be answered with the summary of an earlier run.
if (( build )) && [[ "$summary_dir" == "$before" ]]; then summary_dir=""; fi
if [[ -z "$summary_dir" ]]; then
  if (( build )); then
    row FAIL "stage chain" "check-all.sh exit $all_code and it wrote no new checks/all-<NN>/summary.json. Read the output above"
  else
    row FAIL "stage chain" "no checks/all-<NN>/summary.json to read: run without --no-build first"
  fi
  build_status="FAIL: no summary"
else
  chain="$(python3 -I - "$summary_dir/summary.json" << 'PY' 2> /dev/null || true
import json
import sys

try:
    body = json.load(open(sys.argv[1], encoding="utf-8"))
    folders = body["folders"]
except (OSError, ValueError, KeyError):
    print("UNREADABLE")
    raise SystemExit
present = sorted(folders)  # stage numbers are the strings "1" to "4"
bad = []
for stage in present:
    folder = folders[stage]
    if folder.get("claimed"):
        continue
    if folder.get("overshoot"):
        bad.append(f"stage-{stage}/ holds a stage {folder['overshoot']} answer, so it claims nothing")
    else:
        bad.append(f"stage-{stage}/ does not claim its stage")
if not present:
    print("EMPTY")
elif bad:
    print("BROKEN\t" + "; ".join(bad))
else:
    print("OK\t" + ", ".join(f"stage-{s}/" for s in present))
PY
)"
  case "$chain" in
    OK*)
      row PASS "stage chain" "every folder claims its stage: ${chain#OK$'\t'} (${summary_dir#"$run"/})"
      build_status="PASS"
      ;;
    BROKEN*)
      row FAIL "stage chain" "${chain#BROKEN$'\t'} (${summary_dir#"$run"/})"
      echo "      The checklist submits completed stages only: decide what to submit; the stage folders stay as they are."
      build_status="FAIL"
      ;;
    EMPTY) row FAIL "stage chain" "the summary lists no stage folder (${summary_dir#"$run"/})"; build_status="FAIL: empty" ;;
    *) row FAIL "stage chain" "could not read ${summary_dir#"$run"/}/summary.json"; build_status="FAIL: unreadable" ;;
  esac
  if (( build )) && (( all_code != 0 )) && [[ "$build_status" == "PASS" ]]; then
    row WARN "check-all exit" "the harness exited $all_code although every folder claims: read the output above"
  fi
fi
echo

# ---------------------------------------------------------------------------------------------- 2. harness check
echo "${C_BOLD}2. harness check${C_OFF}"
if [[ ! -x "$py" ]]; then
  row FAIL "harness check" "no Python at $py (the kickoff virtual environment). Set HARNESS_PYTHON or KOTA_HOME"
  check_status="FAIL"
elif [[ ! -d "$KICKOFF/harness" ]]; then
  row FAIL "harness check" "no harness in $KICKOFF (the kickoff clone). Set KICKOFF or KOTA_HOME"
  check_status="FAIL"
else
  set +e
  check_out="$(cd "$KICKOFF" && PYTHONDONTWRITEBYTECODE=1 timeout 300 "$py" -m harness check "$result" --track "$track" 2>&1 < /dev/null)"
  check_code=$?
  set -e
  if (( check_code == 0 )); then
    row PASS "harness check" "$(last_line "$check_out")"
    check_status="PASS"
  else
    row FAIL "harness check" "exit $check_code: the harness lists the problems it found"
    printf '%s\n' "$check_out" | head -n 30 | indent
    if grep -qE 'README\.md|FACTORY\.md|usage\.json|room' <<< "$check_out"; then
      echo "      README.md, FACTORY.md, usage.json and room.json belong to the submission files: problems about them are"
      echo "      expected until you have written or downloaded them (checklist below)."
    fi
    check_status="FAIL"
  fi
fi
echo

# ---------------------------------------------------------------------------------------------- 3. leak scan
echo "${C_BOLD}3. leak scan${C_OFF}"
scanner="$KIT_ROOT/ops/tools/scan-leaks.py"
rooms=()
shopt -s nullglob
for f in "$result"/room.json "$result"/room-[1-4].json "$run"/room*.json; do
  [[ -f "$f" ]] && rooms+=("$f")
done
shopt -u nullglob
if [[ ! -f "$scanner" ]]; then
  row FAIL "leak scan" "ops/tools/scan-leaks.py is not installed (patch P-A08). Nothing was scanned"
  leak_status="FAIL: not installed"
else
  targets=("$result")
  outside=0
  for f in "${rooms[@]}"; do
    case "$f" in "$result"/*) ;; *) targets+=("$f"); outside=$((outside + 1)) ;; esac
  done
  set +e
  leak_out="$(timeout 900 python3 "$scanner" "${targets[@]}" 2>&1 < /dev/null)"
  leak_code=$?
  set -e
  if (( leak_code == 0 )); then
    extra=""
    if (( outside )); then extra=" and $outside room file(s) in the run folder"; fi
    row PASS "leak scan" "clean: scanned $result$extra"
    leak_status="PASS"
  else
    row FAIL "leak scan" "the scanner exited $leak_code (1: it found something; another code: it could not run). It prints names, never values"
    printf '%s\n' "$leak_out" | head -n 30 | indent
    leak_status="FAIL"
  fi
fi
if (( ${#rooms[@]} == 0 )); then
  row WARN "room.json" "none found in the result repository or $run. Download it: console, menu, Download, Download full session; save unchanged as room.json at the repository root"
else
  row PASS "room.json" "found: ${rooms[*]##*/}. A human still reads it for private values (checklist below)"
fi
echo

# ---------------------------------------------------------------------------------------------- 4. still to do
echo "${C_BOLD}4. still to do${C_OFF}  (unchecked items of docs/11-SUBMISSION-CHECKLIST.md)"
checklist="$KIT_ROOT/docs/11-SUBMISSION-CHECKLIST.md"
if [[ ! -f "$checklist" ]]; then
  row WARN "checklist" "missing $checklist"
else
  awk -v build="$build_status" -v check="$check_status" -v leak="$leak_status" '
    /^## / { sub(/^## /, ""); heading = "\n  " $0; next }
    /^- \[ \]/ {
      if (heading != "") { print heading; heading = "" }
      line = $0
      sub(/^- \[ \] /, "", line)
      note = ""
      if (index(line, "scan-leaks") > 0) note = "   <- post-run step 3: " leak "; a human still reads room.json"
      else if (index(line, "harness check") > 0) note = "   <- post-run step 2: " check
      else if (index(line, "--all --mode isolated") > 0) note = "   <- post-run step 1 ran this on the run folder: " build "; repeat it on a fresh clone"
      print "    [ ] " line note
    }
  ' "$checklist"
fi
echo
echo "${C_BOLD}Not run here:${C_OFF} python -m harness usage <workspace> --out <result>/usage.json  (it writes into the repository: you decide)"
echo

if (( fails )); then
  echo "${C_RED}${fails} step(s) FAIL${C_OFF}: read the rows above. Steps 2 to 4 can be repeated without a rebuild: bash ops/run/post-run.sh $label --no-build"
  exit 1
fi
echo "${C_GREEN}Steps 1 to 3 passed${C_OFF}. Finish the checklist above by hand."
