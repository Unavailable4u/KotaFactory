#!/usr/bin/env bash
# Prepare WSL2 Ubuntu 24.04 for running the kickoff harness. Safe to run again.
set -Eeuo pipefail

usage() {
  cat <<'HELP'
Usage: bash ops/platform/setup-wsl.sh
Installs apt packages, clones or updates the kickoff repository, creates the
Python 3.12 venv, installs the harness requirements and Chromium, and creates
the run and secrets folders. Run as your normal user; it uses sudo where needed.
Folders: KOTA_HOME (~/kota), KOTA_RUNS (~/kota-runs), KOTA_SECRETS (~/kota-secrets).
HELP
}

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  usage
  exit 0
fi
if (( $# )); then
  usage >&2
  exit 2
fi

KOTA_HOME="${KOTA_HOME:-$HOME/kota}"
KOTA_RUNS="${KOTA_RUNS:-$HOME/kota-runs}"
KOTA_SECRETS="${KOTA_SECRETS:-$HOME/kota-secrets}"
KICKOFF_URL="https://github.com/band-ai/starfield-buildathon-2026.git"
APT_PACKAGES=(python3.12 python3.12-venv python3-pip git curl jq build-essential unzip)
kickoff="$KOTA_HOME/starfield-buildathon-2026"
venv="$KOTA_HOME/.venv"

step() { printf '\n[%s/6] %s\n' "$1" "$2"; }
run() {
  printf '  > %s\n' "$*"
  "$@"
}
die() {
  echo "setup-wsl: $*" >&2
  exit 1
}

if (( EUID == 0 )); then
  die "run as your normal user, not as root or with sudo."
fi
for dir in "$KOTA_HOME" "$KOTA_RUNS" "$KOTA_SECRETS"; do
  if [[ "$(realpath -m -- "$dir")/" == /mnt/* ]]; then
    die "$dir is on a Windows drive. Use a folder in the Linux filesystem."
  fi
done
trap 'echo "setup-wsl: stopped at the step above. Fix the error and run it again." >&2' ERR

step 1 "apt packages"
missing=()
for package in "${APT_PACKAGES[@]}"; do
  state="$(dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null || true)"
  if [[ "$state" != "installed" ]]; then
    missing+=("$package")
  fi
done
if (( ${#missing[@]} )); then
  run sudo apt-get update
  run sudo apt-get install -y "${missing[@]}"
else
  echo "  all packages already installed"
fi

step 2 "kickoff repository"
mkdir -p "$KOTA_HOME"
if [[ -d "$kickoff/.git" ]]; then
  run git -C "$kickoff" pull --ff-only
elif [[ -e "$kickoff" ]]; then
  die "$kickoff exists but is not a git clone. Move it aside and run again."
else
  run git clone "$KICKOFF_URL" "$kickoff"
fi

step 3 "Python 3.12 venv"
version=""
if [[ -x "$venv/bin/python" && -x "$venv/bin/pip" ]]; then
  version="$("$venv/bin/python" -I -c 'import sys; print("%d.%d" % sys.version_info[:2])' || true)"
fi
if [[ "$version" == "3.12" ]]; then
  echo "  keeping $venv"
else
  run python3.12 -m venv --clear "$venv"
fi

step 4 "harness requirements"
run "$venv/bin/python" -I -m pip install -r "$kickoff/harness/requirements.txt"

step 5 "Chromium for Playwright"
echo "  Browser libraries need root. Playwright runs apt-get through sudo itself."
# The dry run only reports; it exits 1 when something is missing.
"$venv/bin/python" -I -m playwright install-deps --dry-run chromium | sed 's/^/    /' || true
run "$venv/bin/python" -I -m playwright install --with-deps chromium

step 6 "run and secrets folders"
mkdir -p "$KOTA_RUNS"
if [[ -d "$KOTA_SECRETS" && ! -O "$KOTA_SECRETS" ]]; then
  echo "  $KOTA_SECRETS belongs to another user; left as it is"
else
  mkdir -p "$KOTA_SECRETS"
  chmod 700 "$KOTA_SECRETS"
fi

printf '\nSetup finished.\n'
echo "  kickoff : $kickoff"
echo "  venv    : $venv"
echo "  runs    : $KOTA_RUNS"
echo "  secrets : $KOTA_SECRETS"
if ! command -v docker >/dev/null 2>&1; then
  echo "  Docker  : NOT FOUND. This script does not install it; see docs/00-START-HERE.md."
fi
echo "Next: bash ops/platform/doctor.sh"
