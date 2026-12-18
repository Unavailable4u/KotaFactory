#!/usr/bin/env python3
"""Scan files and git history for our real key values and for credential shapes.

    python3 ops/tools/scan-leaks.py [options] PATH...
    python3 ops/tools/scan-leaks.py --selftest

The real values come from ~/kota-secrets/keys.env (or $KOTA_SECRETS/keys.env, or --keys FILE) and live in memory
only. A finding is reported as file, line, column and the key NAME or the rule name. The matched text and the text
around it are never printed, not even on an error. Standard library only; files are streamed in chunks, so a room
log of tens of megabytes is fine, even when it is one line.

Exit code: 0 nothing found, 1 something found, 2 the scan could not be done (no key file, unreadable file, bad
path, git failed). A finding wins over an error: 1 is returned when both happened.
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

CHUNK = 4 * 1024 * 1024
MIN_OVERLAP = 64 * 1024
DEFAULT_MIN_LENGTH = 16
MAX_PER_LABEL = 50  # distinct findings printed per file; the rest are counted
MAX_STORED_PER_LABEL = 20000

# Credential shapes. They match the ones in .githooks/scan_staged.py (--selftest compares them) and in the
# organizers' `harness check`, whose url rule is used because it lets Band's own "[redacted]" password through.
SHAPES = (
    ("bearer-token", rb"(?i)\bbearer\s+(?=[A-Za-z0-9._\-]*\d)[A-Za-z0-9._\-]{20,}"),
    ("sk-key", rb"\bsk-[A-Za-z0-9._\-]{16,}"),
    ("aws-access-key-id", rb"\bAKIA[0-9A-Z]{16}\b"),
    ("github-token", rb"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    ("groq-key", rb"\bgsk_[A-Za-z0-9]{20,}"),
    ("google-api-key", rb"\bAIza[0-9A-Za-z_\-]{30,}"),
    # user:password@host. The literal is split so that the commit hook does not read this line as a credential.
    ("url-credentials", rb"(?<=:/" rb"/)[^/\s:@\"'\\]+:(?!\[redacted\]" rb"@)[^/\s@\"'\\]+(?=" rb"@)"),
)
# `NAME=value` is a guess that is wrong in source code and in a room log, so, like the harness, it is applied to
# configuration files only.
CONFIG_SHAPES = (("env-assignment", rb"(?i)\b[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)\s*=\s*\S+"),)
CONFIG_SUFFIXES = {".env", ".yml", ".yaml", ".toml", ".cfg", ".ini"}
CONFIG_NAMES = {"Dockerfile", ".env", ".envrc", "Makefile"}


# ------------------------------------------------------------------------------------------------ key values
def parse_env_line(raw: str):
    """(name, value) from one line of an env file, or None."""
    line = raw.strip()
    if not line or line.startswith("#") or "=" not in line:
        return None
    if line.startswith("export "):
        line = line[len("export "):].lstrip()
    name, value = line.split("=", 1)
    name, value = name.strip(), value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    return (name, value) if name else None


def usable_value(value: str, min_length: int) -> bool:
    """False for values that are too short to match reliably, and for plain URLs without credentials."""
    if len(value) < min_length:
        return False
    if value.lower().startswith(("http://", "https://")) and "@" not in value:
        return False
    return True


def variants(value: str) -> list[bytes]:
    """The value as it may appear in a log: raw, JSON-escaped (also twice), slash-escaped, URL-encoded."""
    once = json.dumps(value)[1:-1]
    forms = {
        value,
        json.dumps(value, ensure_ascii=False)[1:-1],
        once,
        once.replace("/", "\\/"),
        json.dumps(once)[1:-1],
        quote(value, safe=""),
        quote(value),
    }
    return sorted({form.encode("utf-8") for form in forms if form})


def load_values(paths, min_length: int):
    """([(name, variant bytes)], names loaded, number of values skipped). Values stay in memory only."""
    pairs, names, skipped = [], [], 0
    for path in paths:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            for raw in fh:
                item = parse_env_line(raw)
                if item is None:
                    continue
                name, value = item
                if not usable_value(value, min_length):
                    skipped += 1
                    continue
                names.append(name)
                pairs.extend((name, form) for form in variants(value))
    return pairs, names, skipped


# ------------------------------------------------------------------------------------------------ report
class Report:
    """Findings per label (a file, or a commit of a repository). Holds names and positions, never text."""

    def __init__(self):
        self.found: dict[str, dict[tuple, int]] = {}
        self.dropped: dict[str, int] = {}

    def add(self, label, line, col, name, kind):
        entries = self.found.setdefault(label, {})
        ident = (line, col, name, kind)
        if ident in entries:
            return
        if len(entries) >= MAX_STORED_PER_LABEL:
            self.dropped[label] = self.dropped.get(label, 0) + 1
            return
        entries[ident] = 1

    def count(self) -> int:
        return sum(len(v) for v in self.found.values()) + sum(self.dropped.values())

    def render(self, out):
        for label in sorted(self.found):
            entries = sorted(self.found[label])
            for line, col, name, kind in entries[:MAX_PER_LABEL]:
                where = f"{label}:{line}:{col}" if line else label
                print(f"{where}: {name} [{kind}]", file=out)
            hidden = len(entries) - MAX_PER_LABEL + self.dropped.get(label, 0)
            if hidden > 0:
                print(f"{label}: ... and {hidden} more", file=out)


# ------------------------------------------------------------------------------------------------ matching
class Matcher:
    def __init__(self, values, min_overlap: int = MIN_OVERLAP):
        self.values = values
        self.shapes = [(n, re.compile(p)) for n, p in SHAPES]
        self.config_shapes = [(n, re.compile(p)) for n, p in CONFIG_SHAPES]
        self.longest = max((len(v) for _, v in values), default=0)
        self.min_overlap = min_overlap

    def scan(self, fh, label, report, *, config=False, positions=True, chunk=CHUNK, overlap=None) -> int:
        """Stream `fh` in chunks, keeping an overlap so that a match across a chunk border is found.
        Returns the number of bytes read."""
        rules = self.shapes + (self.config_shapes if config else [])
        keep_max = overlap if overlap is not None else max(self.min_overlap, self.longest + 1)
        carry, base, last_nl, nl_before, total = b"", 0, -1, 0, 0
        seen: set = set()
        while True:
            block = fh.read(chunk)
            total += len(block)
            data = carry + block
            if data:
                self._find(data, base, last_nl, nl_before, rules, seen, label, report, positions)
            if not block:
                return total
            consumed = len(data) - min(len(data), keep_max)
            if consumed:
                nl_before += data.count(b"\n", 0, consumed)
                newline = data.rfind(b"\n", 0, consumed)
                if newline != -1:
                    last_nl = base + newline
                base += consumed
                carry = data[consumed:]
            else:
                carry = data

    def _find(self, data, base, last_nl, nl_before, rules, seen, label, report, positions):
        hits = []
        for name, form in self.values:
            pos = data.find(form)
            while pos != -1:
                hits.append((pos, name, "real value"))
                pos = data.find(form, pos + 1)
        for name, pattern in rules:
            hits.extend((m.start(), name, "shape") for m in pattern.finditer(data))
        hits.sort()
        count_at, count = 0, 0  # newlines before count_at, so that thousands of hits cost one pass
        for pos, name, kind in hits:
            absolute = base + pos
            if (name, kind, absolute) in seen:
                continue
            seen.add((name, kind, absolute))
            if not positions:
                report.add(label, 0, 0, name, kind)
                continue
            count += data.count(b"\n", count_at, pos)
            count_at = pos
            before = data.rfind(b"\n", 0, pos)
            line_start = base + before + 1 if before != -1 else last_nl + 1
            report.add(label, nl_before + count + 1, absolute - line_start + 1, name, kind)


def is_config(path: str) -> bool:
    name = os.path.basename(path)
    return name in CONFIG_NAMES or os.path.splitext(name)[1].lower() in CONFIG_SUFFIXES


def walk(root: str, exclude: set, notes: dict):
    """Files under `root` (or `root` itself), skipping .git and links; counts what it skipped in `notes`."""
    if os.path.isfile(root):
        yield root
        return
    for folder, dirs, files in os.walk(root, followlinks=False):
        kept = []
        for d in sorted(dirs):
            if d == ".git" or d in exclude:
                continue
            if os.path.islink(os.path.join(folder, d)):
                notes["links"] += 1
                continue
            kept.append(d)
        dirs[:] = kept
        for f in sorted(files):
            if f == ".git" or f in exclude:
                continue
            full = os.path.join(folder, f)
            if os.path.islink(full):
                notes["links"] += 1
                continue
            yield full


def scan_history(repo: str, matcher: Matcher, report: Report) -> int:
    """Scan every commit reachable from any ref, as git shows it. Returns the number of commits."""
    revs = subprocess.run(["git", "-C", repo, "rev-list", "--all"], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, check=True).stdout.split()
    for sha in revs:
        name = sha.decode("ascii")
        proc = subprocess.Popen(
            ["git", "-C", repo, "show", "--format=", "--no-color", "--text", "--no-ext-diff", "--unified=0", name],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        matcher.scan(proc.stdout, f"{repo} [history {name[:10]}]", report, positions=False)
        if proc.wait() != 0:
            raise subprocess.CalledProcessError(proc.returncode, "git show")
    return len(revs)


# ------------------------------------------------------------------------------------------------ command line
def default_keys_file() -> str:
    return os.path.join(os.environ.get("KOTA_SECRETS") or os.path.expanduser("~/kota-secrets"), "keys.env")


def main(argv=None, out=None, err=None) -> int:
    out = out or sys.stdout
    err = err or sys.stderr
    ap = argparse.ArgumentParser(
        prog="scan-leaks.py",
        description="Find our real key values and credential shapes in files and git history. Prints file, line, "
                    "column and the key NAME or rule name; never a value or the text around it.")
    ap.add_argument("paths", nargs="*", metavar="PATH", help="files or directories (.git is skipped)")
    ap.add_argument("--keys", action="append", metavar="FILE",
                    help="env file with the real values (repeatable). Default: $KOTA_SECRETS/keys.env, "
                         "else ~/kota-secrets/keys.env")
    ap.add_argument("--shapes-only", action="store_true",
                    help="do not look for real values (without a key file this must be said out loud)")
    ap.add_argument("--no-history", action="store_true",
                    help="do not scan the commits of a directory that is a git repository")
    ap.add_argument("--exclude", action="append", default=[], metavar="NAME",
                    help="skip files and folders with this name (repeatable), for example node_modules")
    ap.add_argument("--min-length", type=int, default=DEFAULT_MIN_LENGTH, metavar="N",
                    help=f"ignore key values shorter than N characters (default {DEFAULT_MIN_LENGTH})")
    ap.add_argument("--selftest", action="store_true", help="plant synthetic values and prove they are found")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest(out, err)
    if not args.paths:
        ap.print_usage(err)
        print("error: give at least one file or directory", file=err)
        return 2

    errors = 0
    values, names = [], []
    if args.shapes_only:
        print("scan-leaks: --shapes-only: real key values are NOT checked", file=err)
    else:
        key_files = args.keys or [default_keys_file()]
        for path in key_files:
            if not os.path.isfile(path):
                print(f"error: no key file at {path}. Run bash ops/keys/extract-from-minime.sh, give --keys FILE, "
                      f"or say --shapes-only", file=err)
                return 2
        try:
            values, names, skipped = load_values(key_files, args.min_length)
        except OSError as exc:
            print(f"error: cannot read the key file ({exc.strerror or type(exc).__name__})", file=err)
            return 2
        if not names:
            print("error: the key file holds no usable value (all shorter than "
                  f"{args.min_length} characters, or plain URLs)", file=err)
            return 2
        print(f"scan-leaks: checking {len(names)} key values (names are not listed here"
              f"{f'; {skipped} short or URL values skipped' if skipped else ''}) and {len(SHAPES)} shapes",
              file=err)

    matcher = Matcher(values)
    report = Report()
    notes = {"links": 0}
    scanned_files = scanned_bytes = commits = 0
    exclude = set(args.exclude)
    for root in args.paths:
        if not os.path.exists(root):
            print(f"error: {root}: no such file or directory", file=err)
            errors += 1
            continue
        for path in walk(root, exclude, notes):
            try:
                with open(path, "rb") as fh:
                    scanned_bytes += matcher.scan(fh, path, report, config=is_config(path))
            except OSError as exc:
                print(f"error: {path}: not scanned, {exc.strerror or type(exc).__name__}", file=err)
                errors += 1
                continue
            scanned_files += 1
        if os.path.isdir(os.path.join(root, ".git")) and not args.no_history:
            try:
                commits += scan_history(root, matcher, report)
            except (OSError, subprocess.CalledProcessError):
                print(f"error: {root}: the git history could not be read (is git installed?)", file=err)
                errors += 1

    report.render(out)
    if notes["links"]:
        print(f"scan-leaks: {notes['links']} symbolic link(s) not followed", file=err)
    found = report.count()
    summary = (f"scanned {scanned_files} file(s), {scanned_bytes / 1e6:.1f} MB"
               f"{f', {commits} commit(s) of history' if commits else ''}")
    if found:
        print(f"FOUND {found} finding(s); {summary}. A real value that left this machine is exposed: "
              f"rotate it. Names only are shown above.", file=out)
        return 1
    if errors:
        print(f"INCOMPLETE: nothing found, but {errors} problem(s) above mean not everything was scanned; {summary}",
              file=out)
        return 2
    print(f"clean: {summary}", file=out)
    return 0


# ------------------------------------------------------------------------------------------------ self-test
def selftest(out, err) -> int:
    """Everything is synthetic and built at run time, so this file never holds a credential-shaped literal."""
    cases = []

    def check(label, ok):
        cases.append(label)
        if not ok:
            raise AssertionError(label)

    def run(argv):
        buf_out, buf_err = io.StringIO(), io.StringIO()
        code = main(argv, buf_out, buf_err)
        return code, buf_out.getvalue(), buf_err.getvalue()

    def scan_bytes(matcher, data, label="x", **kw):
        report = Report()
        matcher.scan(io.BytesIO(data), label, report, **kw)
        return report

    def names_in(report):
        return sorted({k[2] for entries in report.found.values() for k in entries})

    def positions_in(report):
        return sorted(k[:2] for entries in report.found.values() for k in entries)

    plain = "Zq" + "7" * 6 + "Lm" + "Xp" * 8                      # 24 characters
    tricky = "pa" + chr(34) + "ss/wo" + chr(92) + "rd" + "Kj" * 8   # quote, slash and backslash inside
    short = "abc123"
    plain_url = "https" + ":" + "//example.invalid/v1"
    keys = [("GEMINI_API" + "_KEY_7", plain), ("CF_API" + "_TOKEN_2", tricky), ("SHORT" + "_ONE", short),
            ("BASE" + "_URL", plain_url)]
    reserved = "7" * 12 + "ab" * 8
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            keyfile = root / "keys.env"
            keyfile.write_text("# comment\n" + "\n".join(f"{n}={v}" for n, v in keys) + "\n"
                               + "export " + "OTHER_NAME" + "=" + "'" + reserved + "'\n", encoding="utf-8")

            values, names, skipped = load_values([str(keyfile)], DEFAULT_MIN_LENGTH)
            check("short values and plain URLs are not loaded", sorted(names) == sorted(
                ["GEMINI_API" + "_KEY_7", "CF_API" + "_TOKEN_2", "OTHER_NAME"]) and skipped == 2)
            check("export and quotes are stripped", any(v == reserved.encode() for _, v in values))
            matcher = Matcher(values)
            name_plain, name_tricky = "GEMINI_API" + "_KEY_7", "CF_API" + "_TOKEN_2"

            # real values: where and how they appear
            body = "line one\nline two has " + plain + " inside\nline three\n"
            rep = scan_bytes(matcher, body.encode())
            check("a real value is found", names_in(rep) == [name_plain])
            check("line and column are right", positions_in(rep) == [(2, 14)])
            esc = json.dumps({"c": tricky})
            check("a JSON-escaped value is found", names_in(scan_bytes(matcher, esc.encode())) == [name_tricky])
            check("a value written with raw characters is found", names_in(scan_bytes(matcher, tricky.encode())) == [name_tricky])
            check("a URL-encoded value is found", names_in(scan_bytes(matcher, quote(tricky, safe="").encode())) == [name_tricky])
            check("clean text is clean", not scan_bytes(matcher, b"nothing to see\n" * 100).found)

            # chunk borders, one huge line, long files
            big = b"a" * 1000 + plain.encode() + b"b" * 1000
            ok = True
            for chunk in (7, 31, 64, 500, 1001, 1010):
                rep = scan_bytes(matcher, big, chunk=chunk, overlap=matcher.longest + 8)
                ok = ok and names_in(rep) == [name_plain] and positions_in(rep) == [(1, 1001)]
            check("a value across a chunk border is found once, at the right column", ok)
            multi = (b"x" * 40 + b"\n") * 50 + plain.encode() + b"\n" + (b"y" * 40 + b"\n") * 5 + plain.encode()
            rep = scan_bytes(matcher, multi, chunk=33, overlap=matcher.longest + 8)
            check("line numbers hold across chunks", positions_in(rep) == [(51, 1), (57, 1)])

            # shapes, built from fragments
            fragments = {
                "sk-key": "s" + "k-" + "a1" * 10,
                "bearer-token": "Bear" + "er " + "a1b2" * 6,
                "aws-access-key-id": "AK" + "IA" + "A1B2C3D4E5F6G7H8",
                "github-token": "gh" + "p_" + "a1" * 12,
                "groq-key": "gs" + "k_" + "a1" * 12,
                "google-api-key": "AI" + "za" + "A1" * 18,
                "url-credentials": "https" + ":/" + "/bob:" + "hunter22" + "@host.invalid/x",
            }
            for rule, text in fragments.items():
                check(f"shape {rule} is found", names_in(scan_bytes(matcher, text.encode())) == [rule])
            band = ("https" + ":/" + "/bob:[red" + "acted]" + "@host.invalid/x").encode()
            check("Band's [redacted] password is not a finding", not scan_bytes(matcher, band).found)
            check("a word after bearer is prose", not scan_bytes(matcher, b"bearer authentication scheme").found)
            assign = ("DB_PASS" + "WORD" + "=" + "x9" * 6).encode()
            check("NAME=value is a finding in a config file",
                  names_in(scan_bytes(matcher, assign, config=True)) == ["env-assignment"])
            check("NAME=value is not a finding elsewhere", not scan_bytes(matcher, assign).found)
            check("is_config", is_config("a/.env") and is_config("x/y.yaml") and not is_config("room.json")
                  and not is_config("a.py"))

            # the command line, on a tree
            tree = root / "tree"
            (tree / ".git").mkdir(parents=True)
            (tree / "sub").mkdir()
            (tree / ".git" / "config").write_text("planted " + plain)       # .git is skipped
            (tree / "clean.txt").write_text("hello\n")
            (tree / "sub" / "room.json").write_text(json.dumps({"messages": [{"content": "x " + tricky}]}))
            (tree / "sub" / "app.py").write_text("print(1)\n" + fragments["sk-key"] + "\n")
            os.symlink(str(keyfile), str(tree / "link.env"))
            code, text, note = run(["--keys", str(keyfile), "--no-history", str(tree)])
            check("a tree with findings exits 1", code == 1)
            check("both files are named, .git is skipped",
                  "room.json:1:" in text and name_tricky in text and "app.py:2:1: sk-key [shape]" in text
                  and ".git" not in text.replace("[history", ""))
            planted = [plain, tricky, esc, quote(tricky, safe=""), reserved] + [f for f in fragments.values()]
            check("no value is ever printed", not any(p in text + note for p in planted))
            check("links are counted, not followed", "1 symbolic link(s) not followed" in note)
            (tree / "sub" / "room.json").unlink()
            (tree / "sub" / "app.py").unlink()
            code, text, note = run(["--keys", str(keyfile), "--no-history", str(tree)])
            check("a clean tree exits 0", code == 0 and text.startswith("clean:"))
            code, text, note = run(["--keys", str(keyfile), "--no-history", "--exclude", "sub", str(tree)])
            check("--exclude skips a name", code == 0)
            code, text, note = run(["--keys", str(keyfile), str(tree)])
            check("a .git that is not a repository is an error, not clean", code == 2 and "history could not be read" in note)

            # errors are not "clean"
            code, text, note = run(["--keys", str(root / "missing.env"), str(tree)])
            check("a missing key file exits 2", code == 2 and "no key file" in note)
            code, text, note = run(["--shapes-only", "--no-history", str(tree)])
            check("--shapes-only works without keys and says so", code == 0 and "NOT checked" in note)
            code, text, note = run(["--keys", str(keyfile), str(root / "nope")])
            check("a missing path exits 2", code == 2)
            code, text, note = run([])
            check("no path exits 2", code == 2)
            empty = root / "empty.env"
            empty.write_text("A" + "=short\n")
            code, text, note = run(["--keys", str(empty), "--no-history", str(tree)])
            check("a key file without usable values exits 2", code == 2)
            if hasattr(os, "geteuid") and os.geteuid() != 0:
                locked = tree / "locked.txt"
                locked.write_text("x")
                locked.chmod(0)
                code, text, note = run(["--keys", str(keyfile), "--no-history", str(tree)])
                locked.chmod(0o600)
                check("an unreadable file exits 2, never clean", code == 2 and "INCOMPLETE" in text)
            (tree / "sub" / "bad.txt").write_text(plain)
            code, text, note = run(["--keys", str(keyfile), "--no-history", str(tree / "sub"), str(root / "nope")])
            check("a finding wins over an error", code == 1)

            # many findings are capped, not dumped
            many = root / "many.txt"
            many.write_text("\n".join(plain for _ in range(500)))
            code, text, note = run(["--keys", str(keyfile), str(many)])
            check("500 findings print at most 50 lines and a count",
                  code == 1 and text.count(name_plain) == MAX_PER_LABEL and "and 450 more" in text)

            # git history
            git = ["git", "-c", "user.name=selftest", "-c", "user.email=selftest@example.invalid",
                   "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false"]
            try:
                repo = root / "repo"
                repo.mkdir()
                subprocess.run(["git", "init", "-q", str(repo)], check=True, stdout=subprocess.DEVNULL)
                (repo / "f.txt").write_text("v1 " + plain + "\n")
                subprocess.run([*git, "-C", str(repo), "add", "-A"], check=True)
                subprocess.run([*git, "-C", str(repo), "commit", "-q", "-m", "one"], check=True)
                (repo / "f.txt").write_text("v2 clean\n")
                subprocess.run([*git, "-C", str(repo), "commit", "-q", "-am", "two"], check=True)
                code, text, note = run(["--keys", str(keyfile), str(repo)])
                check("a value removed from the tree is found in the history",
                      code == 1 and "[history " in text and name_plain in text and plain not in text)
                code, text, note = run(["--keys", str(keyfile), "--no-history", str(repo)])
                check("--no-history leaves the history alone", code == 0)
            except (OSError, subprocess.CalledProcessError):
                print("selftest: git is not usable here, history cases skipped", file=err)

            # same shapes as the commit hook
            hook = Path(__file__).resolve().parent.parent.parent / ".githooks" / "scan_staged.py"
            if hook.is_file():
                spec = importlib.util.spec_from_file_location("scan_staged_for_selftest", hook)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                ours = {p.decode() for _, p in SHAPES}
                drift = [n for n, rx in module.SHAPE_RULES if n != "url-with-password" and rx.pattern not in ours]
                check("the shapes still equal the commit hook's", not drift)
            else:
                print("selftest: .githooks/scan_staged.py not found, shape comparison skipped", file=err)
    except AssertionError as exc:
        print(f"selftest FAILED at case {len(cases)}: {exc}", file=out)
        return 1
    print(f"selftest ok: {len(cases)} cases", file=out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
