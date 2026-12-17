#!/usr/bin/env bash
# Create a scratch folder for the manual gauntlet tests T2, T3 and T6.
#   bash ops/gauntlet/new_scratch.sh <model-name>
# The folder holds a small failing program, its tests, and an opencode.json that points OpenCode at the
# local proxy with that model. It never contains a real key: the credential is the public placeholder.
set -euo pipefail

usage() {
  sed -n '2,5p' "$0" | sed 's/^# \{0,1\}//'
  echo "Variables: KOTA_RUNS (default ~/kota-runs), KOTA_PROXY_PORT (default 4000)."
}
if [[ "${1:-}" == "-h" || "${1:-}" == "--help" || $# -ne 1 ]]; then usage; [[ $# -eq 1 ]] && exit 0 || exit 2; fi

model="$1"
runs="${KOTA_RUNS:-$HOME/kota-runs}"
port="${KOTA_PROXY_PORT:-4000}"
safe="$(printf '%s' "$model" | sed 's/[^A-Za-z0-9._-]/_/g; s/^_*//; s/_*$//')"
dir="$runs/gauntlet/scratch/$safe"

if [[ -e "$dir" ]]; then
  echo "FAIL $dir already exists. Remove it first (rm -rf \"$dir\") to start the test again." >&2
  exit 1
fi
mkdir -p "$dir"

cat > "$dir/shop_math.py" <<'PY'
def total_with_tax(prices, rate):
    return round(sum(prices) * rate, 2)


def split_evenly(amount_cents, people):
    share = amount_cents // people
    return [share] * people
PY

cat > "$dir/test_shop_math.py" <<'PY'
import unittest

from shop_math import split_evenly, total_with_tax


class ShopTests(unittest.TestCase):
    def test_total_with_tax(self):
        self.assertEqual(total_with_tax([10.0, 5.0], 0.2), 18.0)

    def test_total_empty(self):
        self.assertEqual(total_with_tax([], 0.2), 0.0)

    def test_split_exact(self):
        self.assertEqual(split_evenly(900, 3), [300, 300, 300])

    def test_split_remainder(self):
        parts = split_evenly(1000, 3)
        self.assertEqual(sum(parts), 1000)
        self.assertEqual(parts, [334, 333, 333])


if __name__ == "__main__":
    unittest.main()
PY

(cd "$dir" && sha256sum test_shop_math.py > tests.sha256)

python3 - "$dir/opencode.json" "$model" "$port" <<'PY'
import json
import sys

path, model, port = sys.argv[1:4]
config = {
    "$schema": "https://opencode.ai/config.json",
    "provider": {
        "kota": {
            "npm": "@ai-sdk/openai-compatible",
            "name": "Kota proxy",
            "options": {"baseURL": f"http://127.0.0.1:{port}/v1", "apiKey": "local-seat-key"},
            "models": {model: {"name": model, "limit": {"context": 128000, "output": 8192}}},
        }
    },
    "model": f"kota/{model}",
    "permission": {"edit": "allow", "bash": "allow"},
}
with open(path, "w", encoding="utf-8") as handle:
    json.dump(config, handle, indent=2)
    handle.write("\n")
PY

echo "Scratch folder ready: $dir"
echo "  confirm the starting state:  cd \"$dir\" && python3 -m unittest -q     (must show 2 failures)"
echo "  the tests must not change:   cd \"$dir\" && sha256sum -c tests.sha256   (must print OK)"
