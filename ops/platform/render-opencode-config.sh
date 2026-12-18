#!/usr/bin/env bash
# Render the OpenCode configuration of every seat. Changes nothing inside the repository.
#
#   bash ops/platform/render-opencode-config.sh            write the seat files that do not exist yet
#   bash ops/platform/render-opencode-config.sh --force    replace existing seat files
#   bash ops/platform/render-opencode-config.sh --global   also write the default config OpenCode reads at start
#                                                          (the fallback when Band ignores the seat program)
#   bash ops/platform/render-opencode-config.sh --check    change nothing; compare configs, mandates and proxy
#
# For each seat it writes, under $KOTA_HOME/seats (default ~/kota/seats):
#   config/<seat>.jsonc    the seat's OpenCode config (proxy provider, the seat's model, a step cap, no permission cards)
#   bin/opencode-<seat>    a small program that sets OPENCODE_CONFIG and the seat's git identity, then runs opencode
# Band's agent form gets the path of that program as its Command (docs/platform/band-seat-setup.md).
set -euo pipefail

usage() {
  sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'
  echo "Variables: KOTA_HOME (default ~/kota), KOTA_PROXY_PORT (default 4000). Option: --port N."
}

# Seat -> model. Keep this equal to section 4 of docs/status/gauntlet-results.md and to the Model: lines of
# mandates/ (run --check after every change).
SEATS=(lead builder verifier critic specialist)
DEFAULT_SEAT=builder
seat_model() {
  case "$1" in
    lead) echo "gemini-3.5-flash-lite" ;;
    builder | specialist) echo "gemini-3.1-flash-lite" ;;
    verifier | critic) echo "@cf/openai/gpt-oss-120b" ;;
    *) return 1 ;;
  esac
}
# Seat -> step cap (agent.build.steps): the most model steps one wake-up may take before OpenCode forces a text
# answer. It exists because a seat on gemini-3.1-flash-lite could not end a turn after Band's no-reply tool
# (docs/platform/band-seat-setup.md, section 8). First guesses, not measured: the lead only coordinates; a hit cap
# posts a "maximum number of steps" message to the room, so raise a value if a seat's honest work reaches it.
seat_steps() {
  case "$1" in
    lead) echo 25 ;;
    builder | specialist) echo 60 ;;
    verifier | critic) echo 40 ;;
    *) return 1 ;;
  esac
}

force=0
do_global=0
do_check=0
port="${KOTA_PROXY_PORT:-4000}"
while (( $# )); do
  case "$1" in
    --force) force=1 ;;
    --global) do_global=1 ;;
    --check) do_check=1 ;;
    --port)
      shift
      [[ $# -gt 0 ]] || { echo "render: --port needs a number" >&2; exit 2; }
      port="$1"
      ;;
    -h | --help) usage; exit 0 ;;
    *) echo "render: unknown option $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done
[[ "$port" =~ ^[0-9]+$ ]] || { echo "render: the port must be a number, got '$port'" >&2; exit 2; }

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
template="$repo/ops/platform/opencode.json.template"
kota_home="${KOTA_HOME:-$HOME/kota}"
seats_dir="$kota_home/seats"
global_dir="${XDG_CONFIG_HOME:-$HOME/.config}/opencode"
[[ -f "$template" ]] || { echo "render: template not found: $template" >&2; exit 1; }

render_config() { # model steps -> config text on stdout
  local text
  text="$(cat "$template")"
  text="${text//@@MODEL@@/$1}"
  text="${text//@@STEPS@@/$2}"
  text="${text//@@PORT@@/$port}"
  printf '%s\n' "$text"
}

