#!/usr/bin/env python3
"""Synthetic requirements document for the context test (T4 of the gauntlet).

A neutral document about a made-up community tool library: about 4,000 words and 40 numbered
obligations. Each obligation has an invented code word in its heading and one deadline written as
"within N <unit>". The text is generated from a fixed seed, so every model gets the identical
document and the answer can be checked by a program. It uses no vocabulary from any hackathon
track. Standard library only.
"""
from __future__ import annotations

import argparse
import random

SEED = 4177
COUNT = 40

CODE_WORDS = (
    "amberlock", "bristlefen", "cobaltine", "dunmarrow", "eskerhal", "fennick", "glaswick", "hollowmere",
    "ivorette", "juniperfold", "kestrelby", "lanternwick", "marrowgate", "nettlebrook", "oakenshaw",
    "pinchwell", "quillmoor", "rushlight", "saltmarrow", "tarnhollow", "umberfield", "vellumby", "wrenmoor",
    "yarrowby", "zephyrnook", "ashgrove", "barleyfold", "coppergate", "dovecote", "elderwick", "flintmoor",
    "gorsebank", "heatherby", "inkwell", "jaspermoor", "kilnfield", "larchmoor", "mossgate", "nightjar",
    "orchardby",
)
ROLES = ("desk volunteer", "shed steward", "treasurer", "safety officer", "membership clerk", "repair lead",
         "locker warden", "newsletter editor")
THINGS = ("register", "log", "binder", "tally", "folder", "notebook")
UNITS = ("days", "hours", "minutes", "weeks", "working days")
ACTIONS = ("update", "reconcile", "check and file", "close out", "review and stamp", "copy and store")
TRIGGERS = ("each item being returned", "the end of every opening day", "a new member being registered",
            "a repair being completed", "a donation being received", "a complaint being logged",
            "a locker being assigned", "a loan being extended")
PLACES = ("front desk", "tool shed", "repair bench", "members' lounge", "loading bay")

CONTEXT = (
    "The {code} {thing} was introduced after the {year} review of how the {place} handles everyday borrowing.",
    "Volunteers have kept a {code} {thing} at the {place} since the winter of {year}, and the habit has stuck.",
    "Members rarely see the {code} {thing}, yet the {place} relies on it whenever a disagreement about a loan comes up.",
    "Nobody remembers who first named the {code} {thing}, but the {year} handover notes already mention it.",
    "The {code} {thing} lives at the {place}, and newcomers are shown it during their first shift.",
)
RULE = "The {role} must {action} the {code} {thing} within {limit} {unit} of {trigger}, and must sign the entry with their initials."
DETAIL = (
    "Entries older than {d1} years are archived, and the {thing} may hold at most {d2} open lines at any one time.",
    "A full {thing} is replaced after {d1} years, and no more than {d2} pages are ever kept on the shelf.",
    "Corrections are made in a different colour, and the {thing} is never allowed to carry more than {d2} unsigned lines.",
)
EXCEPTION = (
    "If the {role} is absent, the {role2} takes over the duty and notes the handover on the shared board before the next opening.",
    "When the {role} is on leave, the {role2} covers the duty and leaves a short note for the {role} on the shared board.",
)
INTRO = (
    "# Harbourlight Community Tool Library: Volunteer Operating Obligations\n\n"
    "This document sets out how the volunteers of the Harbourlight Community Tool Library run the lending shed. "
    "It was written for new volunteers and for the committee, and it replaces every earlier set of house rules. "
    "The library lends hand tools, garden equipment and a small number of power tools to members who live nearby. "
    "Most of what follows is routine, but each rule exists because something once went wrong without it.\n\n"
    "There are {count} numbered obligations. Each one is binding on the role named in it, and each one is about a "
    "single record that the role must keep. Every record has its own invented code word, which appears in the "
    "heading of its obligation and nowhere else in this document except inside that obligation. The code word is "
    "only a label: it says nothing about what the record holds. Read every obligation carefully, because the "
    "deadlines differ from one record to the next and are never shared between them.\n"
)
OUTRO = (
    "## Closing remarks\n\n"
    "The committee reviews this document every spring. Suggestions for changes go to the secretary in writing, and "
    "a change only takes effect after the committee has voted on it at a monthly meeting. Until then, every volunteer "
    "follows the obligations exactly as written above, including the ones that feel fussy. Visitors who ask about the "
    "library are welcome to read a printed copy at the front desk, but they may not take it away.\n"
)


def _pick(rng: random.Random, options):
    return options[rng.randrange(len(options))]


def build(seed: int = SEED):
    """Return (document text, list of obligations). Each obligation is a dict with n, code, limit, unit."""
    rng = random.Random(seed)
    words = list(CODE_WORDS[:COUNT])
    rng.shuffle(words)
    obligations = []
    parts = [INTRO.format(count=COUNT)]
    for n, code in enumerate(words, start=1):
        limit = rng.randint(3, 97)
        unit = _pick(rng, UNITS)
        role = _pick(rng, ROLES)
        others = [r for r in ROLES if r != role]
        decoys = []
        while len(decoys) < 2:
            value = rng.randint(2, 15)
            if value != limit and value not in decoys:
                decoys.append(value)
        fill = dict(
            n=n, code=code, thing=_pick(rng, THINGS), role=role, role2=_pick(rng, others),
            place=_pick(rng, PLACES), year=rng.randint(2012, 2024), limit=limit, unit=unit,
            action=_pick(rng, ACTIONS), trigger=_pick(rng, TRIGGERS), d1=decoys[0], d2=decoys[1],
        )
        sentences = [
            _pick(rng, CONTEXT), RULE, _pick(rng, DETAIL), _pick(rng, EXCEPTION),
        ]
        body = " ".join(s.format(**fill) for s in sentences)
        parts.append(f"## Obligation {n}: the {code} {fill['thing']}\n\n{body}\n")
        obligations.append({"n": n, "code": code, "limit": limit, "unit": unit})
    parts.append(OUTRO)
    return "\n".join(parts), obligations


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Print the synthetic document and its answer key.")
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--answers", action="store_true", help="print the answer key instead of the document")
    args = ap.parse_args(argv)
    text, obligations = build(args.seed)
    if args.answers:
        for o in obligations:
            print(f"{o['n']}: {o['code']} {o['limit']}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
