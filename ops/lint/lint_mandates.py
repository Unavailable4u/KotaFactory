#!/usr/bin/env python3
"""Check seat mandates against the organizer vocabulary and generic wording rules."""
from __future__ import annotations

import argparse
import importlib
import re
import sys
from pathlib import Path

DEFAULT_KICKOFF = Path("~/kota/starfield-buildathon-2026")
EVIDENCE_TEMPLATES = Path(__file__).resolve().parents[2] / "templates" / "evidence"
MIN_WORDS = 250
MAX_WORDS = 520
HEADER_FIELDS = ("Harness:", "Model:", "Provider:", "Effort:", "Fallbacks:")
PROSE_SLASHES = frozenset({"and/or", "import/export", "read/write", "pass/fail", "on/off"})

SHAPES = (
    ("slash-path", re.compile(r"(?<![A-Za-z0-9_])/[A-Za-z][A-Za-z0-9_]*(?:[/-][A-Za-z0-9_{}]+)*")),
    ("relative-path", re.compile(r"(?<![A-Za-z0-9._/-])[A-Za-z0-9._-]+/[A-Za-z0-9._{}/-]+")),
    ("snake-case", re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b", re.IGNORECASE)),
    ("kebab-case", re.compile(r"\b[a-z][a-z0-9]*(?:-[a-z0-9]+)+\b", re.IGNORECASE)),
)


def load_vocabulary(kickoff: Path) -> tuple[str, ...]:
    """Load the organizer's own exposure vocabulary module from the kickoff clone."""
    if not kickoff.is_dir():
        raise FileNotFoundError(f"kickoff folder not found: {kickoff}")
    if not (kickoff / "harness" / "vocabulary.py").is_file():
        raise FileNotFoundError(f"organizer vocabulary module not found under: {kickoff}")
    sys.path.insert(0, str(kickoff))
    try:
        module = importlib.import_module("harness.vocabulary")
        terms = module.for_track("exposure")
    except Exception as exc:
        raise RuntimeError(f"could not load organizer exposure vocabulary: {exc}") from exc
    if not terms:
        raise RuntimeError("organizer exposure vocabulary is empty")
    return tuple(str(term) for term in terms)


def line_number(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def scan_file(path: Path, vocabulary: tuple[str, ...], final: bool,
              mandate_rules: bool = True) -> list[tuple[int, str, str]]:
    text = path.read_text(encoding="utf-8")
    findings: list[tuple[int, str, str]] = []
    lines = text.splitlines()

    if mandate_rules:
        for index, field in enumerate(HEADER_FIELDS):
            if index >= len(lines) or not lines[index].startswith(field):
                findings.append((index + 1, "header", field))
            elif not lines[index][len(field):].strip():
                findings.append((index + 1, "header", f"{field} value is empty"))

    # The first five lines are machine-readable seat configuration. Model ids
    # and provider URLs legitimately contain slashes and hyphens, so scan the
    # mandate prose separately while continuing to validate the header above.
    header_is_valid = (
        mandate_rules
        and len(lines) >= len(HEADER_FIELDS)
        and all(lines[i].startswith(field) for i, field in enumerate(HEADER_FIELDS))
    )
    body_start = (
        sum(len(line) + 1 for line in lines[:len(HEADER_FIELDS)])
        if header_is_valid else 0
    )
    scan_text = text[body_start:]

    for kind, pattern in SHAPES:
        for match in pattern.finditer(scan_text):
            if kind == "relative-path" and match.group(0).lower() in PROSE_SLASHES:
                continue
            findings.append((
                line_number(text, body_start + match.start()), kind, match.group(0)
            ))

    for term in vocabulary:
        pattern = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(term) + r"(?![A-Za-z0-9_])", re.IGNORECASE)
        for match in pattern.finditer(scan_text):
            findings.append((
                line_number(text, body_start + match.start()),
                "exposure-vocabulary",
                match.group(0),
            ))

    if final:
        for match in re.finditer(r"<[^<>\n]+>", text):
            findings.append((line_number(text, match.start()), "placeholder", match.group(0)))

    if mandate_rules:
        words = len(text.split())
        if not MIN_WORDS <= words <= MAX_WORDS:
            findings.append((1, "word-count", str(words)))

    ordered = sorted(
        (item[0], item[1], item[2].lower(), item) for item in set(findings)
    )
    return [row[-1] for row in ordered]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final", action="store_true", help="also reject all remaining angle-bracket placeholders")
    parser.add_argument("--dir", default="mandates", help="directory containing mandate files (default: mandates)")
    parser.add_argument("--kickoff", default=str(DEFAULT_KICKOFF), help="kickoff clone containing the organizer harness")
    args = parser.parse_args()

    mandate_dir = Path(args.dir).expanduser().resolve()
    if not mandate_dir.is_dir():
        print(f"ERROR: mandate directory not found: {mandate_dir}", file=sys.stderr)
        return 2

    files = sorted(mandate_dir.glob("*.md"))
    if not files:
        print(f"ERROR: no mandate files found in {mandate_dir}", file=sys.stderr)
        return 2

    try:
        vocabulary = load_vocabulary(Path(args.kickoff).expanduser().resolve())
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    mandate_rules = mandate_dir != EVIDENCE_TEMPLATES.resolve()
    count = 0
    for path in files:
        for line, kind, term in scan_file(path, vocabulary, args.final, mandate_rules):
            print(f"{path.name}:{line}: {kind}: {term}")
            count += 1

    label = "mandate" if mandate_rules else "evidence template"
    if count:
        print(f"FAIL: {count} finding(s) across {len(files)} {label} file(s)")
        return 1
    print(f"PASS: 0 flags across {len(files)} {label} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
