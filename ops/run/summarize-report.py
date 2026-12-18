#!/usr/bin/env python3
"""Summarize a harness report: pass rate per stage, failed checks, failing test files.

    python3 ops/run/summarize-report.py <report.json | summary.json | folder>
    python3 ops/run/summarize-report.py --selftest

Reads what `python -m harness run` writes (schema_version 2):
  report.json   one run: per stage status and counts, and per test file passed/total.
                With --repo --stage N it also holds claimed_stage, share, overshoot, probe.
  summary.json  written by --all next to the stage-N/ folders: one entry per stage folder.
A folder is accepted too: it uses report.json, or summary.json when there is no report.json.

Prints names only: the status, counts and test file names exactly as the harness reports them.
Never test ids, never request or response bodies. Python 3.12, standard library only.
Exit code 0 when a report was read, 2 when the input cannot be read.

The pass rate is the harness's own: the weighted mean of each test file's pass rate (a file marked
weight(n) counts n times), the same figure the harness compares with its 50% claim bar
(harness/report.py, pass_rate). It is not passed/collected.
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

STAGES = ("1", "2", "3", "4")
PASS_BAR = 0.5  # the harness's claim bar, harness/report.py
EXTRA = ("errors", "skipped", "deselected", "xfailed")


def pass_rate(counts):
    """Weighted mean of each test file's pass rate, as harness/report.py computes it."""
    files = ((counts or {}).get("files") or {}).values()
    weighted = [(f.get("weight", 1), f["passed"] / f["total"]) for f in files if f.get("total")]
    weight = sum(w for w, _ in weighted)
    return sum(w * r for w, r in weighted) / weight if weight else 0.0


def table(header, rows):
    """Left-aligned columns, two spaces apart."""
    widths = [max(len(str(r[i])) for r in [header, *rows]) for i in range(len(header))]
    return ["  ".join(str(c).ljust(w) for c, w in zip(r, widths)).rstrip() for r in [header, *rows]]


def failing_files(counts):
    """Names of the test files with at least one check not passed, sorted."""
    files = (counts or {}).get("files") or {}
    return sorted(name for name, f in files.items() if f.get("total") and f.get("passed", 0) < f["total"])


def describe_run(report):
    short_id = str(report.get("run_id") or "")[:8] or "none"
    revision = str(report.get("revision") or "")[:10] or "none"
    return (f"track {report.get('track', '?')}, mode {report.get('mode', '?')}, state {report.get('state', '?')}, "
            f"run {short_id}, revision {revision}")


def summarize_report(report, where, indent=""):
    """Lines for one report.json."""
    out = [f"{indent}run     : {describe_run(report)}"]
    state = report.get("state")
    if state != "completed":
        folder = where.parent if where else Path(".")
        out.append(f"{indent}WARNING : the run state is '{state}', not 'completed'; the numbers below are not a result. "
                   f"See {folder / 'startup.log'} if it exists.")
    stages = report.get("stages") or {}
    checks = report.get("checks") or {}
    shown = [s for s in STAGES if s in stages or s in checks]
    rows = []
    for s in shown:
        counts = checks.get(s)
        if counts:
            extra = ", ".join(f"{k} {counts[k]}" for k in EXTRA if counts.get(k)) or "-"
            rows.append((s, stages.get(s, "?"), f"{pass_rate(counts):.1%}",
                         f"{counts.get('passed', 0)}/{counts.get('collected', 0)}", counts.get("failed", 0), extra))
        else:
            rows.append((s, stages.get(s, "?"), "n/a", "-", "-", "no counts written"))
    if rows:
        out += [indent + line for line in table(("stage", "status", "pass rate", "passed", "failed", "other"), rows)]
    names = [(s, failing_files(checks.get(s))) for s in shown]
    names = [(s, n) for s, n in names if n]
    if names:
        out.append(f"{indent}failing test files (names as the harness reports them):")
        for s, files in names:
            out += [f"{indent}  stage {s}: {name}" for name in files]
    elif rows and state == "completed":
        out.append(f"{indent}failing test files: none")
    out.append(f"{indent}highest contiguous stage: {report.get('highest_contiguous', '?')}")
    # The claim fields exist only for --repo runs: share is None for any other run.
    if report.get("share") is not None:
        claimed, overshoot = report.get("claimed_stage"), report.get("overshoot")
        if claimed:
            out.append(f"{indent}claim   : stage-{claimed}/ claims stage {claimed} ({report['share']:.0%} of its suites)")
        elif overshoot:
            out.append(f"{indent}claim   : none; this folder also passes the stage {overshoot} suite, so it is not a "
                       f"stage {report.get('implementation_stage', '?')} solution")
        else:
            out.append(f"{indent}claim   : none (a suite is under {PASS_BAR:.0%} of its checks, or the run did not complete)")
    else:
        out.append(f"{indent}claim   : not shown (this run was not made with --repo)")
    probe = report.get("probe")
    if probe:
        status = probe.get("status")
        note = {"fail": "fail, as expected", "pass": "pass, so the folder claims nothing"}.get(status, status)
        out.append(f"{indent}probe   : the stage {probe.get('suite')} suite against this folder: {note}")
    return out


