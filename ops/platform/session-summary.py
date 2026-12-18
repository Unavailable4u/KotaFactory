#!/usr/bin/env python3
"""Summarise one OpenCode session of a seat: model steps and tool calls per turn, and what repeated.

Use it to see whether a seat ends its turns (docs/platform/band-seat-setup.md, section 8):

    cd ~/kota-runs/<label>/result                       # session list only shows the sessions of this folder
    ~/kota/seats/bin/opencode-<seat> session list | head -8
    ~/kota/seats/bin/opencode-<seat> export ses_XXXX > ~/<seat>-session.json
    python3 ops/platform/session-summary.py ~/<seat>-session.json

Do not export with --sanitize: that hides the tool inputs and outputs this script prints. The export holds
the whole conversation, so read the output before pasting it anywhere and replace anything key-like with XXX.
Reads one file, changes nothing, prints truncated text only.
"""
import collections
import json
import re
import sys


def short(value, limit=200):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = re.sub(r"\s+", " ", text)
    return text[:limit] + ("..." if len(text) > limit else "")


def main(argv):
    if len(argv) != 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(argv) == 2 else 2
    try:
        raw = open(argv[1], encoding="utf-8").read()
    except OSError as error:
        print("cannot read", argv[1], "-", error.strerror)
        return 1
    start = raw.find("{")  # the export command prints a first line before the JSON
    if start < 0:
        print("no JSON found in", argv[1])
        return 1
    try:
        data = json.loads(raw[start:])
    except json.JSONDecodeError as error:
        print("not a valid export:", error)
        return 1
    messages = data.get("messages", [])

    turns = []  # one per user message: [steps, tool calls, calls of the most used tool by name]
    current = None
    calls = []
    texts = []
    for message in messages:
        role = message.get("info", {}).get("role")
        if role == "user" or current is None:
            current = {"steps": 0, "tools": collections.Counter()}
            turns.append(current)
        for part in message.get("parts", []):
            kind = part.get("type")
            if kind == "step-finish":
                current["steps"] += 1
            elif kind == "tool":
                state = part.get("state", {})
                tool = part.get("tool")
                current["tools"][tool] += 1
                calls.append((tool, state.get("input"), state.get("output"), state.get("status")))
            elif kind == "text" and role == "assistant":
                texts.append(part.get("text", ""))

    total_steps = sum(t["steps"] for t in turns)
    print(f"messages: {len(messages)}   turns: {len(turns)}   model steps: {total_steps}   tool calls: {len(calls)}")
    print()
    print("turn  steps  tool calls  most used tool")
    for number, turn in enumerate(turns, 1):
        tools = turn["tools"]
        top = tools.most_common(1)[0] if tools else ("-", 0)
        print(f"{number:4d}  {turn['steps']:5d}  {sum(tools.values()):10d}  {top[0]} x{top[1]}")

    print()
    counts = collections.Counter(c[0] for c in calls)
    for tool, count in counts.most_common():
        print(f"{count:5d}  {tool}")
    if calls:
        top_tool = counts.most_common(1)[0][0]
        repeated = [c for c in calls if c[0] == top_tool]
        print(f"\nFirst 2 and last 2 calls of {top_tool}:")
        for call in repeated[:2] + repeated[-2:]:
            print("  input :", short(call[1]))
            print("  output:", short(call[2]))
            print("  status:", call[3])
        print("\nDistinct outputs of that tool:", len({str(c[2]) for c in repeated}))
    print("\nLast 3 assistant text parts:")
    for text in texts[-3:]:
        print("  -", short(text))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
