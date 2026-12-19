#!/usr/bin/env python3
"""Usage report for one run: tokens, requests, 429s, fallbacks, time and spend, from the proxy's own log.

    python3 ops/run/usage-report.py <label> [--file PATH] [--no-write]
    python3 ops/run/usage-report.py --selftest

Reads $KOTA_RUNS/<label>/proxy-usage.jsonl (one metadata line per upstream attempt: no prompts, no keys; see
ops/proxy/kota_usage.py) and $KOTA_RUNS/<label>/run.json. Prints the report and writes usage-report.md and
usage-report.json into the run folder (never into the result repository). The Markdown has a section that can be pasted
into FACTORY.md. `harness usage` cannot see OpenCode seats, so this is the measured replacement.

What the numbers are:
  * One log line is one upstream attempt. A request that falls back or retries shows as several lines.
  * Tokens are the provider's own counts on the lines that succeeded. A failed attempt has none.
  * "Fallbacks" are ESTIMATED: an ok line for model B that follows, within 10 seconds, an error line for another
    model A is counted as "A -> B". With several seats talking at once the pairing can be wrong by a few.
  * Spend is 0.00 USD (free keys) unless the model is listed in ops/run/prices.json, which is empty by default:
    {"<model name>": {"prompt_per_million": 0.10, "completion_per_million": 0.40}}
  * Per seat: only if the log lines carry a "seat" field (see docs/status/usage-howto.md for why they do not yet).
    Without it the table is per model, and the seats are listed from the mandates' Model lines.
Exit code: 0 report written, 1 nothing to report (no log or no rows), 2 bad arguments or a log that cannot be read.
Python 3.9 or newer, standard library only.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import platform
import sys
import tempfile
from pathlib import Path

FALLBACK_WINDOW_S = 10
KIT = Path(__file__).resolve().parents[2]


def parse_ts(text):
    try:
        return dt.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        try:
            t = dt.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
            return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
        except ValueError:
            return None


def read_rows(path: Path):
    rows, bad = [], 0
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                bad += 1
                continue
            if isinstance(row, dict):
                row["_t"] = parse_ts(row.get("ts"))
                rows.append(row)
            else:
                bad += 1
    return rows, bad


def num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else 0


def load_prices():
    path = Path(__file__).with_name("prices.json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def seats_by_model(result: Path):
    """model -> sorted seat names, from the Model: line of each mandate in the result repository."""
    out = collections.defaultdict(list)
    for f in sorted((result / "mandates").glob("*.md")) if (result / "mandates").is_dir() else []:
        try:
            head = f.read_text(encoding="utf-8", errors="replace").splitlines()[:6]
        except OSError:
            continue
        for line in head:
            if line.lower().startswith("model:"):
                out[line.split(":", 1)[1].strip().strip("`")].append(f.stem)
    return out


def fallbacks(rows):
    """Estimate (A, B) pairs: an ok line for B shortly after an unused error line for another model A."""
    pending, pairs, retries = [], collections.Counter(), 0
    for r in rows:
        t = r.get("_t")
        if t is None:
            continue
        pending = [(pt, pm) for pt, pm in pending if (t - pt).total_seconds() <= FALLBACK_WINDOW_S]
        if r.get("status") != "ok":
            pending.append((t, r.get("model", "?")))
            continue
        if pending:
            pt, pm = pending.pop()  # the most recent error
            if pm == r.get("model", "?"):
                retries += 1
            else:
                pairs[(pm, r.get("model", "?"))] += 1
    return pairs, retries


def hardware():
    cpu, mem = "", ""
    try:
        for line in Path("/proc/cpuinfo").read_text(errors="replace").splitlines():
            if line.lower().startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
        for line in Path("/proc/meminfo").read_text(errors="replace").splitlines():
            if line.startswith("MemTotal"):
                mem = f"{int(line.split()[1]) / 1048576:.1f} GB"
                break
    except (OSError, ValueError):
        pass
    return {"cpu": cpu or platform.processor() or "unknown", "cores": os.cpu_count() or 0, "memory_visible_to_wsl": mem or "unknown",
            "os": f"{platform.system()} {platform.release()}"}


def build(label: str, rows, bad: int, run_json: dict, prices: dict, seat_map, path: Path):
    models = collections.OrderedDict()
    seats = collections.OrderedDict()
    hours = collections.Counter()
    finish = collections.Counter()
    http_errors = collections.Counter()
    no_tokens = 0

    def slot(table, name):
        return table.setdefault(name, {"ok": 0, "errors": 0, "http_429": 0, "prompt": 0, "completion": 0, "tool_calls": 0})

    for r in rows:
        m = r.get("model") or "?"
        for table, name in ((models, m), (seats, r.get("seat"))):
            if name is None:
                continue
            a = slot(table, name)
            if r.get("status") == "ok":
                a["ok"] += 1
                a["prompt"] += num(r.get("prompt_tokens"))
                a["completion"] += num(r.get("completion_tokens"))
                a["tool_calls"] += num(r.get("tool_calls"))
            else:
                a["errors"] += 1
                if r.get("http") == 429:
                    a["http_429"] += 1
        if r.get("status") == "ok":
            finish[str(r.get("finish"))] += 1
            if r.get("prompt_tokens") is None:
                no_tokens += 1
        else:
            http_errors[str(r.get("http") or r.get("error") or "unknown")] += 1
        if r.get("_t"):
            hours[r["_t"].strftime("%Y-%m-%dT%H:00Z")] += 1

    times = [r["_t"] for r in rows if r.get("_t")]
    first, last = (min(times), max(times)) if times else (None, None)
    span_h = max((last - first).total_seconds(), 60) / 3600 if first else 0
    start = parse_ts(run_json.get("start_utc"))

    spend_total, spend_by_model = 0.0, {}
    for m, a in models.items():
        p = prices.get(m) or {}
        cost = a["prompt"] / 1e6 * num(p.get("prompt_per_million")) + a["completion"] / 1e6 * num(p.get("completion_per_million"))
        spend_by_model[m] = round(cost, 4)
        spend_total += cost
    pairs, retries = fallbacks(rows)
    total_prompt = sum(a["prompt"] for a in models.values())
    total_completion = sum(a["completion"] for a in models.values())
    total_rows = len(rows)

    return {
        "label": label,
        "track": run_json.get("track"),
        "log": str(path),
        "run_started_utc": run_json.get("start_utc"),
        "first_request_utc": first.strftime("%Y-%m-%dT%H:%M:%SZ") if first else None,
        "last_request_utc": last.strftime("%Y-%m-%dT%H:%M:%SZ") if last else None,
        "window_hours": round(span_h, 2),
        "rows_before_run_start": sum(1 for t in times if start and t < start),
        "attempts": total_rows,
        "unreadable_lines": bad,
        "ok_without_token_counts": no_tokens,
        "requests_per_hour": round(total_rows / span_h, 1) if span_h else 0,
        "peak_hour_utc": hours.most_common(1)[0][0] if hours else None,
        "peak_hour_attempts": max(hours.values()) if hours else 0,
        "attempts_per_hour_utc": dict(sorted(hours.items())),
        "totals": {"ok": sum(a["ok"] for a in models.values()), "errors": sum(a["errors"] for a in models.values()),
                   "http_429": sum(a["http_429"] for a in models.values()), "prompt_tokens": total_prompt,
                   "completion_tokens": total_completion, "total_tokens": total_prompt + total_completion},
        "per_model": models,
        "per_seat": seats,
        "seats_by_model": {k: v for k, v in seat_map.items()},
        "errors_by_code": dict(http_errors),
        "finish_reasons": dict(finish),
        "fallbacks_estimated": {f"{a} -> {b}": n for (a, b), n in sorted(pairs.items())},
        "same_model_retries_estimated": retries,
        "spend_usd": round(spend_total, 4),
        "spend_usd_by_model": spend_by_model,
        "hardware": hardware(),
    }


def local(text):
    t = parse_ts(text)
    return t.astimezone().strftime("%a %d %b %H:%M %Z") if t else "-"


def fmt_int(n):
    return f"{int(n):,}"


def markdown(rep) -> str:
    t = rep["totals"]
    out = [f"# Usage report: {rep['label']}", "",
           "Measured by the local proxy (`proxy-usage.jsonl`): metadata only, no prompts, no keys. One attempt is one upstream request; "
           "a request that falls back or retries counts several times. Token counts are the provider's own, on the attempts that succeeded.", "",
           "## Paste into FACTORY.md", "", "### Models, tokens and spend", "",
           "| Model | Seats | Attempts ok | Errors (of which 429) | Prompt tokens | Completion tokens | Spend (USD) |", "|---|---|---|---|---|---|---|"]
    for m, a in rep["per_model"].items():
        seats = ", ".join(rep["seats_by_model"].get(m, [])) or "fallback only"
        out.append(f"| `{m}` | {seats} | {fmt_int(a['ok'])} | {fmt_int(a['errors'])} ({fmt_int(a['http_429'])}) | {fmt_int(a['prompt'])} | "
                   f"{fmt_int(a['completion'])} | {rep['spend_usd_by_model'].get(m, 0):.2f} |")
    out.append(f"| **Total** | | {fmt_int(t['ok'])} | {fmt_int(t['errors'])} ({fmt_int(t['http_429'])}) | {fmt_int(t['prompt_tokens'])} | "
               f"{fmt_int(t['completion_tokens'])} | {rep['spend_usd']:.2f} |")
    out += ["", "### Time and rate", "", "| | |", "|---|---|",
            f"| First request | {local(rep['first_request_utc'])} ({rep['first_request_utc']}) |",
            f"| Last request | {local(rep['last_request_utc'])} ({rep['last_request_utc']}) |",
            f"| Wall-clock window | {rep['window_hours']:.2f} hours |",
            f"| Attempts per hour (average) | {rep['requests_per_hour']} |",
            f"| Busiest hour | {rep['peak_hour_utc']} with {rep['peak_hour_attempts']} attempts |",
            f"| Spend | {rep['spend_usd']:.2f} USD (free-tier keys; a model is charged only if listed in `ops/run/prices.json`) |", ""]
    if rep["per_seat"]:
        out += ["### Per seat", "", "| Seat | Attempts ok | Errors (of which 429) | Prompt tokens | Completion tokens |", "|---|---|---|---|---|"]
        for s, a in rep["per_seat"].items():
            out.append(f"| {s} | {fmt_int(a['ok'])} | {fmt_int(a['errors'])} ({fmt_int(a['http_429'])}) | {fmt_int(a['prompt'])} | {fmt_int(a['completion'])} |")
        out.append("")
    hw = rep["hardware"]
    out += ["### Hardware", "",
            f"Laptop running Windows with WSL2. Seen from WSL: {hw['cpu']}, {hw['cores']} logical cores, {hw['memory_visible_to_wsl']} memory visible to WSL, {hw['os']}. "
            "Replace this line with the laptop's real model and memory from Windows (Settings, System, About) before submitting.", "",
            "## Details (not for FACTORY.md)", ""]
    if rep["fallbacks_estimated"]:
        out.append("Fallbacks used (estimated, `from -> to`: times):")
        out += [f"- `{k}`: {v}" for k, v in rep["fallbacks_estimated"].items()]
    else:
        out.append("Fallbacks used (estimated): none seen.")
    out += ["", f"Same-model retries (estimated): {rep['same_model_retries_estimated']}.",
            f"Errors by code: {', '.join(f'{k}: {v}' for k, v in rep['errors_by_code'].items()) or 'none'}.",
            f"How successful answers ended: {', '.join(f'{k}: {v}' for k, v in rep['finish_reasons'].items()) or 'no data'}."]
    notes = []
    if rep["rows_before_run_start"]:
        notes.append(f"{rep['rows_before_run_start']} attempts are older than the run folder (`run.json` start): probes and tests with the same label. They are included; "
                     "if the report must cover only the run itself, start the proxy for the run only after `new-run.sh`.")
    if rep["ok_without_token_counts"]:
        notes.append(f"{rep['ok_without_token_counts']} successful attempts carried no token counts: the token totals are a lower bound.")
    if rep["unreadable_lines"]:
        notes.append(f"{rep['unreadable_lines']} log lines could not be read and were skipped.")
    if not rep["per_seat"]:
        notes.append("The log has no seat field, so the table is per model. Seats that share a model (verifier and critic) are not told apart.")
    if notes:
        out += ["", "Notes:"] + [f"- {n}" for n in notes]
    return "\n".join(out) + "\n"


def make_report(label, path, run_dir):
    rows, bad = read_rows(path)
    try:
        run_json = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        run_json = {}
    return rows, build(label, rows, bad, run_json, load_prices(), seats_by_model(run_dir / "result"), path)


def selftest() -> int:
    ok = True

    def check(name, cond):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + name)
        ok = ok and cond

    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp) / "demo"
        (run / "result" / "mandates").mkdir(parents=True)
        (run / "result" / "mandates" / "lead.md").write_text("Harness: OpenCode\nModel: gemini-3.5-flash-lite\n")
        (run / "result" / "mandates" / "critic.md").write_text("Harness: OpenCode\nModel: @cf/openai/gpt-oss-120b\n")
        (run / "result" / "mandates" / "verifier.md").write_text("Harness: OpenCode\nModel: @cf/openai/gpt-oss-120b\n")
        (run / "run.json").write_text(json.dumps({"label": "demo", "track": "exposure", "start_utc": "2026-12-19T00:00:00Z"}))
        lines = [
            {"ts": "2026-12-19T01:00:00Z", "model": "gemini-3.5-flash-lite", "status": "ok", "prompt_tokens": 1000, "completion_tokens": 100, "finish": "tool_calls", "tool_calls": 1},
            {"ts": "2026-12-19T01:00:10Z", "model": "gemini-3.5-flash-lite", "status": "error", "http": 429, "error": "RateLimitError"},
            {"ts": "2026-12-19T01:00:11Z", "model": "gemini-3.1-flash-lite", "status": "ok", "prompt_tokens": 2000, "completion_tokens": 50, "finish": "stop", "tool_calls": 0},
            {"ts": "2026-12-19T02:00:00Z", "model": "@cf/openai/gpt-oss-120b", "status": "ok", "prompt_tokens": 5000, "completion_tokens": 500, "finish": "stop", "tool_calls": 0},
            {"ts": "2026-12-19T03:00:00Z", "model": "@cf/openai/gpt-oss-120b", "status": "ok", "prompt_tokens": None, "completion_tokens": None},
        ]
        log = run / "proxy-usage.jsonl"
        log.write_text("\n".join(json.dumps(x) for x in lines) + "\nnot json\n")
        rows, rep = make_report("demo", log, run)
        t = rep["totals"]
        check("prompt tokens add up (8000)", t["prompt_tokens"] == 8000 and t["completion_tokens"] == 650)
        check("429 counted once", t["http_429"] == 1 and t["errors"] == 1)
        check("window is two hours, 2.5 attempts an hour", rep["window_hours"] == 2.0 and rep["requests_per_hour"] == 2.5)
        check("fallback 3.5 -> 3.1 estimated", rep["fallbacks_estimated"] == {"gemini-3.5-flash-lite -> gemini-3.1-flash-lite": 1})
        check("unreadable line and missing token counts noted", rep["unreadable_lines"] == 1 and rep["ok_without_token_counts"] == 1)
        check("seats come from the mandates", rep["seats_by_model"].get("@cf/openai/gpt-oss-120b") == ["critic", "verifier"])
        check("spend is zero without prices", rep["spend_usd"] == 0)
        md = markdown(rep)
        check("markdown has the paste-ready table", "| Model | Seats |" in md and "| **Total** |" in md and "0.00" in md)
        rep2 = build("demo", rows, 0, {}, {"gemini-3.1-flash-lite": {"prompt_per_million": 1.0, "completion_per_million": 2.0}}, {}, log)
        check("a priced model is charged (0.0021 USD)", abs(rep2["spend_usd"] - 0.0021) < 1e-9)
        rows[0]["seat"] = "lead"
        check("a seat field gives a per-seat table", "### Per seat" in markdown(build("demo", rows, 0, {}, {}, {}, log)))
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Usage report for one run, from the proxy's usage log.",
                                 epilog="Exit code: 0 written, 1 nothing to report, 2 bad input.")
    ap.add_argument("label", nargs="?", help="the run label (folder under $KOTA_RUNS)")
    ap.add_argument("--file", help="read this log instead of <run>/proxy-usage.jsonl")
    ap.add_argument("--no-write", action="store_true", help="print only; do not write usage-report.md and .json")
    ap.add_argument("--selftest", action="store_true", help="run the built-in checks and exit")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.label:
        ap.print_usage(sys.stderr)
        print("error: give the run label", file=sys.stderr)
        return 2
    if not a.label.replace("-", "").replace("_", "").replace(".", "").isalnum() or a.label.startswith((".", "-")):
        print(f"error: bad label '{a.label}'", file=sys.stderr)
        return 2
    runs = Path(os.environ.get("KOTA_RUNS", str(Path.home() / "kota-runs")))
    run_dir = runs / a.label
    path = Path(a.file) if a.file else run_dir / "proxy-usage.jsonl"
    if not run_dir.is_dir():
        print(f"error: no run folder {run_dir} (bash ops/run/new-run.sh {a.label})", file=sys.stderr)
        return 2
    if not path.is_file():
        print(f"nothing to report: no usage log at {path}. Nothing has gone through the proxy for this label, or the proxy was started with "
              f"another RUN_LABEL.", file=sys.stderr)
        return 1
    try:
        rows, rep = make_report(a.label, path, run_dir)
    except OSError as exc:
        print(f"error: cannot read {path} ({exc.strerror or type(exc).__name__})", file=sys.stderr)
        return 2
    if not rows:
        print(f"nothing to report: {path} has no readable lines.", file=sys.stderr)
        return 1
    md = markdown(rep)
    print(md)
    if not a.no_write:
        try:
            (run_dir / "usage-report.md").write_text(md, encoding="utf-8")
            (run_dir / "usage-report.json").write_text(json.dumps(rep, indent=2, default=str) + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write into {run_dir} ({exc.strerror or type(exc).__name__})", file=sys.stderr)
            return 2
        print(f"written: {run_dir / 'usage-report.md'} and {run_dir / 'usage-report.json'}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
