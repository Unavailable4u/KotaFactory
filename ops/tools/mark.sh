#!/usr/bin/env bash
# Write a time mark into a run's marks.log, or read the log back.
#
#   bash ops/tools/mark.sh <label> "text"        append "<ISO time with zone> <text>"
#   bash ops/tools/mark.sh <label> --tail [N]    last N lines (default 20)
#   bash ops/tools/mark.sh <label> --video       every mark with its time in the video
#   bash ops/tools/mark.sh --help
#
# The log is $KOTA_RUNS/<label>/marks.log (KOTA_RUNS defaults to ~/kota-runs). new-run.sh makes the
# folder and an empty log. The line format is the same one the practice runbooks produce with their
# own mark() helper, so old and new lines can sit in one file.
#
# --video: a mark whose text starts with "REC START" says "the recording file began now"; a mark whose
# text starts with "REC STOP" says it ended. Every other mark is shown as HH:MM:SS from the latest
# REC START (so a recording split into several files works: put a REC START mark at the start of each
# file). Marks outside any recording show "-". See docs/platform/recording.md.
#
# Marks are plain text. Do not put secrets in them: marks.log is a run record that may be shown.

set -u

KOTA_RUNS="${KOTA_RUNS:-$HOME/kota-runs}"

usage() { sed -n '2,19p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

case "${1:-}" in
  -h | --help) usage; exit 0 ;;
  "") usage >&2; exit 2 ;;
esac

label="$1"; shift
[[ "$label" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$ ]] || die "bad label '$label' (letters, digits, dot, dash, underscore)"
[[ $# -ge 1 ]] || { usage >&2; exit 2; }

dir="$KOTA_RUNS/$label"
log="$dir/marks.log"
[[ -d "$dir" ]] || die "no run folder $dir (create it with: bash ops/run/new-run.sh $label)"

case "$1" in
  --tail)
    n="${2:-20}"
    [[ "$n" =~ ^[0-9]+$ ]] || die "--tail takes a number, got '$n'"
    [[ -s "$log" ]] || { echo "(no marks yet in $log)"; exit 0; }
    tail -n "$n" "$log"
    ;;

  --video)
    [[ -s "$log" ]] || { echo "(no marks yet in $log)"; exit 0; }
    rec_start=""   # epoch seconds of the latest REC START, empty when not recording
    while IFS= read -r line; do
      [[ -n "$line" ]] || continue
      ts="${line%% *}"
      text="${line#* }"
      [[ "$line" == *" "* ]] || text=""
      if ! epoch="$(date -d "$ts" +%s 2>/dev/null)"; then
        printf '%-9s %s\n' "?" "$line"   # a line without a readable time stays visible
        continue
      fi
      if [[ "$text" == "REC START"* ]]; then
        rec_start="$epoch"
        printf '%-9s %s\n' "00:00:00" "$line"
      elif [[ "$text" == "REC STOP"* ]]; then
        if [[ -n "$rec_start" ]]; then
          d=$((epoch - rec_start))
          printf '%02d:%02d:%02d  %s\n' $((d / 3600)) $((d % 3600 / 60)) $((d % 60)) "$line"
        else
          printf '%-9s %s\n' "-" "$line"
        fi
        rec_start=""
      elif [[ -n "$rec_start" && "$epoch" -ge "$rec_start" ]]; then
        d=$((epoch - rec_start))
        printf '%02d:%02d:%02d  %s\n' $((d / 3600)) $((d % 3600 / 60)) $((d % 60)) "$line"
      else
        printf '%-9s %s\n' "-" "$line"
      fi
    done < "$log"
    ;;

  -*)
    die "unknown option '$1' (use --tail, --video or --help)"
    ;;

  *)
    text="$*"
    text="${text//$'\n'/ }"; text="${text//$'\r'/ }"
    [[ -n "${text// /}" ]] || die "empty text"
    stamp="$(date -Is)"
    printf '%s %s\n' "$stamp" "$text" >> "$log" || die "cannot write $log"
    printf 'marked: %s %s\n' "$stamp" "$text"
    ;;
esac
