#!/usr/bin/env bash
# Go/no-go check before the judged run: PASS or FAIL for each item of the preflight checklist, exit 1 if any FAIL.
#
#   bash ops/run/preflight.sh <label> [--assume-confirmed]
#
# Run it after new-run.sh and after the proxy was restarted for this run, before the room is created.
# It only reads: nothing is changed in the kit, in the result repository or in any stage-N/ folder.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

usage() {
  cat <<'EOF'
Usage: preflight.sh <label> [--assume-confirmed]

Prints PASS, WARN, FAIL or SKIP for each check and ends with "GO" or "NO-GO". Exit code 1 if any row is FAIL.

  1  doctor                 bash ops/platform/doctor.sh has no FAIL row
  2  proxy                  the proxy runs for THIS run's label (so the usage log lands in the run folder), and every
                            model it lists answers through its own keys (bash ops/proxy/status.sh; a fallback does not count)
  3  seat files             bash ops/platform/render-opencode-config.sh --check has no FAIL row
  4  key re-probe           python3 ops/keys/test_keys.py --quick on the groups the proxy uses: live keys per group, and
                            none reporting an exhausted daily quota, no quota, auth, payment or block
  5  Docker warm            an isolated harness run finished in the last 24 hours (its report.json is the marker)
  6  result repository      exactly one commit, by your git identity and without trailers; no stage-N/ folder;
                            nothing uncommitted
  7  mandates               the result's mandates equal run.json and the kit's, and lint clean in --final mode
  8  memory files           no CLAUDE.md, AGENTS.md, skills folder or opencode.json in the result repository, above it,
                            or in the global places, unless the name appears in mandates/
  9  Band memory            asks you to confirm (new room, empty memory, working directory, approval policy)
 10  stay awake             mains power if WSL can tell, and asks you to confirm the Windows sleep settings
 11  disk free              at least 30 GB on the runs folder
 12  Docker containers      none left over (docker ps -a is empty)
 13  clock                  within 60 seconds of the Date header of a web server, and not before the run was created

The two confirmation rows need a terminal and your typed answer. --assume-confirmed turns them into WARN rows
(nobody was asked); use it only to test this script.

Costs: about one tiny request per proxy model and one per key and group (Gemini allows 500 a day per project per
model), and one hello-world container run by doctor. Running it twice is fine.

Variables: KOTA_HOME (default ~/kota), KOTA_RUNS (default ~/kota-runs), KOTA_SECRETS (default ~/kota-secrets),
KICKOFF, KOTA_MIN_FREE_GB (default 30), KOTA_WARM_HOURS (default 24), KOTA_CLOCK_URL (default https://www.google.com).
EOF
}

label="" assume=0
while (( $# )); do
  case "$1" in
    -h | --help) usage; exit 0 ;;
    --assume-confirmed) assume=1 ;;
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

KOTA_SECRETS="${KOTA_SECRETS:-$HOME/kota-secrets}"
min_free_gb="${KOTA_MIN_FREE_GB:-30}"
warm_hours="${KOTA_WARM_HOURS:-24}"
clock_url="${KOTA_CLOCK_URL:-https://www.google.com}"
run="$(run_dir "$label")"
result="$run/result"
[[ -d "$run" ]] || die "no run folder $run (create it with: bash ops/run/new-run.sh $label)"

track=""
if [[ -f "$run/run.json" ]]; then
  track="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1])).get("track",""))' "$run/run.json" 2> /dev/null || true)"
fi

# ---------------------------------------------------------------------------------------------- output helpers
fails=0 warns=0
tty_out=0
if [[ -t 1 ]]; then tty_out=1; fi

clear_line() { if (( tty_out )); then printf '\r\033[K'; fi; }
begin() { if (( tty_out )); then printf '      ... %s\r' "$1"; fi; }
row() { # status name detail
  local status="$1" name="$2" detail="${3:-}" color=""
  case "$status" in
    PASS) color="$C_GREEN" ;;
    FAIL) color="$C_RED"; fails=$((fails + 1)) ;;
    WARN) color="$C_YELLOW"; warns=$((warns + 1)) ;;
  esac
  clear_line
  printf '%s%-4s%s  %-26s  %s\n' "$color" "$status" "$C_OFF" "$name" "$detail"
}
indent() { sed 's/^/      /'; }
last_line() { printf '%s\n' "$1" | awk 'NF { line = $0 } END { print substr(line, 1, 160) }'; }

