#!/usr/bin/env bash
# Check what a judge would get: a fresh clone of the repository you submit.
#
#   bash ops/run/fresh-clone-check.sh <repo-url-or-path> [--track exposure|toy] [--skip-run] [--work DIR]
#
# Clones into a new folder, then on the CLONE (never on your working copy):
#   1  source        (local path only) uncommitted or untracked files, commits not pushed, a nested .git
#   2  layout        README.md, FACTORY.md, mandates/, room.json, usage.json, stage folders and a RUN.md in each
#   3  traps         a nested .git, a gitlink (a stage folder that was its own repository), submodules, symlinks,
#                    files over 50 MB, secret-looking file names, placeholders left in README.md and FACTORY.md
#   4  harness check python -m harness check <clone> --track T (the organizers' own checker)
#   5  leak scan     ops/tools/scan-leaks.py on the clone, history included
#   6  stage run     python -m harness run --all --mode isolated into a new folder (Docker; slow). --skip-run skips it
# and ends with GO or NO-GO and the reasons. Exit code 1 for NO-GO, 2 for bad arguments.
#
# The clone is KEPT (you need it for the manual steps below); the script prints where it is and never deletes it.
# A GO with skipped steps says so. A GO is not a pass of the manual steps, which only a person can do:
#   - follow each stage's RUN.md by hand, in the clone, as a stranger would
#   - open the dashboard at phone width and at desktop width
#
# A local path is cloned from its commits, so a file you forgot to commit is missing from the clone: that is the point.
# The URL you SUBMIT is the one to give here: a path hides a missing push.
# Variables: KOTA_HOME (default ~/kota), KICKOFF, HARNESS_PYTHON (default $KOTA_HOME/.venv/bin/python), KOTA_SECRETS.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

usage() { sed -n '2,24p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

src="" track="exposure" skip_run=0 work=""
while (( $# )); do
  case "$1" in
    -h | --help) usage; exit 0 ;;
    --skip-run) skip_run=1 ;;
    --track) shift; [[ $# -gt 0 ]] || die "--track needs exposure or toy"; track="$1" ;;
    --work) shift; [[ $# -gt 0 ]] || die "--work needs a folder that does not exist yet"; work="$1" ;;
    -*) die "unknown option $1 (try --help)" ;;
    *) [[ -z "$src" ]] || die "only one repository, got '$src' and '$1'"; src="$1" ;;
  esac
  shift
done
[[ -n "$src" ]] || { usage >&2; exit 2; }
[[ "$track" == "exposure" || "$track" == "toy" ]] || die "track must be exposure or toy, got '$track'"
command -v git > /dev/null 2>&1 || die "git is not installed"

is_local=0
if [[ -d "$src" ]]; then
  is_local=1
  src="$(cd "$src" && pwd)"
  [[ -d "$src/.git" ]] || die "$src is not a git repository (no .git folder)"
fi

if [[ -n "$work" ]]; then
  [[ ! -e "$work" ]] || die "$work exists already: give a new folder, nothing is overwritten"
  mkdir -p "$work"
else
  work="$(mktemp -d "${TMPDIR:-/tmp}/kota-fresh.XXXXXX")"
fi
work="$(cd "$work" && pwd)"
clone="$work/clone"
py="${HARNESS_PYTHON:-$KOTA_HOME/.venv/bin/python}"

fails=0 warns=0 skips=0
reasons=()
row() { # status name detail
  local status="$1" name="$2" detail="${3:-}" color=""
  case "$status" in
    PASS) color="$C_GREEN" ;;
    FAIL) color="$C_RED"; fails=$((fails + 1)); reasons+=("$name: $detail") ;;
    WARN) color="$C_YELLOW"; warns=$((warns + 1)) ;;
    SKIP) skips=$((skips + 1)); reasons+=("skipped: $name") ;;
  esac
  printf '%s%-4s%s  %-24s  %s\n' "$color" "$status" "$C_OFF" "$name" "$detail"
}
indent() { sed 's/^/      /'; }
names() { head -n "${2:-8}" | paste -sd, - | sed 's/,/, /g'; } # first N lines as one list

echo "${C_BOLD}fresh-clone-check${C_OFF}  $src  ($track), $(date '+%Y-%m-%d %H:%M %Z')"
echo "work folder  $work   (kept; remove it yourself when done)"
echo

