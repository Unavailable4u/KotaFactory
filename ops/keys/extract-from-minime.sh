#!/usr/bin/env bash
# Copy only the whitelisted variable names from the MiniMe .env into the key vault.
# Prints counts and NAMES only. It never prints a value.
#
# Usage:
#   bash ops/keys/extract-from-minime.sh "<path to MiniMe backend/.env>" [--force]
#   bash ops/keys/extract-from-minime.sh "<path to MiniMe backend/.env>" --list-names
#
# Quote the path if it contains spaces.
# The vault is ~/kota-secrets/keys.env (mode 600) unless KOTA_SECRETS points elsewhere.
set -Eeuo pipefail

die() { echo "error: $*" >&2; exit 1; }

src=""
force=0
list=0
for arg in "$@"; do
  case "$arg" in
    --force) force=1 ;;
    --list-names) list=1 ;;
    -h|--help) sed -n '2,12p' "${BASH_SOURCE[0]}"; exit 0 ;;
    -*) die "unknown option: $arg" ;;
    *) [ -z "$src" ] || die "more than one path given; quote the path if it has spaces"
       src="$arg" ;;
  esac
done
[ -n "$src" ] || die "give the path to the MiniMe .env (see --help)"
[ -f "$src" ] || die "no such file: $src"
command -v python3 >/dev/null 2>&1 || die "python3 not found"

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
whitelist="$here/whitelist.txt"
[ -f "$whitelist" ] || die "missing $whitelist"

vault="${KOTA_SECRETS:-$HOME/kota-secrets}"
dest="$vault/keys.env"

if [ "$list" -eq 0 ]; then
  umask 077
  mkdir -p "$vault"
  chmod 700 "$vault"
  if [ -e "$dest" ] && [ "$force" -eq 0 ]; then
    die "$dest already exists. Use --force to replace it."
  fi
fi

python3 -I - "$src" "$whitelist" "$dest" "$list" <<'PY'
import os, sys

src, whitelist, dest, list_only = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] == "1"


def parse_env(path):
    """Return {name: value}. Handles 'export ', quotes, CRLF and a BOM. Never prints."""
    out = {}
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for raw in fh:
            line = raw.rstrip("\r\n").strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].lstrip()
            if "=" not in line:
                continue
            name, value = line.split("=", 1)
            name = name.strip()
            value = value.strip()
            if not name.replace("_", "").isalnum():
                continue
            if value[:1] in ("'", '"'):
                quote = value[0]
                end = value.find(quote, 1)
                value = value[1:end] if end != -1 else value[1:]
            else:
                cut = value.find(" #")
                if cut != -1:
                    value = value[:cut]
                value = value.strip()
            out[name] = value
    return out


env = parse_env(src)

if list_only:
    names = sorted(env)
    print(f"{len(names)} names in the source file (values are never shown):")
    for n in names:
        print(n)
    sys.exit(0)

wanted = []
with open(whitelist, encoding="utf-8") as fh:
    for line in fh:
        line = line.strip()
        if line and not line.startswith("#"):
            wanted.append(line)

copied, missing, empty = [], [], []
lines = []
for name in wanted:
    if name not in env:
        missing.append(name)
    elif env[name] == "":
        empty.append(name)
    else:
        copied.append(name)
        lines.append(f"{name}={env[name]}\n")

if not copied:
    print("Nothing copied: none of the whitelisted names has a value in the source file.", file=sys.stderr)
    print("Run again with --list-names to see which names the file really uses.", file=sys.stderr)
    sys.exit(2)

tmp = dest + ".tmp"
fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
    fh.writelines(lines)
os.chmod(tmp, 0o600)
os.replace(tmp, dest)

print(f"Copied {len(copied)} of {len(wanted)} whitelisted names to {dest} (mode 600).")
print("Copied:")
for n in copied:
    print(f"  {n}")
if missing:
    print(f"Not found in the source ({len(missing)}):")
    for n in missing:
        print(f"  {n}")
if empty:
    print(f"Found but empty ({len(empty)}):")
    for n in empty:
        print(f"  {n}")
if missing:
    print("If a name you expected is missing, its spelling in the source differs.")
    print("Run with --list-names, compare, and tell the patch author the exact names.")
PY
