#!/usr/bin/env bash
# Check the git hooks in a throwaway repository. Does not touch this repository.
set -euo pipefail

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  cat <<'HELP'
Usage: bash ops/tools/test-hooks.sh
Creates a temporary repository, installs the hooks there and runs four cases.
Prints PASS or FAIL per case. Exit code 0 only if all four pass.
HELP
  exit 0
fi

kit="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

# Ignore the caller's git settings so the result depends only on the hooks.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_EDITOR KOTA_ALLOW_ODD_MSG
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1

repo="$tmp/repo"
git init -q -b main "$repo"
mkdir -p "$repo/ops/tools"
cp -R "$kit/.githooks" "$repo/.githooks"
cp "$kit/ops/tools/install-hooks.sh" "$repo/ops/tools/"
cd "$repo"
git config user.name "Hook Test"
git config user.email "hook-test@example.invalid"
bash ops/tools/install-hooks.sh >/dev/null

failures=0
output=""

pass() { echo "PASS  $1"; }
fail() {
  echo "FAIL  $1"
  printf '%s\n' "$output" | sed 's/^/      /'
  failures=$((failures + 1))
}

# A rejection only counts if the expected rule caused it, not some other error.
expect_rejected() {
  local label="$1" rule="$2"
  shift 2
  if output="$("$@" 2>&1)"; then
    fail "$label"
  elif grep -qF -- "$rule" <<<"$output"; then
    pass "$label"
  else
    fail "$label"
  fi
}

expect_rejected "co-author line in message is rejected" "rule matched: co-authored-by:" \
  git commit --allow-empty -m $'test\n\nCo-authored-by: Someone <a@b.c>'

# Assembled from fragments so this file holds no credential-shaped literal.
fake="s""k-$(printf 'a1%.0s' 1 2 3 4 5 6 7 8 9 10 11 12)"
printf 'value: %s\n' "$fake" >notes.txt
git add notes.txt
expect_rejected "staged fake key is rejected" "notes.txt:1: sk-key" git commit -m "add notes"
if grep -qF -- "$fake" <<<"$output"; then
  output="the hook printed the matched value"
  fail "hook output hides the matched value"
fi
git rm -q --cached notes.txt

echo "hello" >hello.txt
git add hello.txt
if output="$(git commit -m "add hello" 2>&1)"; then
  pass "normal commit passes"
else
  fail "normal commit passes"
fi

mkdir vault
echo "x" >vault/x
git add -f vault/x
expect_rejected "staged vault/x is rejected" "vault/x: vault-path" git commit -m "add vault file"

if (( failures )); then
  echo "$failures check(s) failed." >&2
  exit 1
fi
