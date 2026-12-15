#!/usr/bin/env bash
# Report whether this WSL environment is ready. Changes nothing in your settings.
set -euo pipefail

usage() {
  cat <<'HELP'
Usage: bash ops/platform/doctor.sh
Prints a PASS/WARN/FAIL table. Exit code 1 if any row is FAIL.
The Docker row runs the hello-world image, which downloads it the first time.
Folders: KOTA_HOME (~/kota), KOTA_RUNS (~/kota-runs).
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
if (( EUID == 0 )); then
  echo "doctor: run as your normal user; as root it cannot tell whether Docker needs sudo." >&2
  exit 2
fi

KOTA_HOME="${KOTA_HOME:-$HOME/kota}"
KOTA_RUNS="${KOTA_RUNS:-$HOME/kota-runs}"
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
kickoff="$KOTA_HOME/starfield-buildathon-2026"
python="$KOTA_HOME/.venv/bin/python"
setup_hint="run: bash ops/platform/setup-wsl.sh"
fails=0
warns=0

row() {
  printf '%-4s  %-28s  %s\n' "$1" "$2" "$3"
  case "$1" in
    FAIL) fails=$((fails + 1)) ;;
    WARN) warns=$((warns + 1)) ;;
  esac
}
last_line() { printf '%s\n' "$1" | awk 'NF { line = $0 } END { print substr(line, 1, 100) }'; }
# Free space in whole GB (10^9 bytes) on the filesystem holding a path.
free_gb() { df -Pk -- "$1" | awk 'NR == 2 { printf "%d", $4 * 1024 / 1e9 }'; }

check_wsl() {
  local release
  release="$(cat /proc/sys/kernel/osrelease)"
  case "${release,,}" in
    *wsl2* | *microsoft-standard*) row PASS "WSL version 2" "kernel $release" ;;
    *microsoft*) row FAIL "WSL version 2" "this is WSL 1; PowerShell: wsl --set-version Ubuntu-24.04 2" ;;
    *) row FAIL "WSL version 2" "not running inside WSL (kernel $release)" ;;
  esac
}

check_ubuntu() {
  local id version
  # shellcheck source=/dev/null
  read -r id version < <(. /etc/os-release && echo "${ID:-unknown} ${VERSION_ID:-0}") || { id=unknown; version=0; }
  if [[ "$id" != "ubuntu" ]]; then
    row FAIL "Ubuntu 24.04" "found: $id $version"
  elif [[ "$version" == "24.04" ]]; then
    row PASS "Ubuntu 24.04" "ubuntu $version"
  elif dpkg --compare-versions "$version" gt 24.04; then
    row WARN "Ubuntu 24.04" "ubuntu $version is newer; the kit was written for 24.04"
  else
    row FAIL "Ubuntu 24.04" "ubuntu $version is older than 24.04"
  fi
}

check_python() {
  local version=""
  if [[ -x "$python" ]]; then
    version="$("$python" -I -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])' 2>/dev/null || true)"
  fi
  if [[ "$version" == 3.12.* ]]; then
    row PASS "Python 3.12 in venv" "$version"
  else
    row FAIL "Python 3.12 in venv" "${version:-no working venv at $KOTA_HOME/.venv}; $setup_hint"
  fi
}

check_harness() {
  local out
  if [[ ! -x "$python" || ! -d "$kickoff/harness" ]]; then
    row FAIL "python -m harness --help" "venv or kickoff clone missing; $setup_hint"
  elif out="$(cd "$kickoff" && PYTHONDONTWRITEBYTECODE=1 timeout 60 "$python" -m harness --help 2>&1)"; then
    row PASS "python -m harness --help" "$kickoff"
  else
    row FAIL "python -m harness --help" "$(last_line "$out")"
  fi
}

check_docker() {
  local out fix
  if ! command -v docker >/dev/null 2>&1; then
    row FAIL "Docker daemon" "docker not found; see docs/00-START-HERE.md"
    row FAIL "docker run hello-world" "not run"
    return
  fi
  # "docker version" asks the daemon for its version, so it fails without one.
  if ! out="$(timeout 30 docker version --format '{{.Server.Version}}' 2>&1)"; then
    if grep -qi 'permission denied' <<<"$out"; then
      fix="permission denied: sudo usermod -aG docker \$USER, then wsl --shutdown"
    else
      fix="not reachable: start Docker Desktop (WSL integration on) or: sudo systemctl start docker"
    fi
    row FAIL "Docker daemon" "$fix"
    row FAIL "docker run hello-world" "not run"
    return
  fi
  row PASS "Docker daemon" "server $(last_line "$out")"
  if out="$(timeout 120 docker run --rm hello-world 2>&1)"; then
    row PASS "docker run hello-world" "works without sudo"
  else
    # The last line of a docker error is often just "see --help".
    row FAIL "docker run hello-world" "$(last_line "$(grep -m1 -i 'error' <<<"$out" || echo "$out")")"
  fi
}