def summarize_summary(summary, where):
    """Lines for the summary.json that --all writes."""
    folders = summary.get("folders") or {}
    out = [f"run     : track {summary.get('track', '?')}, mode {summary.get('mode', '?')}, "
           f"run {str(summary.get('run_id') or '')[:8] or 'none'}, shipped checks only: {'yes' if summary.get('preview') else 'no'}"]
    rows = []
    for s in STAGES:
        f = folders.get(s)
        if not f:
            continue
        note = (f"also passes the stage {f['overshoot']} suite" if f.get("overshoot")
                else "" if f.get("claimed") else "does not claim its stage")
        rows.append((f"stage-{s}/", "yes" if f.get("claimed") else "no", f"{(f.get('share') or 0.0):.0%}",
                     f.get("highest_contiguous", "?"), note))
    if not rows:
        return out + ["no stage folder in this summary"]
    out += table(("folder", "claims", "share", "highest contiguous", "note"), rows)
    for s in STAGES:
        f = folders.get(s)
        if not f or f.get("claimed"):
            continue
        path = where.parent / str(f.get("report", f"stage-{s}/report.json"))
        out.append("")
        out.append(f"stage-{s}/ details ({path}):")
        try:
            out += summarize_report(json.loads(path.read_text(encoding="utf-8")), path, indent="  ")
        except (OSError, ValueError):
            out.append("  report not readable")
    return out


def resolve(arg):
    path = Path(arg)
    if path.is_dir():
        for name in ("report.json", "summary.json"):
            if (path / name).is_file():
                return path / name
        raise SystemExit(f"error: no report.json or summary.json in {path}")
    if not path.is_file():
        raise SystemExit(f"error: {path} does not exist")
    return path


