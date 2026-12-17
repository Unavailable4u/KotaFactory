#!/usr/bin/env python3
"""Summarise the proxy usage log (metadata only: no prompts, no keys).

Usage: python ops/proxy/usage_report.py [--label NAME] [--file PATH] [--tail N] [--md]
Default file: $KOTA_RUNS/$RUN_LABEL/proxy-usage.jsonl. With --md the table is Markdown, ready for FACTORY.md.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys
from pathlib import Path


def main(argv=None) -> int:
    runs = Path(os.environ.get("KOTA_RUNS", str(Path.home() / "kota-runs")))
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--label", default=os.environ.get("RUN_LABEL", "dev"))
    ap.add_argument("--file", default="")
    ap.add_argument("--tail", type=int, default=0, help="print the last N lines instead of the summary")
    ap.add_argument("--md", action="store_true", help="Markdown table")
    args = ap.parse_args(argv)
    path = Path(args.file) if args.file else runs / args.label / "proxy-usage.jsonl"
    if not path.is_file():
        print(f"no usage log at {path} (nothing has gone through the proxy yet, or the label differs)")
        return 1
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    if args.tail:
        for r in rows[-args.tail:]:
            print(json.dumps(r))
        return 0
    agg = collections.defaultdict(lambda: {"ok": 0, "err": 0, "pin": 0, "pout": 0, "ms": 0, "deps": set()})
    for r in rows:
        a = agg[r.get("model", "?")]
        a["ok" if r.get("status") == "ok" else "err"] += 1
        a["pin"] += r.get("prompt_tokens") or 0
        a["pout"] += r.get("completion_tokens") or 0
        a["ms"] += r.get("latency_ms") or 0
        a["deps"].add(r.get("deployment", ""))
    first, last = (rows[0].get("ts"), rows[-1].get("ts")) if rows else ("-", "-")
    head = ["Model", "OK", "Errors", "Prompt tokens", "Completion tokens", "Mean ms", "Deployments used"]
    table = []
    for m, a in sorted(agg.items()):
        n = a["ok"] + a["err"]
        table.append([m, a["ok"], a["err"], f"{a['pin']:,}", f"{a['pout']:,}", f"{a['ms'] // n if n else 0:,}", len(a["deps"] - {""})])
    print(f"Proxy usage {first} to {last}: {len(rows)} upstream attempts ({path})\n")
    if args.md:
        print("| " + " | ".join(head) + " |\n|" + "---|" * len(head))
        for r in table:
            print("| " + " | ".join(f"`{c}`" if i == 0 else str(c) for i, c in enumerate(r)) + " |")
    else:
        widths = [max(len(str(x)) for x in col) for col in zip(head, *table)]
        print("  ".join(h.ljust(w) for h, w in zip(head, widths)))
        for r in table:
            print("  ".join(str(c).ljust(w) for c, w in zip(r, widths)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
