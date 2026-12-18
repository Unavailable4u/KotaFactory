#!/usr/bin/env bash
# Create a fresh run folder with a fresh result repository. Changes nothing in the kit.
#
#   bash ops/run/new-run.sh <label> [--track exposure|toy]
#
# Creates $KOTA_RUNS/<label>/ (default ~/kota-runs/<label>/):
#   result/     a new git repository on branch main, with mandates/ copied from the kit and the evidence/
#               skeleton from templates/evidence/ (plus empty tests/ and verdicts/), and ONE commit,
#               "Initial mandates and evidence skeleton", under your own git identity, with no trailer.
#               No stage folders: the seats create those.
#   checks/     empty; the harness reports go here
#   run.json    label, track, start time, kit commit, mandate checksums
#   marks.log   empty
# Refuses if the label already exists. Prints the path the seats must be given and what to reset first.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

usage() {
  sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
  echo "Variables: KOTA_HOME (default ~/kota), KOTA_RUNS (default ~/kota-runs)."
}

label=""
track="exposure"
while (( $# )); do
  case "$1" in
    -h | --help) usage; exit 0 ;;
    --track)
      shift
      [[ $# -gt 0 ]] || die "--track needs exposure or toy"
      track="$1"
      ;;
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
[[ "$track" == "exposure" || "$track" == "toy" ]] || die "track must be exposure or toy, got '$track'"

# What the kit must hold before a run can start.
mandates_dir="$KIT_ROOT/mandates"
template_dir="$KIT_ROOT/templates/evidence"
[[ -d "$mandates_dir" ]] || die "no mandates/ in the kit ($mandates_dir)"
[[ -d "$template_dir" ]] || die "no templates/evidence/ in the kit ($template_dir)"
shopt -s nullglob
mandate_files=("$mandates_dir"/*.md)
shopt -u nullglob
(( ${#mandate_files[@]} )) || die "mandates/ holds no .md file"

# The initial commit is yours, not a seat's and not a tool's.
git_name="$(git -C "$KIT_ROOT" config user.name || true)"
git_email="$(git -C "$KIT_ROOT" config user.email || true)"
if [[ -z "$git_name" || -z "$git_email" ]]; then
  die "git has no identity here. Run: git config --global user.name \"Your Name\" && git config --global user.email you@example.com"
fi

kit_commit="$(git -C "$KIT_ROOT" rev-parse HEAD 2>/dev/null || echo unknown)"
kit_dirty=false
if [[ -n "$(git -C "$KIT_ROOT" status --porcelain -- mandates templates/evidence 2>/dev/null || true)" ]]; then
  kit_dirty=true
  warn "mandates/ or templates/evidence/ have uncommitted changes; the run copies the working files, not $kit_commit"
fi

run="$(run_dir "$label")"
result="$run/result"
mkdir -p "$KOTA_RUNS"
mkdir "$run" 2> /dev/null || die "the run folder already exists: $run (pick another label; nothing was changed)"

# result/ ----------------------------------------------------------------------------------------------------
mkdir "$result" "$run/checks"
git -C "$result" init -q -b main
cp -R "$mandates_dir" "$result/mandates"
mkdir "$result/evidence"
cp -R "$template_dir"/. "$result/evidence/"
for sub in tests verdicts; do
  mkdir -p "$result/evidence/$sub"
  : > "$result/evidence/$sub/.gitkeep"
done
: > "$run/marks.log"

# run.json: label, track, start time, kit commit, mandate checksums.
python3 - "$run/run.json" "$label" "$track" "$kit_commit" "$kit_dirty" "$result/mandates" <<'PY'
import hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path

out, label, track, kit_commit, kit_dirty, mandates = sys.argv[1:7]
sums = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(mandates).glob("*.md"))}
meta = {
    "label": label,
    "track": track,
    "start_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "kit_commit": kit_commit,
    "kit_dirty": kit_dirty == "true",
    "mandates_sha256": sums,
}
Path(out).write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
PY

git -C "$result" add -A
git -C "$result" -c user.name="$git_name" -c user.email="$git_email" -c core.hooksPath=/dev/null \
  -c commit.gpgsign=false commit -q -m "Initial mandates and evidence skeleton"

# A last look, so a broken run folder is found now and not in the middle of the run.
count="$(git -C "$result" rev-list --count HEAD)"
author="$(git -C "$result" log -1 --format='%an')"
[[ "$count" == "1" && "$author" == "$git_name" ]] || die "the result repository should hold one commit by '$git_name', found $count by '$author'"
if find "$result" -mindepth 2 -name .git -not -path "$result/.git" | grep -q .; then
  die "a .git folder sits inside the result repository"
fi

# What to do next ---------------------------------------------------------------------------------------------
echo
ok "run '$label' ($track) created"
echo "  result repository : $result"
echo "  run folder        : $run   (checks/, run.json, marks.log)"
echo "  commit            : $(git -C "$result" log -1 --format='%h %an, %s')"
echo
echo "${C_BOLD}Give the seats this path (Linux path inside WSL2, never /mnt/... and never a Windows path):${C_OFF}"
echo "  $result"
echo
echo "${C_BOLD}Reset before the room is created (fresh room, fresh repository, EMPTY agent memory):${C_OFF}"
echo "  1. Each seat's agent in Band: Runtime tab, Working directory = the path above; Restart; then open the"
echo "     Overview and check that Folder shows the same path (a blank folder silently uses ~/Jam/...)."
echo "  2. Each seat's Instructions tab: empty (clear any text left from tests). The mandate reaches the seat"
echo "     through the dispatch, not through leftovers."
echo "  3. Band memory and skills for these agents: none, and no earlier room. Create a NEW room."
echo "  4. Usage log of this run: stop and start the proxy with the run's label, so the log lands here:"
echo "       bash ops/proxy/stop.sh && RUN_LABEL=$label bash ops/proxy/start.sh && bash ops/proxy/status.sh"
echo "     (log: $run/proxy-usage.jsonl)"
echo "  5. Seat files and models: bash ops/platform/render-opencode-config.sh --check   (no FAIL)"
found=0
for f in "$HOME/.config/opencode/AGENTS.md" "$HOME/.claude/CLAUDE.md" "$HOME/.claude/skills" "$HOME/.config/opencode/skills"; do
  if [[ -e "$f" ]]; then
    warn "found $f: a seat's OpenCode may read it as memory or skills. Move it aside for the run (do not delete it)."
    found=1
  fi
done
(( found )) || echo "     (no global instruction file or skills folder found in the places this script knows)"
echo
echo "${C_BOLD}Dispatch text (paste it into the room, then touch nothing):${C_OFF}"
if [[ "$track" == "exposure" ]]; then
  echo "  bash ops/prompts/render-dispatch.sh prompts/dispatch-exposure-all-stages.md $label"
  echo "  bash ops/prompts/render-dispatch.sh prompts/dispatch-exposure-per-stage.md $label <stage 1-4>"
else
  echo "  bash ops/prompts/render-dispatch.sh prompts/dispatch-toy-all-stages.md $label"
fi
echo "  It fills these placeholders from this run:"
echo "    WORKSPACE = $run"
echo "    RESULT    = $result"
echo "    EVIDENCE  = $result/evidence"
echo "    KICKOFF   = $KICKOFF"
