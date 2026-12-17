#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: render-dispatch.sh <template> <label> [stage]
Prints the dispatch text to copy. Word count and reminder go to stderr.
Stage (1-4) is needed for per-stage and baseline templates.
Environment: KOTA_HOME (default ~/kota), KOTA_RUNS (default ~/kota-runs).
EOF
}
if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then usage; exit 0; fi
if [[ $# -lt 2 || $# -gt 3 ]]; then usage >&2; exit 2; fi

exec python3 - "$@" <<'PY'
import json, os, re, sys
from pathlib import Path

def die(msg):
    sys.exit("error: " + msg)

template, label = Path(sys.argv[1]), sys.argv[2]
stage = sys.argv[3] if len(sys.argv) > 3 else None
if stage not in (None, "1", "2", "3", "4"):
    die("stage must be 1, 2, 3 or 4")
home = Path(os.environ.get("KOTA_HOME", "~/kota")).expanduser().resolve()
run = Path(os.environ.get("KOTA_RUNS", "~/kota-runs")).expanduser().resolve() / label
try:
    meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
    text = template.read_text(encoding="utf-8")
except (OSError, ValueError) as exc:
    die(str(exc))
track = meta.get("track")
if track not in ("exposure", "toy"):
    die("run.json needs track: exposure or toy")
if f"Track: {track}\n" not in text:
    die(f"template does not match run track '{track}'")

kickoff = home / "starfield-buildathon-2026"
result = run / "result"
mode = " --mode isolated" if track == "exposure" else ""
values = {
    "WORKSPACE": str(run),
    "RESULT": str(result),
    "EVIDENCE": str(result / "evidence"),
    "KICKOFF": str(kickoff),
    "CHECK_CMD": f"cd '{kickoff}' && '{home}/.venv/bin/python' -m harness run --track {track} "
                 f"--repo '{result}' --stage N{mode} --out '{run}/checks/<new folder>'",
}
if stage:
    values["STAGE"] = stage
text = re.sub(r"<!--.*?-->\n?", "", text, flags=re.S)
text = re.sub(r"\{\{(\w+)\}\}", lambda m: values.get(m[1], m[0]), text)
if "{{" in text:
    die("unreplaced placeholder (did you give a stage number?)")
print(text, end="")
print(f"\n[{len(text.split())} words] After sending this, touch nothing.", file=sys.stderr)
PY
