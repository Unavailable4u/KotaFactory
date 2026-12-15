#!/usr/bin/env bash
# Turn on the repository's git hooks for this clone.
set -euo pipefail

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  cat <<'HELP'
Usage: bash ops/tools/install-hooks.sh
Sets core.hooksPath to .githooks and core.autocrlf to input for this clone,
and makes the hooks executable. Safe to run again.
HELP
  exit 0
fi

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if ! root="$(git -C "$script_dir" rev-parse --show-toplevel)"; then
  echo "install-hooks: not inside a git repository. Clone the repository first." >&2
  exit 1
fi

for hook in commit-msg pre-commit scan_staged.py; do
  if [[ ! -f "$root/.githooks/$hook" ]]; then
    echo "install-hooks: missing .githooks/$hook in $root" >&2
    exit 1
  fi
done

chmod +x "$root/.githooks/commit-msg" "$root/.githooks/pre-commit"
git -C "$root" config core.hooksPath .githooks
git -C "$root" config core.autocrlf input

if ! command -v python3 >/dev/null 2>&1; then
  echo "install-hooks: WARNING python3 not found; every commit will be refused until it is installed." >&2
fi

echo "Hooks installed in $root"
echo "  core.hooksPath = $(git -C "$root" config core.hooksPath)"
echo "  core.autocrlf  = $(git -C "$root" config core.autocrlf)"
echo "Next: bash ops/tools/test-hooks.sh"