def run(arg):
    where = resolve(arg)
    try:
        body = json.loads(where.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit(f"error: {where} is not readable JSON ({exc.__class__.__name__})")
    if not isinstance(body, dict):
        raise SystemExit(f"error: {where} is not a harness report (not an object)")
    print(f"report  : {where}")
    if "folders" in body:
        lines = summarize_summary(body, where)
    elif "stages" in body or "checks" in body:
        lines = summarize_report(body, where)
    else:
        raise SystemExit(f"error: {where} has neither stages nor folders, so it is not a harness report")
    print("\n".join(lines))
    return 0


# --- selftest: reports in the shape the harness writes (taken from real runs of its toy track) ----------------

def _counts(passed, total, failed, name):
    return {"collected": total, "passed": passed, "failed": failed, "errors": 0, "skipped": 0, "deselected": 0,
            "xfailed": 0, "leaks": 0, "fabrications": 0, "economy": None,
            "files": {name: {"passed": passed, "total": total}}}


def _report(stages, checks, **more):
    base = {"revision": "", "track": "toy", "stages": stages, "highest_contiguous": 0, "schema_version": 2,
            "run_id": "abffe848eced49459ffa4ff5f49ce356", "mode": "host", "state": "completed", "checks": checks,
            "implementation_stage": "1", "overshoot": None, "claimed_stage": None, "share": None}
    base.update(more)
    return base


def selftest():
    failures = []

    def expect(label, text, *wanted, unwanted=()):
        for w in wanted:
            if w not in text:
                failures.append(f"{label}: missing {w!r}")
        for u in unwanted:
            if u in text:
                failures.append(f"{label}: unexpected {u!r}")

    def capture(path):
        buf = io.StringIO()
        with redirect_stdout(buf):
            run(str(path))
        return buf.getvalue()

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        files = {
            "bad.json": _report({"1": "fail"}, {"1": _counts(5, 8, 3, "stage_1/test_counter.py")}),
            "good.json": _report({"1": "pass"}, {"1": _counts(8, 8, 0, "stage_1/test_counter.py")},
                                 highest_contiguous=1),
            "claimed.json": _report(
                {"1": "pass", "2": "pass"},
                {"1": _counts(8, 8, 0, "stage_1/test_counter.py"), "2": _counts(4, 4, 0, "stage_2/test_ui.py")},
                highest_contiguous=2, implementation_stage="2", claimed_stage="2", share=1.0,
                probe={"suite": "3", "status": "fail", "checks": {}}),
            "overshoot.json": _report({"1": "pass"}, {"1": _counts(8, 8, 0, "stage_1/test_counter.py")},
                                      highest_contiguous=1, claimed_stage=None, share=0.0, overshoot="2",
                                      probe={"suite": "2", "status": "pass", "checks": {}}),
            "error.json": _report({"1": "error"}, {}, state="error"),
            "weighted.json": _report(
                {"1": "fail"},
                {"1": {"collected": 4, "passed": 2, "failed": 2, "files": {
                    "stage_1/a.py": {"passed": 0, "total": 2, "weight": 3},
                    "stage_1/b.py": {"passed": 2, "total": 2}}}}),
        }
        for name, body in files.items():
            (root / name).write_text(json.dumps(body), encoding="utf-8")

        text = capture(root / "bad.json")
        expect("bad", text, "62.5%", "5/8", "stage 1: stage_1/test_counter.py", "highest contiguous stage: 0",
               "not made with --repo")
        text = capture(root / "good.json")
        expect("good", text, "100.0%", "failing test files: none", "highest contiguous stage: 1")
        text = capture(root / "claimed.json")
        expect("claimed", text, "claims stage 2 (100% of its suites)", "the stage 3 suite against this folder: fail, as expected")
        text = capture(root / "overshoot.json")
        expect("overshoot", text, "also passes the stage 2 suite", "pass, so the folder claims nothing")
        text = capture(root / "error.json")
        expect("error", text, "WARNING", "run state is 'error'", "n/a", unwanted=("failing test files: none",))
        text = capture(root / "weighted.json")
        expect("weighted", text, "25.0%")  # (3*0 + 1*1) / 4

        stage_dir = root / "all" / "stage-1"
        stage_dir.mkdir(parents=True)
        (stage_dir / "report.json").write_text(json.dumps(files["bad.json"]), encoding="utf-8")
        summary = {"track": "toy", "folders": {"1": {"claimed": False, "share": 0.0, "overshoot": None,
                                                     "highest_contiguous": 0, "report": "stage-1/report.json"}},
                   "run_id": "x" * 32, "mode": "isolated", "preview": False}
        (root / "all" / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
        text = capture(root / "all")
        expect("summary", text, "stage-1/", "does not claim its stage", "stage-1/ details", "stage 1: stage_1/test_counter.py")

        (root / "junk.json").write_text("[1]", encoding="utf-8")
        try:
            capture(root / "junk.json")
            failures.append("junk: should have been refused")
        except SystemExit as exc:
            expect("junk", str(exc), "not a harness report")

    if failures:
        print("selftest FAILED:\n  " + "\n  ".join(failures), file=sys.stderr)
        return 1
    print("selftest ok: 9 cases")
    return 0


def main(argv):
    if len(argv) == 2 and argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    if len(argv) == 2 and argv[1] == "--selftest":
        return selftest()
    if len(argv) != 2:
        print("usage: summarize-report.py <report.json | summary.json | folder>   (or --selftest, --help)", file=sys.stderr)
        return 2
    try:
        return run(argv[1])
    except SystemExit as exc:
        if isinstance(exc.code, str):
            print(exc.code, file=sys.stderr)
            return 2
        raise


if __name__ == "__main__":
    sys.exit(main(sys.argv))
