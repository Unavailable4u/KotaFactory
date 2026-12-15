#!/usr/bin/env python3
"""Scan staged additions for forbidden paths and credential shapes.

Run by .githooks/pre-commit. Reports file, line number and rule name only.
The matched text is never printed.
"""
import fnmatch
import os
import re
import subprocess
import sys

SHAPE_RULES = (
    ("sk-key", re.compile(r"\bsk-[A-Za-z0-9._\-]{16,}")),
    ("bearer-token", re.compile(r"(?i)\bbearer\s+(?=[A-Za-z0-9._\-]*\d)[A-Za-z0-9._\-]{20,}")),
    ("aws-access-key-id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("groq-key", re.compile(r"\bgsk_[A-Za-z0-9]{20,}")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}")),
    ("url-with-password", re.compile(r"(?i)\b[a-z][a-z0-9+.\-]*://[^\s/?#:@\"'<>`]*:[^\s/?#@\"'<>`]+@")),
)
ASSIGNMENT = re.compile(r"(?i)\b[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)\s*=\s*([^\s#]+)")
# A value that is an <angle bracket> placeholder, or an empty pair of quotes.
HARMLESS_VALUE = re.compile(r"""["'`]?<[^<>]+>|(?:""|'')(?=$|[\s;,)\]}`#])""")
HUNK = re.compile(rb"^@@ -\S+ \+(\d+)")


def git(*args):
    command = ["git", "--literal-pathspecs", *args]
    return subprocess.run(command, stdout=subprocess.PIPE, check=True).stdout


def staged_paths():
    """Paths added or changed in the index. A rename counts as a new file."""
    out = git("diff", "--cached", "--name-only", "-z", "--no-renames", "--diff-filter=ACMT")
    return [os.fsdecode(item) for item in out.split(b"\0") if item]


def path_rule(path):
    *folders, name = path.lower().split("/")
    if "vault" in folders:
        return "vault-path"
    if "secrets" in folders:
        return "secrets-path"
    if name.endswith(".env") and name != ".env.example":
        return "env-file"
    if fnmatch.fnmatchcase(name, "room*.json"):
        return "room-log"
    if name == "usage.json":
        return "usage-report"
    return None


def added_lines(path):
    """Yield (line number, text) for every line the commit would add."""
    out = git(
        "diff", "--cached", "--unified=0", "--inter-hunk-context=0", "--no-color",
        "--no-ext-diff", "--no-textconv", "--no-renames", "--text", "--", path,
    )
    number = 0
    in_hunk = False
    for raw in out.split(b"\n"):
        if raw.startswith(b"diff --git "):
            in_hunk = False
        elif raw.startswith(b"@@ "):
            number = int(HUNK.match(raw).group(1))
            in_hunk = True
        elif in_hunk and raw.startswith(b"+"):
            yield number, raw[1:].decode("utf-8", "replace").rstrip("\r")
            number += 1


def line_rules(line):
    found = [name for name, pattern in SHAPE_RULES if pattern.search(line)]
    if any(not HARMLESS_VALUE.match(line, hit.start(1)) for hit in ASSIGNMENT.finditer(line)):
        found.append("secret-assignment")
    return found


def printable(path):
    return path if path.isprintable() else ascii(path)


def main():
    problems = []
    for path in staged_paths():
        rule = path_rule(path)
        if rule:
            problems.append(f"{printable(path)}: {rule}")
            continue
        for number, line in added_lines(path):
            problems.extend(f"{printable(path)}:{number}: {name}" for name in line_rules(line))

    if not problems:
        return 0

    print("pre-commit: commit blocked. Matched text is not shown.", file=sys.stderr)
    for problem in problems:
        print(f"  {problem}", file=sys.stderr)
    print(
        "Fix: unstage the file (git restore --staged <file>) or remove the value, then commit again.\n"
        "Real values belong in ~/kota-secrets, never in the repository. If a real one was\n"
        "written to a file, treat it as exposed once it has left this machine and rotate it.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