# ------------------------------------------------------------------------------------------------ 1. the source
echo "${C_BOLD}1. source${C_OFF}"
if (( is_local )); then
  dirty="$(git -C "$src" status --porcelain 2> /dev/null | wc -l | tr -d ' ')"
  if [[ "$dirty" != "0" ]]; then
    row FAIL "uncommitted files" "$dirty paths are modified or untracked and will NOT be in the clone: $(git -C "$src" status --porcelain | cut -c4- | names)"
  else
    row PASS "uncommitted files" "none"
  fi
  if up="$(git -C "$src" rev-parse --abbrev-ref '@{u}' 2> /dev/null)"; then
    ahead="$(git -C "$src" rev-list --count "$up..HEAD")"
    if [[ "$ahead" != "0" ]]; then
      row FAIL "not pushed" "$ahead commits are ahead of $up: push them, or the submitted URL shows less than you have"
    else
      row PASS "not pushed" "nothing ahead of $up"
    fi
  else
    row WARN "not pushed" "no upstream branch is set, so I cannot tell whether everything was pushed. Check with: git status -sb"
  fi
  nested_src="$(find "$src" -path "$src/.git" -prune -o -name .git -print 2> /dev/null || true)"
  if [[ -n "$nested_src" ]]; then
    row FAIL "nested .git (source)" "$(printf '%s\n' "$nested_src" | sed "s#^$src/##" | names)"
  else
    row PASS "nested .git (source)" "none in the working copy"
  fi
else
  row SKIP "source checks" "a URL has no working copy to look at"
fi
echo

# ------------------------------------------------------------------------------------------------ the clone
echo "${C_BOLD}clone${C_OFF}"
if ! git clone --quiet --no-hardlinks "$src" "$clone" > "$work/clone.log" 2>&1; then
  row FAIL "clone" "git clone failed (a private repository, a wrong URL, or no network): $(tail -n 1 "$work/clone.log" | cut -c1-140)"
  echo
  echo "${C_RED}${C_BOLD}NO-GO${C_OFF}  the repository could not be cloned"
  exit 1
fi
head_commit="$(git -C "$clone" rev-parse --short HEAD 2> /dev/null || echo '?')"
branch="$(git -C "$clone" rev-parse --abbrev-ref HEAD 2> /dev/null || echo '?')"
row PASS "clone" "branch $branch at $head_commit, $(git -C "$clone" rev-list --count HEAD 2> /dev/null || echo '?') commits"
echo

# ------------------------------------------------------------------------------------------------ 2. layout
echo "${C_BOLD}2. layout${C_OFF}"
for f in README.md FACTORY.md; do
  if [[ -s "$clone/$f" ]]; then row PASS "$f" "present, $(wc -l < "$clone/$f" | tr -d ' ') lines"; else row FAIL "$f" "missing or empty in the clone"; fi
done
mand="$(find "$clone/mandates" -maxdepth 1 -type f -name '*.md' 2> /dev/null | wc -l | tr -d ' ')"
if [[ "$mand" -gt 0 ]]; then row PASS "mandates/" "$mand files"; else row FAIL "mandates/" "no mandates/*.md in the clone"; fi
if compgen -G "$clone/room.json" > /dev/null || compgen -G "$clone/room-*.json" > /dev/null; then
  row PASS "room log" "$(cd "$clone" && ls room*.json | paste -sd' ' -)"
else
  row FAIL "room log" "no room.json (or room-1.json ...) at the top of the clone"
fi
if [[ -f "$clone/usage.json" ]]; then
  row PASS "usage.json" "present"
else
  row WARN "usage.json" "absent: the checklist wants it, or a sentence saying why it is empty (OpenCode seats: see docs/status/usage-howto.md)"
