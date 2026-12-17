#!/usr/bin/env python3
"""Turn gauntlet result files into the Markdown rows of docs/status/gauntlet-results.md.

    python3 ops/gauntlet/summarize.py            # latest result per model
    python3 ops/gauntlet/summarize.py --all      # every result file, oldest first

Reads $KOTA_RUNS/gauntlet/*.json (default ~/kota-runs/gauntlet). Prints the automated columns
(T1, T2a, T4, T5, T7); the manual columns T2, T3 and T6 are left as "-" for you to fill in.
A score followed by * is TAINTED: part of that test was answered by a fallback model, so it does
not describe the model in the row. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

AUTO = ("T1", "T2a", "T4", "T5", "T7")


def load(folder: Path):
    rows = []
    for path in sorted(folder.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(data, dict) and "model" in data and "scores" in data:
            rows.append((data.get("started_utc", ""), path.name, data))
    return sorted(rows)  # (start time, file name) never tie, so the dicts are never compared


def cell(data: dict, test: str) -> str:
    if test not in data["scores"]:
        return "-"
    star = "*" if test in data.get("tainted", []) else ""
    return f"{data['scores'][test]}{star}"


def main(argv=None) -> int:
    runs = Path(os.environ.get("KOTA_RUNS", "~/kota-runs")).expanduser()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", default=str(runs / "gauntlet"))
    ap.add_argument("--all", action="store_true", help="every result file, not only the latest per model")
    args = ap.parse_args(argv)
    folder = Path(args.dir).expanduser()
    rows = load(folder) if folder.is_dir() else []
    if not rows:
        print(f"No result files in {folder}. Run: python3 ops/gauntlet/run_gauntlet.py <model-name>")
        return 1
    if not args.all:
        latest = {}
        for row in rows:
            latest[row[2]["model"]] = row
        rows = [latest[name] for name in sorted(latest)]
    print("| Model | " + " | ".join(AUTO) + " | T2 | T3 | T6 | Result file |")
    print("|---|" + "---|" * (len(AUTO) + 3) + "---|")
    for _, name, data in rows:
        print(f"| `{data['model']}` | " + " | ".join(cell(data, t) for t in AUTO) + f" | - | - | - | {name} |")
    print("\n`*` = tainted: some answers came from a fallback model; rerun that test when the model's own keys answer.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