# run_cmd <seconds> <command...>: output in $out, exit code in $code; never stops the script.
out="" code=0
run_cmd() {
  local secs="$1"
  shift
  set +e
  out="$(timeout "$secs" "$@" 2>&1 < /dev/null)"
  code=$?
  set -e
}

confirm() { # name text
  local name="$1" text="$2" answer=""
  if (( assume )); then
    row WARN "$name" "assumed with --assume-confirmed: nobody was asked"
    return
  fi
  if [[ ! -t 0 ]]; then
    row FAIL "$name" "needs your typed answer and there is no terminal: run this script in a terminal"
    return
  fi
  clear_line
  printf '%s\n' "$text"
  read -r -p "      Type yes when this is done and true: " answer || answer=""
  case "${answer,,}" in
    y | yes) row PASS "$name" "confirmed by you at $(date +%H:%M)" ;;
    *) row FAIL "$name" "not confirmed (you typed '${answer:0:20}')" ;;
  esac
}

# ---------------------------------------------------------------------------------------------- 1. doctor
check_doctor() {
  local doctor="$KIT_ROOT/ops/platform/doctor.sh" summary
  begin "doctor"
  if [[ ! -f "$doctor" ]]; then row FAIL "doctor" "missing $doctor"; return; fi
  run_cmd 600 bash "$doctor"
  summary="$(grep -E '^[0-9]+ FAIL, [0-9]+ WARN' <<< "$out" | tail -n 1 || true)"
  if (( code == 0 )); then
    row PASS "doctor" "${summary:-no FAIL row}"
  else
    row FAIL "doctor" "${summary:-exit code $code} (run: bash ops/platform/doctor.sh)"
    { grep -E '^FAIL' <<< "$out" || printf '%s\n' "$out" | tail -n 3; } | head -n 8 | indent || true
  fi
}

