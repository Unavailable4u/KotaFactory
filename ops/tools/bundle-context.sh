#!/usr/bin/env bash
# Print everything a chat assistant without repository access needs for one patch.
set -euo pipefail

usage() {
  cat <<'HELP'
Usage: bash ops/tools/bundle-context.sh <PATCH_ID>
Example: bash ops/tools/bundle-context.sh P-A00 > patches/out/P-A00-context.txt
Prints README, the context briefing, the output contract, the prompt, the patch
spec and the files under its "Read first" heading that exist in this repository.
HELP
}

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  usage
  exit 0
fi
if (( $# != 1 )); then
  usage >&2
  exit 2
fi

id="$1"
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
spec="patches/$id.md"

if [[ ! "$id" =~ ^[A-Z]-[A-Z0-9]+$ || ! -f "$spec" ]]; then
  echo "bundle-context: unknown patch id '$id' (no such spec in patches/)." >&2
  echo "Known ids:" >&2
  for file in patches/?-*.md; do
    name="${file##*/}"
    echo "  ${name%.md}" >&2
  done
  exit 2
fi

protocol="docs/07-PATCH-PROTOCOL.md"
prompt="prompts/ai-patch-request.md"
for file in README.md docs/01-CONTEXT.md "$protocol" "$prompt"; do
  if [[ ! -f "$file" ]]; then
    echo "bundle-context: required file missing: $file" >&2
    exit 1
  fi
done

section="$(awk '/^## /{ keep = /^## 3\./ } keep' "$protocol")"
if [[ -z "$section" ]]; then
  echo "bundle-context: section 3 not found in $protocol" >&2
  exit 1
fi

declare -A printed=()
header() { printf '\n===== %s =====\n\n' "$1"; }
emit() {
  if [[ -z "${printed[$1]:-}" ]]; then
    printed[$1]=1
    header "FILE: $1"
    cat -- "$1"
  fi
}

emit README.md
emit docs/01-CONTEXT.md
header "FILE: $protocol (section 3 only)"
printf '%s\n' "$section"
header "PROMPT: $prompt"
sed "s/PATCH_ID/$id/g" "$prompt"
emit "$spec"

# The first word of each "Read first" bullet is a file, a folder or a glob.
missing=()
while IFS= read -r entry; do
  read -r path _ <<<"$entry"
  path="${path//\`/}"
  path="${path%,}"
  matches=()
  if [[ -n "$path" && "$path" != /* && "$path" != *..* ]]; then
    if [[ -d "$path" ]]; then
      mapfile -t matches < <(find "$path" -type f ! -name .gitkeep | LC_ALL=C sort)
    elif [[ -f "$path" ]]; then
      matches=("$path")
    elif [[ "$path" == *'*'* ]]; then
      mapfile -t matches < <(compgen -G "$path" | LC_ALL=C sort)
    fi
  fi
  if (( ${#matches[@]} == 0 )); then
    missing+=("$entry")
    continue
  fi
  for file in "${matches[@]}"; do
    emit "$file"
  done
done < <(awk '/^## /{ keep = /^## Read first/; next } keep && sub(/^- /, "")' "$spec")

if (( ${#missing[@]} )); then
  header "NOT INCLUDED (listed under Read first, not found in this repository)"
  printf -- '- %s\n' "${missing[@]}"
  echo
  echo "Paste these by hand if the patch needs them."
fi