check_chromium() {
  local out
  if [[ ! -x "$python" ]]; then
    row FAIL "Playwright Chromium" "no venv; $setup_hint"
  elif out="$(timeout 90 "$python" -I -c '
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    p.chromium.launch().close()
' 2>&1)"; then
    row PASS "Playwright Chromium" "starts headless"
  else
    row FAIL "Playwright Chromium" "does not start; $setup_hint"
  fi
}

# Result repositories are created outside this clone, so the global value matters.
check_git() {
  local name email global_name global_email crlf global_crlf
  name="$(git -C "$repo" config --get user.name || true)"
  email="$(git -C "$repo" config --get user.email || true)"
  global_name="$(git -C / config --get user.name || true)"
  global_email="$(git -C / config --get user.email || true)"
  if [[ -z "$name" || -z "$email" || "$name" == "YOUR REAL NAME" || "$email" == "your-github-email@example.com" ]]; then
    row FAIL "git identity" "set it: git config --global user.name / user.email"
  elif [[ -z "$global_name" || -z "$global_email" ]]; then
    row WARN "git identity" "set for this clone only; also set it with --global"
  else
    row PASS "git identity" "$name <$email>"
  fi

  crlf="$(git -C "$repo" config --get core.autocrlf || true)"
  global_crlf="$(git -C / config --get core.autocrlf || true)"
  if [[ "$crlf" != "input" ]]; then
    row FAIL "git core.autocrlf=input" "run: git config --global core.autocrlf input"
  elif [[ "$global_crlf" != "input" ]]; then
    row WARN "git core.autocrlf=input" "set for this clone only; also set it with --global"
  else
    row PASS "git core.autocrlf=input" "input"
  fi
}

check_disk() {
  local linux windows
  linux="$(free_gb "$HOME")"
  if (( linux > 30 )); then
    row PASS "Free disk over 30 GB" "$linux GB"
  else
    row FAIL "Free disk over 30 GB" "$linux GB free"
  fi
  # The WSL virtual disk grows on a Windows drive, usually C:, which may be fuller.
  if [[ -d /mnt/c ]] && windows="$(free_gb /mnt/c 2>/dev/null)" && [[ -n "$windows" ]]; then
    if (( windows > 30 )); then
      row PASS "Free disk on Windows C:" "$windows GB"
    else
      row WARN "Free disk on Windows C:" "$windows GB; the WSL disk may be stored there"
    fi
  fi
}

check_memory() {
  local tenths
  tenths="$(awk '/^MemTotal:/ { printf "%d", $2 * 1024 / 1e8 }' /proc/meminfo)"
  if (( tenths > 80 )); then
    row PASS "Memory over 8 GB" "$((tenths / 10)).$((tenths % 10)) GB"
  else
    row WARN "Memory over 8 GB" "$((tenths / 10)).$((tenths % 10)) GB; raise memory= in .wslconfig"
  fi
}

check_paths() {
  local dir bad=""
  for dir in "$repo" "$KOTA_HOME" "$KOTA_RUNS"; do
    if [[ "$(realpath -m -- "$dir")/" == /mnt/* ]]; then
      bad+="$dir "
    fi
  done
  if [[ -z "$bad" ]]; then
    row PASS "Paths not under /mnt/" "$repo"
  else
    row FAIL "Paths not under /mnt/" "move to the Linux filesystem: $bad"
  fi
}

check_line_endings() {
  local bad
  bad="$(cd "$repo" && find ops -type f -name '*.sh' -exec grep -lU $'\r' {} + || true)"
  if [[ -z "$bad" ]]; then
    row PASS "LF endings in ops/**/*.sh" "no CRLF"
  else
    row FAIL "LF endings in ops/**/*.sh" "CRLF in: ${bad//$'\n'/ }"
  fi
}

check_systemd() {
  local state
  state="$(systemctl is-system-running 2>/dev/null || true)"
  row INFO "systemd" "${state:-not available}"
}

check_wsl
check_ubuntu
check_python
check_harness
check_docker
check_chromium
check_git
check_disk
check_memory
check_paths
check_line_endings
check_systemd

printf '\n%d FAIL, %d WARN\n' "$fails" "$warns"
if (( fails )); then
  exit 1
fi
