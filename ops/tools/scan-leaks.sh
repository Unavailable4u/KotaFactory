#!/usr/bin/env bash
# Scan a result repository, its git history and the room log for our real key values and credential shapes.
#
#   bash ops/tools/scan-leaks.sh <result-repository | run-label> [room.json ...] [scan-leaks.py options]
#
# A run label stands for ~/kota-runs/<label>/result, and any room*.json in that run folder is scanned as well.
# Prints file, line, column and the key NAME or rule name; never a value. Exit code as scan-leaks.py:
# 0 clean, 1 something found, 2 the scan could not be done.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: scan-leaks.sh <result-repository | run-label> [room.json ...] [options]

  <result-repository>   a folder (the .git folder is not read, but its commits are scanned)
  <run-label>           for example toy-01: the repository is ~/kota-runs/toy-01/result, and room*.json files in
                        ~/kota-runs/toy-01/ are scanned too
  room.json ...         more files, for a room log saved outside the repository
  options               passed to scan-leaks.py: --keys FILE, --shapes-only, --no-history, --exclude NAME, --min-length N

The real values are read from $KOTA_SECRETS/keys.env (default ~/kota-secrets/keys.env).
Without a key file the scan stops with exit code 2 unless you say --shapes-only.
EOF
}

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
runs="${KOTA_RUNS:-$HOME/kota-runs}"
target="" extra=() passthrough=()
while (( $# )); do
  case "$1" in
    -h | --help) usage; exit 0 ;;
    --keys | --exclude | --min-length)
      [[ $# -ge 2 ]] || { echo "error: $1 needs a value" >&2; exit 2; }
      passthrough+=("$1" "$2")
      shift
      ;;
    -*) passthrough+=("$1") ;;
    *)
      if [[ -z "$target" ]]; then target="$1"; else extra+=("$1"); fi
      ;;
  esac
  shift
done
if [[ -z "$target" ]]; then usage >&2; exit 2; fi

repo="" run=""
if [[ -d "$target" ]]; then
  repo="$target"
elif [[ -d "$runs/$target/result" ]]; then
  run="$runs/$target"
  repo="$run/result"
else
  echo "error: '$target' is neither a folder nor a run label with $runs/$target/result" >&2
  exit 2
fi

if [[ -n "$run" ]]; then
  shopt -s nullglob
  for f in "$run"/room*.json; do extra+=("$f"); done
  shopt -u nullglob
fi

have_room=0
shopt -s nullglob
for f in "$repo"/room.json "$repo"/room-[1-4].json ${extra[@]+"${extra[@]}"}; do
  if [[ -f "$f" && "$f" == *room*.json ]]; then have_room=1; fi
done
shopt -u nullglob
if (( ! have_room )); then
  echo "note: no room.json in $repo or among the files given. Download it (Band console, Download full session)," >&2
  echo "      save it unchanged at the repository root and scan again." >&2
fi

exec python3 -I "$here/scan-leaks.py" ${passthrough[@]+"${passthrough[@]}"} "$repo" ${extra[@]+"${extra[@]}"}