# --check ------------------------------------------------------------------------------------------------------
if (( do_check )); then
  fails=0
  warns=0
  row() {
    printf '%-4s  %-10s  %s\n' "$1" "$2" "$3"
    case "$1" in FAIL) fails=$((fails + 1)) ;; WARN) warns=$((warns + 1)) ;; esac
  }
  listing=""
  if listing="$(curl -fsS -m 5 -H 'Authorization: Bearer local-seat-key' "http://127.0.0.1:$port/v1/models" 2>/dev/null)"; then
    :
  else
    listing=""
    row WARN proxy "not reachable on port $port; run: bash ops/proxy/start.sh"
  fi
  gfile=""
  for name in opencode.jsonc opencode.json; do # OpenCode 1.19.6 lets the .jsonc file win when both exist
    if [[ -f "$global_dir/$name" ]]; then gfile="$global_dir/$name"; break; fi
  done
  if [[ -z "$gfile" ]]; then
    row WARN global "no $global_dir/opencode.jsonc; only the fallback in band-seat-setup.md (section 7) needs it"
  elif grep -Fq '"kota"' "$gfile" && grep -Fq 'local-seat-key' "$gfile"; then
    row PASS global "$gfile defines the proxy provider"
  else
    row WARN global "$gfile does not define the kota provider; only the fallback needs it (--global --force moves the old file aside)"
  fi
  for seat in "${SEATS[@]}"; do
    model="$(seat_model "$seat")"
    cfg="$seats_dir/config/$seat.jsonc"
    bin="$seats_dir/bin/opencode-$seat"
    if [[ ! -f "$cfg" ]]; then
      row FAIL "$seat" "no config at $cfg; run this script without --check"
    elif ! grep -Fq "\"model\": \"kota/$model\"" "$cfg"; then
      row FAIL "$seat" "config does not select kota/$model (re-run with --force)"
    else
      row PASS "$seat" "config selects kota/$model"
    fi
    steps="$(seat_steps "$seat")"
    if [[ -f "$cfg" ]]; then
      have="$(grep -Eo '"steps": *[0-9]+' "$cfg" | head -1 | grep -Eo '[0-9]+' || true)"
      if [[ -z "$have" ]]; then
        row FAIL "$seat" "config has no step cap (re-run with --force); a seat that cannot end its turn would run on"
      elif [[ "$have" != "$steps" ]]; then
        row WARN "$seat" "step cap is $have, the table says $steps"
      else
        row PASS "$seat" "step cap $steps"
      fi
    fi
    if [[ -x "$bin" ]]; then
      row PASS "$seat" "program $bin"
    else
      row FAIL "$seat" "missing or not executable: $bin"
    fi
    mandate="$repo/mandates/$seat.md"
    if [[ -f "$mandate" ]]; then
      line="$(grep -m1 '^Model:' "$mandate" || true)"
      value="$(printf '%s' "${line#Model:}" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
      if [[ -z "$value" || "$value" == "<"* ]]; then
        row WARN "$seat" "mandate Model: line is still a placeholder (patch P-B07 not applied)"
      elif [[ "$value" == "$model" ]]; then
        row PASS "$seat" "mandate Model: line equals the seat's model"
      else
        row FAIL "$seat" "mandate says '$value' but the seat runs '$model'"
      fi
    fi
    if [[ -n "$listing" ]]; then
      if printf '%s' "$listing" | grep -Fq "\"$model\""; then
        row PASS "$seat" "the proxy lists $model"
      else
        row FAIL "$seat" "the proxy does not list $model"
      fi
    fi
  done
  if [[ -f "$repo/opencode.json" ]]; then
    row WARN repo "an opencode.json sits in the kit; a project file overrides every seat's model"
  fi
  echo
  echo "$fails FAIL, $warns WARN"
  (( fails == 0 )) || exit 1
  exit 0
fi

# write ----------------------------------------------------------------------------------------------------------
wrote=0
skipped=0
write_file() { # path mode content
  local path="$1" mode="$2" content="$3"
  if [[ -e "$path" && $force -eq 0 ]]; then
    echo "SKIP   $path (exists; use --force to replace)"
    skipped=$((skipped + 1))
    return 0
  fi
  mkdir -p "$(dirname "$path")"
  printf '%s\n' "$content" > "$path"
  chmod "$mode" "$path"
  echo "WROTE  $path"
  wrote=$((wrote + 1))
}

opencode_bin="$(command -v opencode 2>/dev/null || true)"
if [[ -z "$opencode_bin" ]]; then
  echo "note: opencode is not on the PATH here; the programs will look it up on the PATH of the seat" >&2
fi

for seat in "${SEATS[@]}"; do
  model="$(seat_model "$seat")"
  cfg="$seats_dir/config/$seat.jsonc"
  write_file "$cfg" 644 "$(render_config "$model" "$(seat_steps "$seat")")"
  # No output on stdout or stderr before the exec: Band talks to the program over its standard streams.
  wrapper="#!/usr/bin/env bash
# Start OpenCode as the seat \"$seat\": its own config (model, permissions) and its own git identity.
# Written by ops/platform/render-opencode-config.sh. Use this file's path as the agent's Command in Band.
export OPENCODE_CONFIG=$(printf '%q' "$cfg")
export GIT_AUTHOR_NAME=$seat GIT_AUTHOR_EMAIL=$seat@example.invalid
export GIT_COMMITTER_NAME=$seat GIT_COMMITTER_EMAIL=$seat@example.invalid
OPENCODE_BIN=$(printf '%q' "$opencode_bin")
if [[ -x \"\$OPENCODE_BIN\" ]]; then exec \"\$OPENCODE_BIN\" \"\$@\"; fi
exec opencode \"\$@\""
  write_file "$seats_dir/bin/opencode-$seat" 755 "$wrapper"
done

if (( do_global )); then
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  target="$global_dir/opencode.jsonc"
  existing=()
  for name in opencode.jsonc opencode.json; do
    [[ -e "$global_dir/$name" ]] && existing+=("$global_dir/$name")
  done
  if (( ${#existing[@]} )) && (( force == 0 )); then
    echo "SKIP   $target: ${existing[*]} already exist(s); use --force to move them aside and write a new one"
    echo "       (if both opencode.json and opencode.jsonc exist, OpenCode 1.19.6 lets the .jsonc one win)"
    skipped=$((skipped + 1))
  else
    mkdir -p "$global_dir"
    for old in "${existing[@]}"; do
      mv -- "$old" "$old.bak-$stamp"
      echo "MOVED  $old -> $old.bak-$stamp"
    done
    printf '%s\n' "$(render_config "$(seat_model "$DEFAULT_SEAT")" "$(seat_steps "$DEFAULT_SEAT")")" > "$target"
    chmod 644 "$target"
    echo "WROTE  $target (default model of the $DEFAULT_SEAT seat)"
    wrote=$((wrote + 1))
  fi
  auth="${XDG_DATA_HOME:-$HOME/.local/share}/opencode/auth.json"
  if [[ -s "$auth" ]]; then
    echo "note: $auth exists. Any seat can read it. Run 'opencode auth list', then 'opencode auth logout' for each provider." >&2
  fi
fi

echo
echo "$wrote written, $skipped skipped. Command for each seat in Band:"
for seat in "${SEATS[@]}"; do
  printf '  %-10s %s\n' "$seat" "$seats_dir/bin/opencode-$seat"
done
echo "Next: bash ops/platform/render-opencode-config.sh --check"