fi
mapfile -t stages < <(cd "$clone" && find . -maxdepth 1 -type d -name 'stage-[0-9]*' | sed 's#^\./##' | sort -V)
if [[ ${#stages[@]} -eq 0 ]]; then
  row FAIL "stage folders" "no stage-N/ folder in the clone"
else
  row PASS "stage folders" "${stages[*]}"
  missing_run=()
  for s in "${stages[@]}"; do [[ -s "$clone/$s/RUN.md" ]] || missing_run+=("$s"); done
  if [[ ${#missing_run[@]} -gt 0 ]]; then
    row FAIL "RUN.md" "missing or empty in: ${missing_run[*]}"
  else
    row PASS "RUN.md" "present in every stage folder"
  fi
  n=1 gap=""
  for s in "${stages[@]}"; do
    [[ "$s" == "stage-$n" ]] || { gap="expected stage-$n, found $s"; break; }
    n=$((n + 1))
  done
  [[ -z "$gap" ]] || row WARN "stage numbering" "not 1, 2, 3...: $gap (the checklist submits completed stages only)"
fi
echo

# ------------------------------------------------------------------------------------------------ 3. traps
echo "${C_BOLD}3. traps${C_OFF}"
nested="$(cd "$clone" && find . -path ./.git -prune -o -name .git -print 2> /dev/null | sed 's#^\./##' || true)"
if [[ -n "$nested" ]]; then row FAIL "nested .git" "$(printf '%s\n' "$nested" | names)"; else row PASS "nested .git" "none"; fi
gitlinks="$(git -C "$clone" ls-files -s | awk '$1 == "160000"' | cut -f2 || true)"
if [[ -n "$gitlinks" ]]; then
  row FAIL "gitlinks" "committed as a repository inside the repository (an empty folder for everyone else): $(printf '%s\n' "$gitlinks" | names)"
else
  row PASS "gitlinks" "none"
fi
if [[ -f "$clone/.gitmodules" ]]; then row FAIL "submodules" ".gitmodules is present: the judges' clone will not fetch them"; else row PASS "submodules" "none"; fi
links="$(cd "$clone" && find . -path ./.git -prune -o -type l -print 2> /dev/null | sed 's#^\./##' || true)"
if [[ -n "$links" ]]; then
  row FAIL "symlinks" "$(printf '%s\n' "$links" | wc -l | tr -d ' ') found, they break on Windows and in zip files: $(printf '%s\n' "$links" | names)"
else
  row PASS "symlinks" "none"
fi
big="$(cd "$clone" && find . -path ./.git -prune -o -type f -size +50M -print 2> /dev/null | sed 's#^\./##' || true)"
if [[ -n "$big" ]]; then row WARN "large files" "over 50 MB (GitHub refuses 100 MB): $(printf '%s\n' "$big" | names)"; else row PASS "large files" "none over 50 MB"; fi
secretish="$(cd "$clone" && git ls-files | grep -E '(^|/)(\.env($|\.)|[^/]*\.env$|vault/|secrets?/|[^/]*\.(pem|key)$|keys\.env$|auth\.json$)' | grep -vE '\.env\.(example|sample)$' || true)"
if [[ -n "$secretish" ]]; then row FAIL "secret-looking files" "$(printf '%s\n' "$secretish" | names)"; else row PASS "secret-looking files" "none by name"; fi
placeholders="$(cd "$clone" && grep -nEi 'TODO|TBD|FIXME|lorem ipsum|<fill|\(fill in|XXX' README.md FACTORY.md 2> /dev/null | cut -d: -f1,2 || true)"
if [[ -n "$placeholders" ]]; then row WARN "placeholders" "left in the text (file:line): $(printf '%s\n' "$placeholders" | names)"; else row PASS "placeholders" "none in README.md or FACTORY.md"; fi
echo

# ------------------------------------------------------------------------------------------------ 4. harness check
echo "${C_BOLD}4. harness check${C_OFF}"
harness_ok=1
if [[ ! -x "$py" ]]; then
  row FAIL "harness check" "no Python at $py (the kickoff virtual environment). Set HARNESS_PYTHON or KOTA_HOME: this cannot be checked without it"
  harness_ok=0
elif [[ ! -d "$KICKOFF/harness" ]]; then
  row FAIL "harness check" "no harness in $KICKOFF (the kickoff clone). Set KICKOFF or KOTA_HOME"
  harness_ok=0
else
  set +e
  (cd "$KICKOFF" && PYTHONDONTWRITEBYTECODE=1 timeout 300 "$py" -m harness check "$clone" --track "$track") > "$work/harness-check.log" 2>&1 < /dev/null
  code=$?
  set -e
  if (( code == 0 )); then
    row PASS "harness check" "exit 0: $(awk 'NF { l = $0 } END { print substr(l, 1, 120) }' "$work/harness-check.log")"
  else
    row FAIL "harness check" "exit $code, the harness lists the problems it found (full text in $work/harness-check.log):"
    head -n 25 "$work/harness-check.log" | indent
  fi
fi
echo

# ------------------------------------------------------------------------------------------------ 5. leak scan
echo "${C_BOLD}5. leak scan${C_OFF}"
scanner="$KIT_ROOT/ops/tools/scan-leaks.py"
if [[ ! -f "$scanner" ]]; then
  row FAIL "leak scan" "ops/tools/scan-leaks.py is not installed (patch P-A08): a missing scanner must not look like a clean scan"
else
  keys="${KOTA_SECRETS:-$HOME/kota-secrets}/keys.env"
  scan_args=()
  if [[ ! -f "$keys" ]]; then
    scan_args+=(--shapes-only)
    row WARN "key values" "no key file at $keys: only the credential SHAPES are checked, not your real key values"
  fi
  set +e
  timeout 900 python3 "$scanner" "${scan_args[@]}" "$clone" > "$work/leak-scan.log" 2>&1 < /dev/null
  code=$?
  set -e
  case "$code" in
    0) row PASS "leak scan" "$(awk 'NF { l = $0 } END { print substr(l, 1, 120) }' "$work/leak-scan.log")" ;;
    1) row FAIL "leak scan" "the scanner found something (names and places only, never the value). Rotate anything real, then remove it from HISTORY too:"
       head -n 25 "$work/leak-scan.log" | indent ;;
    *) row FAIL "leak scan" "the scan could not be completed (exit $code): $(awk 'NF { l = $0 } END { print substr(l, 1, 140) }' "$work/leak-scan.log")" ;;
  esac
fi
echo

# ------------------------------------------------------------------------------------------------ 6. every stage, clean container
echo "${C_BOLD}6. stage run (harness run --all --mode isolated)${C_OFF}"
if (( skip_run )); then
  row SKIP "stage run" "--skip-run: the stage folders were not built in a clean container"
elif (( ! harness_ok )); then
  row FAIL "stage run" "no harness to run (see step 4)"
elif ! command -v docker > /dev/null 2>&1; then
  row FAIL "stage run" "docker is not installed here: the harness builds every stage folder in a container"
else
  out="$work/run-out"
  set +e
  (cd "$KICKOFF" && PYTHONDONTWRITEBYTECODE=1 timeout 5400 "$py" -m harness run --track "$track" --repo "$clone" --all --mode isolated --out "$out") > "$work/harness-run.log" 2>&1 < /dev/null
  code=$?
  set -e
  if [[ ! -f "$out/summary.json" ]]; then
    row FAIL "stage run" "the harness exit $code and wrote no summary.json. Read $work/harness-run.log"
  else
    python3 "$(dirname "${BASH_SOURCE[0]}")/summarize-report.py" "$out/summary.json" 2> /dev/null | indent || true
    chain="$(python3 -I - "$out/summary.json" << 'PY' 2> /dev/null || true
import json
import sys

try:
    folders = json.load(open(sys.argv[1], encoding="utf-8"))["folders"]
except (OSError, ValueError, KeyError):
    print("UNREADABLE")
    raise SystemExit
bad = []
for stage in sorted(folders):
    f = folders[stage]
    if not f.get("claimed"):
        bad.append(f"stage-{stage}/ " + (f"holds a stage {f['overshoot']} answer" if f.get("overshoot") else "does not claim its stage"))
if not folders:
    print("EMPTY")
elif bad:
    print("BROKEN\t" + "; ".join(bad))
else:
    print("OK\t" + ", ".join(f"stage-{s}/" for s in sorted(folders)))
PY
)"
    case "$chain" in
      OK*) row PASS "stage run" "every folder builds and claims its stage in a clean container: ${chain#OK$'\t'}" ;;
      BROKEN*) row FAIL "stage run" "${chain#BROKEN$'\t'}" ;;
      EMPTY) row FAIL "stage run" "the summary lists no stage folder" ;;
      *) row FAIL "stage run" "could not read $out/summary.json" ;;
    esac
  fi