# ---------------------------------------------------------------------------------------------- 2. proxy
check_proxy() {
  local pidfile="$KOTA_RUNS/proxy/proxy.pid" pid="" args=() arg i is_proxy=0 running_label="dev" restart
  restart="bash ops/proxy/stop.sh && RUN_LABEL=$label bash ops/proxy/start.sh"
  begin "proxy"
  if [[ -f "$pidfile" ]]; then pid="$(tr -d '[:space:]' < "$pidfile")"; fi
  # The pid file names a process; it counts only if that process is run_proxy.py (a stale pid may belong to another).
  if [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2> /dev/null; then
    mapfile -d '' -t args < "/proc/$pid/cmdline" 2> /dev/null || args=()
    for arg in "${args[@]}"; do
      if [[ "$arg" == *run_proxy.py ]]; then is_proxy=1; fi
    done
  fi
  if (( ! is_proxy )); then
    row FAIL "proxy process" "not running. Start it: $restart"
    row SKIP "proxy models" "not checked: the proxy is not running"
    return
  fi
  for ((i = 0; i < ${#args[@]} - 1; i++)); do
    if [[ "${args[$i]}" == "--run-label" ]]; then running_label="${args[$((i + 1))]}"; fi
  done
  if [[ "$running_label" != "$label" ]]; then
    row FAIL "proxy process" "pid $pid writes its usage log for run '$running_label', not '$label'. Restart: $restart"
  else
    row PASS "proxy process" "pid $pid, usage log in $run/proxy-usage.jsonl"
  fi

  begin "proxy models"
  run_cmd 900 bash "$KIT_ROOT/ops/proxy/status.sh"
  local summary fallback
  summary="$(grep -E '^[0-9]+ of [0-9]+ models OK' <<< "$out" | tail -n 1 || true)"
  fallback="$(grep -c 'ANSWERED BY FALLBACK' <<< "$out" || true)"
  if (( code != 0 )); then
    row FAIL "proxy models" "${summary:-exit code $code} (run: bash ops/proxy/status.sh)"
    { grep -E '^FAIL' <<< "$out" || printf '%s\n' "$out" | tail -n 3; } | head -n 8 | indent || true
  elif (( fallback > 0 )); then
    row FAIL "proxy models" "$summary, but $fallback answered through a fallback: its own keys did not answer"
    grep 'ANSWERED BY FALLBACK' <<< "$out" | head -n 8 | indent || true
  else
    row PASS "proxy models" "${summary:-every model answers}"
  fi
}

# ---------------------------------------------------------------------------------------------- 3. seat files
check_seats() {
  local script="$KIT_ROOT/ops/platform/render-opencode-config.sh" summary
  begin "seat files"
  if [[ ! -f "$script" ]]; then row FAIL "seat files" "missing $script"; return; fi
  run_cmd 120 bash "$script" --check
  summary="$(grep -E '^[0-9]+ FAIL, [0-9]+ WARN' <<< "$out" | tail -n 1 || true)"
  if (( code == 0 )); then
    row PASS "seat files" "${summary:-no FAIL row}"
  else
    row FAIL "seat files" "${summary:-exit code $code} (run: bash ops/platform/render-opencode-config.sh --check)"
    grep -E '^FAIL' <<< "$out" | head -n 8 | indent || true
  fi
}

# ---------------------------------------------------------------------------------------------- 4. key re-probe
check_keys() {
  local probe="$KIT_ROOT/ops/keys/test_keys.py" report="$KOTA_SECRETS/preflight-key-probe.json" groups level name detail
  begin "key re-probe"
  if [[ ! -f "$probe" ]]; then row FAIL "key re-probe" "missing $probe"; return; fi
  if [[ ! -f "$KOTA_SECRETS/keys.env" ]]; then
    row FAIL "key re-probe" "no key file at $KOTA_SECRETS/keys.env (bash ops/keys/extract-from-minime.sh)"
    return
  fi
  # The groups the seats' models come from (small-context models are not used by the seats).
  groups="$(python3 -I - "$KIT_ROOT/ops/proxy/policy.json" << 'PY' 2> /dev/null || true
import json, sys
try:
    policy = json.load(open(sys.argv[1], encoding="utf-8"))
    groups = sorted({m["provider"] for m in policy["models"].values() if not m.get("small")})
except (OSError, ValueError, KeyError, TypeError):
    groups = []
print(",".join(groups or ["gemini", "cloudflare"]))
PY
)"
  groups="${groups:-gemini,cloudflare}"
  # Its own output file: the full key report is not overwritten.
  run_cmd 900 python3 "$probe" --quick --groups "$groups" --out-json "$report"
  if (( code != 0 )) || [[ ! -s "$report" ]]; then
    row FAIL "key re-probe" "test_keys.py --quick failed (exit $code): $(last_line "$out")"
    return
  fi
  while IFS=$'\t' read -r level name detail; do
    [[ -n "$level" ]] || continue
    row "$level" "keys: $name" "$detail"
  done < <(python3 -I - "$report" "$groups" << 'PY'
import json
import sys

# Answers that mean the key cannot carry the run: exhausted day, no quota, rejected, unpaid, blocked.
UNUSABLE = {"daily_limit", "no_quota", "payment", "blocked", "auth", "model_missing"}
data = json.load(open(sys.argv[1], encoding="utf-8"))
records = data.get("records", {})
for group in sys.argv[2].split(","):
    mine = records.get(group, [])
    pings = [r for r in mine if r.get("stage") == "ping"]
    tools = [r for r in mine if r.get("stage") == "tools"]
    if not pings:
        print(f"FAIL\t{group}\tno key of this group was tested: is any key of it in the vault?")
        continue
    live = [r for r in pings if r.get("cls") == "ok"]
    bad = [r for r in pings if r.get("cls") != "ok"]
    names = ", ".join(f'{r.get("key")} {r.get("cls")}' for r in bad[:6]) + (" ..." if len(bad) > 6 else "")
    head = f'{len(live)} of {len(pings)} keys answer ({pings[0].get("model")})'
    if not live:
        print(f"FAIL\t{group}\t{head}: {names}")
    elif len(live) * 2 < len(pings):
        print(f"FAIL\t{group}\t{head}, fewer than half: {names}")
    elif bad:
        dead = [r for r in bad if r.get("cls") in UNUSABLE]
        advice = "drop these keys from the pool before the run" if dead else "not a verdict on the key: run this again"
        print(f"WARN\t{group}\t{head}; {names}. {advice}")
    else:
        print(f"PASS\t{group}\t{head}, none out of quota")
    if any(r.get("tool_ok") is False for r in tools):
        print(f"WARN\t{group}\tthe function-calling probe failed on the first live key: run this again")
PY
)
}

# ---------------------------------------------------------------------------------------------- 5. Docker warm
check_docker_warm() {
  local found age rel
  begin "Docker warm"
  found="$(python3 -I - "$KOTA_RUNS" << 'PY' 2> /dev/null || true
import glob
import json
import os
import sys
import time

root = sys.argv[1]
best = None
for pattern in ("*/checks/*/report.json", "*/checks/*/*/report.json"):
    for path in glob.glob(os.path.join(root, pattern)):
        try:
            with open(path, encoding="utf-8") as fh:
                report = json.load(fh)
            stamp = os.path.getmtime(path)
        except (OSError, ValueError):
            continue
        if isinstance(report, dict) and report.get("mode") == "isolated" and report.get("state") == "completed":
            if best is None or stamp > best[0]:
                best = (stamp, path)
if best is None:
    print("NONE")
else:
    print("%.1f\t%s" % ((time.time() - best[0]) / 3600, os.path.relpath(best[1], root)))
PY
)"
  if [[ -z "$found" || "$found" == "NONE" ]]; then
    row FAIL "Docker warm" "no finished isolated harness run under $KOTA_RUNS. Do one now, for example: bash ops/run/check-stage.sh <toy-label> 1 --track toy --mode isolated"
    return
  fi
  age="${found%%$'\t'*}"
  rel="${found#*$'\t'}"
  if awk -v a="$age" -v w="$warm_hours" 'BEGIN { exit !(a <= w) }'; then
    row PASS "Docker warm" "isolated run $age h ago ($rel)"
  else
    row FAIL "Docker warm" "the last isolated run was $age h ago ($rel), more than $warm_hours h. Do one now: bash ops/run/check-stage.sh <toy-label> 1 --track toy --mode isolated"
  fi
}

# ---------------------------------------------------------------------------------------------- 6. result repository
check_result_repo() {
  local count author want_name want_email want_author body extra stages dirty
  begin "result repository"
  if [[ ! -d "$result/.git" ]]; then row FAIL "result repository" "$result is not a git repository"; return; fi
  count="$(git -C "$result" rev-list --count HEAD 2> /dev/null || echo 0)"
  if [[ "$count" == "1" ]]; then
    row PASS "result: one commit" "exactly one commit"
  else
    row FAIL "result: one commit" "$count commits, expected exactly one (a fresh run: bash ops/run/new-run.sh <label>)"
  fi

  author="$(git -C "$result" log -1 --format='%an <%ae>' 2> /dev/null || true)"
  want_name="$(git -C "$KIT_ROOT" config user.name || true)"
  want_email="$(git -C "$KIT_ROOT" config user.email || true)"
  want_author="$want_name <$want_email>"
  body="$(git -C "$result" log -1 --format=%B 2> /dev/null || true)"
  if [[ -z "$want_name" || -z "$want_email" ]]; then
    row FAIL "result: human author" "git has no identity here (git config --global user.name / user.email)"
  elif [[ "$author" != "$want_author" ]]; then
    row FAIL "result: human author" "the commit is by '$author', your identity is '$want_author'"
  elif grep -qiE '^(co-authored-by|signed-off-by):|generated (with|by)' <<< "$body"; then
    row FAIL "result: human author" "the commit message has a trailer or a 'generated' line"
  else
    row PASS "result: human author" "$author, no trailer"
  fi

  stages="$(find "$result" -mindepth 1 -maxdepth 1 -name 'stage-*' -not -path "$result/.git" -printf '%f ' 2> /dev/null || true)"
  if [[ -n "$stages" ]]; then
    row FAIL "result: no stage folders" "found: ${stages% }. Seats create these; a fresh run has none"
  else
    row PASS "result: no stage folders" "none"
  fi

  dirty="$(git --no-optional-locks -C "$result" status --porcelain 2> /dev/null | head -n 5 || true)"
  if [[ -n "$dirty" ]]; then
    row FAIL "result: clean tree" "uncommitted changes"
    printf '%s\n' "$dirty" | indent
  else
    row PASS "result: clean tree" "nothing uncommitted"
  fi

  extra="$(find "$result" -mindepth 1 -maxdepth 1 -not -name .git -not -name mandates -not -name evidence -not -name 'stage-*' -printf '%f ' 2> /dev/null || true)"
  if [[ -n "$extra" ]]; then
    row WARN "result: other entries" "besides mandates/ and evidence/: ${extra% }"
  fi
}

# ---------------------------------------------------------------------------------------------- 7. mandates
check_mandates() {
  local level name detail kit_dirty
  begin "mandates"
  if [[ ! -d "$result/mandates" ]]; then row FAIL "mandates" "no mandates/ in $result"; return; fi
  while IFS=$'\t' read -r level name detail; do
    [[ -n "$level" ]] || continue
    row "$level" "$name" "$detail"
  done < <(python3 -I - "$run/run.json" "$result/mandates" "$KIT_ROOT/mandates" << 'PY'
import hashlib
import json
import sys
from pathlib import Path


def sums(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(folder).glob("*.md"))}


def differences(a, b):
    names = sorted(set(a) | set(b))
    return [n for n in names if a.get(n) != b.get(n)]


run_json, result_dir, kit_dir = sys.argv[1:4]
mine, kit = sums(result_dir), sums(kit_dir)
try:
    meta = json.load(open(run_json, encoding="utf-8"))
    recorded = meta.get("mandates_sha256") or {}
except (OSError, ValueError):
    meta, recorded = {}, {}
if not mine:
    print("FAIL\tmandates in the result\tno .md file in the result's mandates/")
elif not recorded:
    print("FAIL\tmandates = run.json\tno checksums in run.json (was this run made by new-run.sh?)")
else:
    changed = differences(mine, recorded)
    if changed:
        print("FAIL\tmandates = run.json\tchanged since the run was created: " + ", ".join(changed))
    else:
        print(f"PASS\tmandates = run.json\t{len(mine)} files, checksums as recorded at creation")
changed = differences(mine, kit)
if changed:
    print("FAIL\tmandates = kit\tthe kit's mandates/ differ from the run's copy: " + ", ".join(changed)
          + ". Make a new run so the copy is the one you froze")
else:
    print("PASS\tmandates = kit\tthe run's copy equals the kit's mandates/")
if meta.get("kit_dirty") is True:
    print("WARN\tmandates committed\tthe run was created while mandates/ or templates/evidence/ had uncommitted changes")
PY
)
  kit_dirty="$(git --no-optional-locks -C "$KIT_ROOT" status --porcelain -- mandates 2> /dev/null | head -n 3 || true)"
  if [[ -n "$kit_dirty" ]]; then
    row FAIL "mandates committed" "the kit's mandates/ have uncommitted changes: commit the frozen version, then make a new run"
    printf '%s\n' "$kit_dirty" | indent
  fi

  begin "mandates lint"
  run_cmd 120 bash "$KIT_ROOT/ops/lint/lint-mandates.sh" --final --dir "$result/mandates"
  if (( code == 0 )); then
    row PASS "mandates lint --final" "$(last_line "$out")"
  else
    row FAIL "mandates lint --final" "exit $code (run: bash ops/lint/lint-mandates.sh --final --dir $result/mandates)"
    printf '%s\n' "$out" | head -n 8 | indent
  fi
}

# ---------------------------------------------------------------------------------------------- 8. memory files
check_memory_files() {
  local found="" allowed="" path
  begin "memory files"
  # A name counts as listed when a mandate mentions it (the mandate lint forbids slash paths, so only
  # a top-level file of the result repository can be listed). A folder is never listed by a mere word.
  consider() { # display-path lookup-text
    if grep -Fqi -- "$2" "$result"/mandates/*.md 2> /dev/null; then allowed+="$1 "; else found+="$1 "; fi
  }
  if [[ -d "$result" ]]; then
    while IFS= read -r path; do
      [[ -n "$path" ]] || continue
      path="${path#"$result"/}"
      if [[ -d "$result/$path" ]]; then consider "$path/" "$path/"; else consider "$path" "$path"; fi
    done < <(find "$result" \( -path "$result/.git" -o -path "$result/mandates" \) -prune -o \
      \( -iname CLAUDE.md -o -iname CLAUDE.local.md -o -iname AGENTS.md -o -iname opencode.json -o -iname opencode.jsonc \
      -o \( -type d \( -iname skills -o -iname .claude -o -iname .opencode \) \) \) -print 2> /dev/null | head -n 20)
  fi
  # OpenCode and Claude Code read instruction files from the folders above the working directory, too.
  local d f
  for d in "$run" "$KOTA_RUNS" "$HOME"; do
    for f in CLAUDE.md AGENTS.md opencode.json opencode.jsonc; do
      if [[ -e "$d/$f" ]]; then consider "$d/$f" "$d/$f"; fi
    done
  done
  for f in "$HOME/.config/opencode/AGENTS.md" "$HOME/.config/opencode/skills" "$HOME/.claude/CLAUDE.md" "$HOME/.claude/skills"; do
    if [[ -e "$f" ]]; then consider "$f" "$f"; fi
  done
  if [[ -n "$found" ]]; then
    row FAIL "memory files" "a seat may read: ${found% }. Move them aside for the run (do not delete them)"
  elif [[ -n "$allowed" ]]; then
    row PASS "memory files" "only files named in mandates/: ${allowed% }"
  else
    row PASS "memory files" "none in the result repository, above it, or in the global places"
  fi
}

# ---------------------------------------------------------------------------------------------- 9. Band memory
check_band_memory() {
  confirm "Band memory" "      Band (do this now, before the dispatch):
        1. Every seat's agent: Runtime tab, Working directory = $result. Restart it, then open the
           Overview and check that Folder shows the same path (blank means ~/Jam/...).
        2. Every seat's Instructions tab is empty. No Band memory, no skills, no earlier room: create a NEW room.
        3. Approval policy is 'Allow automatically' for every seat. One dummy command run in each seat showed no
           permission card."
}

# ---------------------------------------------------------------------------------------------- 10. stay awake
check_stay_awake() {
  local f found=0 discharging=0
  begin "stay awake"
  for f in /sys/class/power_supply/*/status; do
    [[ -r "$f" ]] || continue
    found=1
    if [[ "$(cat "$f" 2> /dev/null)" == "Discharging" ]]; then discharging=1; fi
  done
  if (( discharging )); then
    row FAIL "mains power" "the laptop is running on battery: plug it in"
  elif (( found )); then
    row PASS "mains power" "no battery is discharging"
  else
    row SKIP "mains power" "WSL shows no battery information: the confirmation below covers it"
  fi
  confirm "stay awake" "      The machine must not sleep until the lead's final report:
        1. Windows: Settings, System, Power: when plugged in, sleep after = Never. Closing the lid does nothing.
        2. The charger is plugged in. Windows updates are paused so nothing restarts the machine.
        3. No other heavy program runs (a local model, builds, a browser with many tabs): a busy host fails timing checks."
}

# ---------------------------------------------------------------------------------------------- 11. disk
check_disk() {
  local free windows
  begin "disk free"
  free="$(df -Pk -- "$KOTA_RUNS" 2> /dev/null | awk 'NR == 2 { printf "%d", $4 * 1024 / 1e9 }' || true)"
  if [[ -z "$free" ]]; then
    row FAIL "disk free" "could not read the free space of $KOTA_RUNS"
  elif (( free >= min_free_gb )); then
    row PASS "disk free" "$free GB free where $KOTA_RUNS is (at least $min_free_gb GB)"
  else
    row FAIL "disk free" "$free GB free where $KOTA_RUNS is, need $min_free_gb GB"
  fi
  if [[ -d /mnt/c ]]; then
    windows="$(df -Pk -- /mnt/c 2> /dev/null | awk 'NR == 2 { printf "%d", $4 * 1024 / 1e9 }' || true)"
    if [[ -n "$windows" ]] && (( windows < min_free_gb )); then
      row WARN "disk free (C:)" "$windows GB free on the Windows drive; the WSL disk may be stored there"
    fi
  fi
}

# ---------------------------------------------------------------------------------------------- 12. containers
check_containers() {
  local names count
  begin "Docker containers"
  if ! command -v docker > /dev/null 2>&1; then row FAIL "Docker containers" "docker is not installed here"; return; fi
  run_cmd 60 docker ps -a --format '{{.Names}} ({{.Status}})'
  if (( code != 0 )); then
    row FAIL "Docker containers" "docker ps failed: $(last_line "$out")"
    return
  fi
  names="$(printf '%s\n' "$out" | awk 'NF')"
  if [[ -z "$names" ]]; then
    row PASS "Docker containers" "none left over"
  else
    count="$(printf '%s\n' "$names" | wc -l | tr -d ' ')"
    row FAIL "Docker containers" "$count left over (docker ps -a). Remove the ones the harness left: docker rm -f <name>"
    printf '%s\n' "$names" | head -n 8 | indent
  fi
}

# ---------------------------------------------------------------------------------------------- 13. clock
check_clock() {
  local header remote local_now drift abs start_utc start_epoch
  begin "clock"
  header="$( (curl -sI --max-time 10 "$clock_url" 2> /dev/null || true) | tr -d '\r' | awk 'tolower($1) == "date:" { sub(/^[^:]*: */, ""); print; exit }')"
  remote=""
  if [[ -n "$header" ]]; then remote="$(date -u -d "$header" +%s 2> /dev/null || true)"; fi
  local_now="$(date -u +%s)"
  if [[ -z "$remote" ]]; then
    row WARN "clock" "could not read the time from $clock_url: compare 'date' with another clock by hand"
  else
    drift=$((local_now - remote))
    abs=${drift#-}
    if (( abs <= 10 )); then
      row PASS "clock" "within ${abs}s of $clock_url"
    elif (( abs <= 60 )); then
      row WARN "clock" "${drift}s off $clock_url (local minus server)"
    else
      row FAIL "clock" "${drift}s off $clock_url (local minus server). WSL2 clocks drift after sleep: sudo hwclock -s, then run this again"
    fi
  fi
  if [[ -f "$run/run.json" ]]; then
    start_utc="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1])).get("start_utc",""))' "$run/run.json" 2> /dev/null || true)"
    start_epoch=""
    if [[ -n "$start_utc" ]]; then start_epoch="$(date -u -d "$start_utc" +%s 2> /dev/null || true)"; fi
    if [[ -n "$start_epoch" ]] && (( local_now + 60 < start_epoch )); then
      row FAIL "clock vs run.json" "now is before the run was created ($start_utc): the clock moved backwards"
    fi
  fi
}

# ---------------------------------------------------------------------------------------------- run them all
echo "${C_BOLD}preflight${C_OFF}  run $label${track:+ ($track)}, $(date '+%Y-%m-%d %H:%M %Z')"
echo "Only reads. Spends a few tiny requests on the proxy and on each key group."
echo

check_doctor
check_proxy
check_seats
check_keys
check_docker_warm
check_result_repo
check_mandates
check_memory_files
check_band_memory
check_stay_awake
check_disk
check_containers
check_clock

clear_line
echo
printf '%d FAIL, %d WARN\n' "$fails" "$warns"
if (( fails )); then
  echo "${C_RED}NO-GO${C_OFF}: fix every FAIL row above, then run this again: bash ops/run/preflight.sh $label"
  exit 1
fi
echo "${C_GREEN}GO${C_OFF}: nothing on the list is missing. Next: the new room, then the dispatch (bash ops/prompts/render-dispatch.sh ... $label)."