fi
echo

# ------------------------------------------------------------------------------------------------ verdict
echo "${C_BOLD}Manual steps (a script cannot do these):${C_OFF}"
echo "  [ ] Follow each stage's RUN.md by hand, in $clone, as a stranger would"
echo "  [ ] Open the dashboard at phone width and at desktop width"
echo "  [ ] Open the repository URL in a private browser window: it must be readable without signing in"
echo "  [ ] Submit the URL you gave here, at the commit $head_commit (check the last commit on the site)"
echo
echo "work folder: $work   (the clone is in $clone; logs: harness-check.log, leak-scan.log, harness-run.log)"
echo
if (( fails > 0 )); then
  printf '%s%sNO-GO%s  %d problem(s):\n' "$C_RED" "$C_BOLD" "$C_OFF" "$fails"
  for r in "${reasons[@]}"; do [[ "$r" == skipped:* ]] || printf '  - %s\n' "$r"; done
  exit 1
fi
printf '%s%sGO%s  no problem found by the automatic checks' "$C_GREEN" "$C_BOLD" "$C_OFF"
(( warns > 0 )) && printf ' (%d warning(s): read them above)' "$warns"
echo "."
if (( skips > 0 )); then
  echo "Not checked:"
  for r in "${reasons[@]}"; do [[ "$r" == skipped:* ]] && printf '  - %s\n' "${r#skipped: }"; done
fi
exit 0
