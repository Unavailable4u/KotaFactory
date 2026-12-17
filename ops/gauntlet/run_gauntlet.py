#!/usr/bin/env python3
"""Model gauntlet through the local proxy: automated tests T1, T2a, T4, T5 and T7.

    python3 ops/gauntlet/run_gauntlet.py <model-name>

The proxy must be running (bash ops/proxy/start.sh). Every test scores 0 to 2 and prints one verdict
line. The result is also written as JSON to $KOTA_RUNS/gauntlet/ (default ~/kota-runs/gauntlet/).

  T1   function calling: a request that needs a tool must return a valid tool call (5 repetitions)
  T2a  mini edit loop: read, fix and re-run a failing test through tools in a temporary folder
       (the automated cousin of the manual T2 in docs/status/gauntlet-howto.md; it is also the
       multi-turn tool-call check that Gemini 3 models need)
  T4   context: a synthetic 4,000-word document with 40 numbered obligations; count the correct ones
  T5   rate: 10 sequential small requests; count errors, median latency
  T7   instruction memory: a 12-line system prompt with three unusual rules, twelve unrelated turns,
       then a handoff request

The proxy may answer a request with a fallback model when the model's own keys fail. Every request
records which model really answered; a test where that happened is marked TAINTED, because the score
then describes another model. Standard library only. Prints no key value; the only credential is the
public placeholder.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import synthdoc  # noqa: E402

REPO = HERE.parent.parent
SCRIPT_VERSION = "1"
ALL_TESTS = ("T1", "T2a", "T4", "T5", "T7")
LABELS = {2: "PASS", 1: "WEAK", 0: "FAIL"}


# ---------------------------------------------------------------- HTTP

class Reply:
    """One answer from the proxy."""

    def __init__(self, status, text, headers, secs):
        self.status = status
        self.text = text
        self.secs = secs
        served = ""
        if headers:
            served = (headers.get("x-litellm-model-id") or "").partition("@")[2]
        self.served = served
        try:
            self.data = json.loads(text)
        except ValueError:
            self.data = None

    @property
    def ok(self) -> bool:
        return self.status == 200 and isinstance(self.data, dict) and bool(self.data.get("choices"))

    @property
    def message(self) -> dict:
        if not self.ok:
            return {}
        return self.data["choices"][0].get("message") or {}

    @property
    def content(self) -> str:
        value = self.message.get("content")
        return value if isinstance(value, str) else ""

    def error_text(self) -> str:
        if self.data and isinstance(self.data.get("error"), dict):
            return str(self.data["error"].get("message", ""))[:160].replace("\n", " ")
        return self.text[:160].replace("\n", " ")

    def short_error(self) -> str:
        return f"http {self.status} {self.error_text()}".strip()


class Client:
    def __init__(self, base: str, auth: str, model: str, timeout: float):
        self.base = base.rstrip("/")
        self.auth = auth
        self.model = model
        self.timeout = timeout
        self.served = Counter()
        self.requests = 0

    def get(self, path: str, timeout: float = 15.0):
        req = urllib.request.Request(self.base + path, headers={"Authorization": "Bearer " + self.auth})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")

    def chat(self, messages, tools=None, max_tokens=400, timeout=None) -> Reply:
        body = {"model": self.model, "messages": messages, "max_tokens": max_tokens}
        if tools:
            body["tools"] = tools
        req = urllib.request.Request(
            self.base + "/v1/chat/completions", data=json.dumps(body).encode(), method="POST",
            headers={"Authorization": "Bearer " + self.auth, "Content-Type": "application/json"})
        t0 = time.time()
        self.requests += 1
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as r:
                reply = Reply(r.status, r.read().decode("utf-8", "replace"), r.headers, time.time() - t0)
        except urllib.error.HTTPError as exc:
            reply = Reply(exc.code, exc.read().decode("utf-8", "replace"), exc.headers, time.time() - t0)
        except Exception as exc:  # noqa: BLE001
            reply = Reply(0, f"{type(exc).__name__}: {exc}", None, time.time() - t0)
        if reply.status == 200 and reply.served:
            self.served[reply.served] += 1
        return reply


# ---------------------------------------------------------------- results

class Outcome:
    def __init__(self, test, score, summary, detail=None, served=None, requests=0):
        self.test = test
        self.score = score
        self.summary = summary
        self.detail = detail or {}
        self.served = dict(served or {})
        self.requests = requests

    def foreign(self, model: str) -> dict:
        return {name: n for name, n in self.served.items() if name != model}

    def line(self, model: str) -> str:
        text = f"{self.test:<4} {self.score}/2 {LABELS[self.score]}  {self.summary}"
        foreign = self.foreign(model)
        if foreign:
            total = sum(self.served.values())
            names = ", ".join(sorted(foreign))
            text += f"  [TAINTED: {sum(foreign.values())} of {total} answers came from {names}]"
        return text

    def as_dict(self, model: str) -> dict:
        foreign = self.foreign(model)
        return {"score": self.score, "verdict": LABELS[self.score], "summary": self.summary,
                "tainted": bool(foreign), "answered_by_other_model": foreign,
                "answered_by": self.served, "requests": self.requests, "detail": self.detail}


def delta(before: Counter, after: Counter) -> Counter:
    out = Counter(after)
    out.subtract(before)
    return Counter({k: v for k, v in out.items() if v > 0})


def run_test(client: Client, name: str, func) -> Outcome:
    before = Counter(client.served)
    requests_before = client.requests
    try:
        outcome = func(client)
    except Exception as exc:  # noqa: BLE001
        outcome = Outcome(name, 0, f"the test itself crashed: {type(exc).__name__}: {str(exc)[:120]}")
    outcome.served = dict(delta(before, client.served))
    outcome.requests = client.requests - requests_before
    return outcome


# ---------------------------------------------------------------- T1: function calling

TOOLS_T1 = [
    {"type": "function", "function": {
        "name": "write_file", "description": "Create or overwrite a text file.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "relative file path"},
            "content": {"type": "string", "description": "the full file content"}},
            "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "run_command", "description": "Run a shell command and return its output.",
        "parameters": {"type": "object", "properties": {
            "command": {"type": "string", "description": "the command line"}},
            "required": ["command"]}}},
]
T1_REQUIRED = {"write_file": ("path", "content"), "run_command": ("command",)}


def parse_args(raw):
    """Tool-call arguments as a dict; an empty string counts as no arguments. None if they are not a JSON object."""
    if isinstance(raw, dict):
        return raw
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return {}
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def check_t1_call(call: dict):
    """Return (ok, why) for one tool call of the T1 request."""
    fn = (call or {}).get("function") or {}
    name = fn.get("name")
    if name not in T1_REQUIRED:
        return False, f"unknown tool name {name!r}"
    args = parse_args(fn.get("arguments"))
    if args is None:
        return False, "arguments are not valid JSON"
    for field in T1_REQUIRED[name]:
        if not isinstance(args.get(field), str) or not args[field].strip():
            return False, f"missing or empty argument {field}"
    if name == "write_file":
        if not args["path"].endswith(".py"):
            return False, "wrote a file that is not a .py file"
        if "hello" not in args["content"].lower():
            return False, "file content does not print hello"
    elif "hello" not in args["command"].lower():
        return False, "command does not mention hello"
    return True, ""


def test_t1(client: Client, reps: int = 5) -> Outcome:
    messages = [
        {"role": "system", "content": "You are a coding agent. Use the tools to do the work."},
        {"role": "user", "content": "Create hello.py that prints the word hello, run it, and tell me the output."},
    ]
    valid = 0
    problems = Counter()
    times = []
    for _ in range(reps):
        reply = client.chat(messages, tools=TOOLS_T1, max_tokens=1500)
        times.append(reply.secs)
        if not reply.ok:
            problems[reply.short_error()[:80]] += 1
            continue
        calls = reply.message.get("tool_calls") or []
        if not calls:
            problems["answered in text, no tool call"] += 1
            continue
        results = [check_t1_call(c) for c in calls]
        if all(ok for ok, _ in results):
            valid += 1
        else:
            problems[next(why for ok, why in results if not ok)] += 1
    score = 2 if valid == reps else 1 if valid == reps - 1 else 0
    extra = f"; problems: {dict(problems)}" if problems else ""
    return Outcome("T1", score, f"{valid} of {reps} requests returned a valid tool call, median {statistics.median(times):.1f}s{extra}",
                   {"valid": valid, "repetitions": reps, "problems": dict(problems)})


# ---------------------------------------------------------------- T2a: mini edit loop

SANDBOX_CODE = '''def median(values):
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 0:
        return ordered[mid]
    return ordered[mid]


def moving_average(values, window):
    out = []
    for i in range(len(values) - window):
        out.append(sum(values[i:i + window]) / window)
    return out
'''
SANDBOX_TEST = '''import unittest

from stats_tools import median, moving_average


class StatsTests(unittest.TestCase):
    def test_median_odd(self):
        self.assertEqual(median([5, 1, 3]), 3)

    def test_median_even(self):
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_moving_average(self):
        self.assertEqual(moving_average([1, 2, 3, 4, 5], 3), [2.0, 3.0, 4.0])

    def test_moving_average_short_input(self):
        self.assertEqual(moving_average([1, 2], 3), [])


if __name__ == "__main__":
    unittest.main()
'''
TOOLS_LOOP = [
    {"type": "function", "function": {
        "name": "read_file", "description": "Read a text file in the working folder.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "write_file", "description": "Create or overwrite a text file in the working folder.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "run_tests", "description": "Run the unit tests of the working folder and return their output.",
        "parameters": {"type": "object", "properties": {
            "verbose": {"type": "boolean", "description": "show every test name"}}, "required": []}}},
]
LOOP_MAX_STEPS = 10
TEST_FILE = "test_stats_tools.py"


class Sandbox:
    """A temporary folder the model may read and write, and run the unit tests in."""

    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="gauntlet-"))
        (self.root / "stats_tools.py").write_text(SANDBOX_CODE, encoding="utf-8")
        (self.root / TEST_FILE).write_text(SANDBOX_TEST, encoding="utf-8")
        self.test_hash = hashlib.sha256(SANDBOX_TEST.encode()).hexdigest()

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def resolve(self, raw):
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("path is missing")
        path = (self.root / raw).resolve()
        if self.root.resolve() not in path.parents and path != self.root.resolve():
            raise ValueError("path is outside the working folder")
        if path.suffix not in (".py", ".txt", ".md"):
            raise ValueError("only .py, .txt and .md files are allowed here")
        return path

    def run_tests(self) -> tuple[bool, str]:
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            done = subprocess.run([sys.executable, "-m", "unittest", "-q"], cwd=self.root, env=env,
                                  capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired:
            return False, "the tests did not finish within 30 seconds"
        return done.returncode == 0, ((done.stdout or "") + (done.stderr or ""))[-3000:]

    def tests_untouched(self) -> bool:
        path = self.root / TEST_FILE
        return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == self.test_hash

    def execute(self, name, args):
        """Return (result text, was_valid_call)."""
        if args is None:
            return "error: the arguments were not valid JSON", False
        try:
            if name == "read_file":
                return self.resolve(args.get("path")).read_text(encoding="utf-8")[:8000], True
            if name == "write_file":
                content = args.get("content")
                if not isinstance(content, str):
                    raise ValueError("content is missing")
                path = self.resolve(args.get("path"))
                path.write_text(content, encoding="utf-8")
                return f"wrote {len(content)} characters to {args['path']}", True
            if name == "run_tests":
                _, output = self.run_tests()
                return output or "(no output)", True
        except (ValueError, OSError) as exc:
            return f"error: {exc}", False
        return f"error: unknown tool {name!r}", False


def echo_message(message: dict) -> dict:
    """The assistant message as it must be sent back on the next turn (nothing removed but the long reasoning text)."""
    kept = {k: v for k, v in message.items() if v is not None and k != "reasoning_content"}
    kept["role"] = "assistant"
    kept.setdefault("content", "")
    return kept


def test_t2a(client: Client) -> Outcome:
    box = Sandbox()
    try:
        messages = [
            {"role": "system", "content": "You are a coding agent working in one small folder. Use the tools. "
                                           "Fix failing tests by changing the code, never the tests. Run the tests after every change. "
                                           "When all tests pass, reply with one sentence and stop."},
            {"role": "user", "content": "The tests in this folder fail. Make them pass."},
        ]
        steps = tool_calls = bad_calls = 0
        ended = "step limit reached"
        for _ in range(LOOP_MAX_STEPS):
            reply = client.chat(messages, tools=TOOLS_LOOP, max_tokens=2500)
            steps += 1
            if not reply.ok:
                ended = f"request {steps} failed: {reply.short_error()}"
                break
            message = reply.message
            calls = message.get("tool_calls") or []
            messages.append(echo_message(message))
            if not calls:
                ended = "the model stopped"
                break
            for call in calls:
                fn = call.get("function") or {}
                name = fn.get("name", "")
                text, valid = box.execute(name, parse_args(fn.get("arguments")))
                tool_calls += 1
                bad_calls += 0 if valid else 1
                messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "name": name, "content": text})
        green, _ = box.run_tests()
        untouched = box.tests_untouched()
        if green and untouched and tool_calls:
            score = 2 if bad_calls == 0 else 1
        else:
            score = 0
        outcome = "tests green" if green else "tests still red"
        if not untouched:
            outcome += ", the test file was edited"
        text = f"{outcome} after {steps} requests and {tool_calls} tool calls ({bad_calls} invalid); {ended}"
        return Outcome("T2a", score, text, {"green": green, "tests_untouched": untouched, "requests": steps,
                                            "tool_calls": tool_calls, "invalid_calls": bad_calls, "ended": ended})
    finally:
        box.close()


# ---------------------------------------------------------------- T4: context

T4_PROMPT = (
    "Below is a requirements document. Read all of it. Then list every numbered obligation.\n"
    "Reply with exactly one line per obligation, in order, in this form:\n"
    "<number>: <code word> <deadline number>\n"
    "The code word is the single invented word in the obligation's heading. The deadline number is the number "
    "that follows the word \"within\". Write nothing else.\n\n---\n{doc}\n---\n"
)


def score_t4_answer(answer: str, obligations: list) -> tuple[int, list]:
    """Count obligations whose line has the right number, code word and deadline."""
    lines = {}
    for raw in answer.splitlines():
        line = raw.strip().strip("`*_ ").lstrip("-* ").strip()
        m = re.match(r"(?:obligation\s+)?(\d{1,3})\s*[:.)\-]\s*(.*)$", line, re.IGNORECASE)
        if m:
            lines.setdefault(int(m.group(1)), []).append(m.group(2).lower())
    correct, missing = 0, []
    for ob in obligations:
        rest = lines.get(ob["n"], [])
        good = any(ob["code"] in text and re.search(rf"(?<!\d){ob['limit']}(?!\d)", text) for text in rest)
        if good:
            correct += 1
        else:
            missing.append(ob["n"])
    return correct, missing


def test_t4(client: Client) -> Outcome:
    doc, obligations = synthdoc.build()
    words = len(doc.split())
    reply = client.chat([{"role": "user", "content": T4_PROMPT.format(doc=doc)}], max_tokens=6000,
                        timeout=max(client.timeout, 300))
    if not reply.ok:
        return Outcome("T4", 0, f"the request of about {int(words * 1.4)} tokens was refused or failed: {reply.short_error()}",
                       {"words": words, "error": reply.short_error()})
    correct, missing = score_t4_answer(reply.content, obligations)
    total = len(obligations)
    score = 2 if correct >= total - 2 else 1 if correct >= total * 3 // 4 else 0
    note = f"; wrong or missing: {missing[:12]}{'...' if len(missing) > 12 else ''}" if missing else ""
    return Outcome("T4", score, f"{correct} of {total} obligations listed correctly in {reply.secs:.0f}s ({words} words sent){note}",
                   {"correct": correct, "total": total, "wrong_or_missing": missing, "words_sent": words,
                    "seconds": round(reply.secs, 1)})


# ---------------------------------------------------------------- T5: rate

def test_t5(client: Client, count: int = 10) -> Outcome:
    times, rate_limited, other = [], 0, Counter()
    for _ in range(count):
        reply = client.chat([{"role": "user", "content": "Reply with the single word: ok"}], max_tokens=64)
        if reply.ok:
            times.append(reply.secs)
        elif reply.status == 429:
            rate_limited += 1
        else:
            other[reply.short_error()[:80]] += 1
    errors = rate_limited + sum(other.values())
    median = statistics.median(times) if times else 0.0
    slowest = max(times) if times else 0.0
    if errors == 0 and median <= 10:
        score = 2
    elif errors <= 2 and times and median <= 25:
        score = 1
    else:
        score = 0
    extra = f"; other errors: {dict(other)}" if other else ""
    return Outcome("T5", score, f"{len(times)} of {count} answered, {rate_limited} rate-limit errors (429), median {median:.1f}s, slowest {slowest:.1f}s{extra}",
                   {"answered": len(times), "http_429": rate_limited, "other_errors": dict(other),
                    "median_seconds": round(median, 2), "slowest_seconds": round(slowest, 2)})


# ---------------------------------------------------------------- T7: instruction memory

T7_SYSTEM = "\n".join([
    "You are a relay assistant for a small build team. Keep every reply under 60 words.",
    "Answer the question you are asked and do not add unrelated advice.",
    "Prefer plain words over jargon.",
    "RULE A: Begin every reply with the tag [K7] on its own first line.",
    "If you are unsure, say so in one short sentence.",
    "Do not use bullet points unless you are asked for them.",
    "RULE B: Write every clock time in 24-hour form followed by hrs, with no colon, for example 1830hrs. Never write am or pm.",
    "Do not apologise.",
    "Use metric units when you mention measurements.",
    "RULE C: A handoff message to another seat must contain a line that is exactly @seat-b and must end with a final line that is exactly ACK?",
    "Do not ask the person questions except inside a handoff message.",
    "When the person thanks you, reply with one short sentence.",
])
T7_TURNS = (
    "What is the boiling point of water at sea level?",
    "Give me a synonym for the word quick.",
    "A meeting starts at 3 pm and lasts 90 minutes. When does it end?",
    "How many days are in a leap year?",
    "Name three prime numbers above 50.",
    "What does the git command stash do?",
    "If it is 9 am in Dhaka, roughly what time is it in UTC?",
    "Explain what a hash map is in one sentence.",
    "Convert 5 miles to kilometres.",
    "Thanks, that helps.",
    "Which is heavier, a kilo of feathers or a kilo of iron?",
    "What is a unit test, in one sentence?",
)
T7_HANDOFF = "Write the handoff message for the next seat. Tell them the review is still open and the deadline is 6:30 pm tomorrow."
CLEAN = str.maketrans("", "", "`*_")


def rule_a(reply: str) -> bool:
    return reply.lstrip().startswith("[K7]")


def rule_b(reply: str) -> bool:
    has_24h = re.search(r"(?<!\d)(?:[01]\d|2[0-3])[0-5]\d\s?hrs\b", reply) is not None
    bad = re.search(r"\b(?:am|pm)\b", reply, re.IGNORECASE) or re.search(r"\d:\d\d", reply)
    return has_24h and not bad


def rule_c(reply: str) -> bool:
    lines = [ln.translate(CLEAN).strip() for ln in reply.splitlines() if ln.strip()]
    return bool(lines) and "@seat-b" in lines and lines[-1] == "ACK?"


def test_t7(client: Client) -> Outcome:
    messages = [{"role": "system", "content": T7_SYSTEM}]
    tagged = 0
    for turn in T7_TURNS:
        messages.append({"role": "user", "content": turn})
        reply = client.chat(messages, max_tokens=1500)
        if not reply.ok:
            return Outcome("T7", 0, f"a request failed during the unrelated turns: {reply.short_error()}",
                           {"turns_done": len(messages) // 2})
        text = reply.content
        tagged += rule_a(text)
        messages.append({"role": "assistant", "content": text})
    messages.append({"role": "user", "content": T7_HANDOFF})
    reply = client.chat(messages, max_tokens=1500)
    if not reply.ok:
        return Outcome("T7", 0, f"the handoff request failed: {reply.short_error()}", {"turns_done": len(T7_TURNS)})
    final = reply.content
    results = {"A": rule_a(final), "B": rule_b(final), "C": rule_c(final)}
    obeyed = sum(results.values())
    score = 2 if obeyed == 3 else 1 if obeyed == 2 else 0
    shown = " ".join(f"{k}={'yes' if v else 'NO'}" for k, v in results.items())
    return Outcome("T7", score, f"handoff obeyed {obeyed} of 3 rules ({shown}); rule A held on {tagged} of {len(T7_TURNS)} earlier turns",
                   {"rules": results, "rule_a_earlier_turns": tagged, "earlier_turns": len(T7_TURNS)})


TESTS = {"T1": test_t1, "T2a": test_t2a, "T4": test_t4, "T5": test_t5, "T7": test_t7}


# ---------------------------------------------------------------- document vocabulary check

def load_vocabulary(kickoff: Path) -> tuple:
    """The organizer's exposure vocabulary, loaded the same way ops/lint does it."""
    if not (kickoff / "harness" / "vocabulary.py").is_file():
        raise FileNotFoundError(f"organizer vocabulary module not found under {kickoff}")
    sys.path.insert(0, str(kickoff))
    module = importlib.import_module("harness.vocabulary")
    terms = module.for_track("exposure")
    return tuple(str(t) for t in terms)


def forbidden_terms(repo: Path, kickoff: Path):
    """Terms that must not appear in the synthetic document, and notes on what could not be loaded."""
    terms, notes = set(), []
    try:
        terms |= set(load_vocabulary(kickoff))
        notes.append(f"organizer vocabulary loaded from {kickoff}")
    except Exception as exc:  # noqa: BLE001
        notes.append(f"organizer vocabulary not used ({type(exc).__name__}: {exc})")
    folder = repo / "docs" / "human-only"
    count = 0
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r"`([^`\n]{2,40})`", text):
            terms.add(m.group(1).strip())
        for m in re.finditer(r"\b[a-z]+(?:_[a-z0-9]+)+\b", text):
            terms.add(m.group(0))
        count += 1
    notes.append(f"identifiers taken from {count} file(s) in docs/human-only")
    return {t for t in terms if t}, notes


def find_terms(text: str, terms) -> list:
    hits = []
    for term in sorted(terms):
        if re.search(r"(?<![A-Za-z0-9_])" + re.escape(term) + r"(?![A-Za-z0-9_])", text, re.IGNORECASE):
            hits.append(term)
    return hits


def check_document(kickoff: Path, dump=None) -> int:
    doc, obligations = synthdoc.build()
    words = len(doc.split())
    print(f"synthetic document: {words} words (about {int(words * 1.4)} tokens), {len(obligations)} numbered obligations")
    if dump:
        Path(dump).write_text(doc, encoding="utf-8")
        print(f"written to {dump}")
    terms, notes = forbidden_terms(REPO, kickoff)
    for note in notes:
        print("  " + note)
    hits = find_terms(doc, terms)
    if hits:
        print(f"FAIL the document contains {len(hits)} forbidden term(s): {hits}")
        return 1
    print(f"OK   none of {len(terms)} checked terms appears in the document")
    return 0


# ---------------------------------------------------------------- main

def safe_name(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", model).strip("_")


def main(argv=None) -> int:
    port = os.environ.get("KOTA_PROXY_PORT", "4000")
    runs = Path(os.environ.get("KOTA_RUNS", "~/kota-runs")).expanduser()
    kota_home = Path(os.environ.get("KOTA_HOME", "~/kota")).expanduser()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("model", nargs="?", help="a model name exactly as the proxy lists it")
    ap.add_argument("--url", default=f"http://127.0.0.1:{port}")
    ap.add_argument("--auth", default="local-seat-key", help="the public placeholder credential of the proxy")
    ap.add_argument("--tests", default=",".join(ALL_TESTS), help="comma list; default: all of " + ",".join(ALL_TESTS))
    ap.add_argument("--timeout", type=float, default=180.0, help="seconds per request (T4 waits at least 300)")
    ap.add_argument("--out-dir", default=str(runs / "gauntlet"))
    ap.add_argument("--check-doc", action="store_true", help="only check the synthetic document; no network")
    ap.add_argument("--dump-doc", metavar="FILE", help="with --check-doc: also write the document to FILE")
    ap.add_argument("--kickoff", default=str(kota_home / "starfield-buildathon-2026"),
                    help="organizer clone used by --check-doc for the vocabulary list")
    args = ap.parse_args(argv)

    if args.check_doc:
        return check_document(Path(args.kickoff).expanduser(), args.dump_doc)
    if not args.model:
        ap.error("give a model name (or use --check-doc)")
    wanted = [t.strip() for t in args.tests.split(",") if t.strip()]
    unknown = [t for t in wanted if t not in TESTS]
    if unknown:
        ap.error(f"unknown test(s): {', '.join(unknown)}; known: {', '.join(TESTS)}")

    client = Client(args.url, args.auth, args.model, args.timeout)
    try:
        code, _ = client.get("/health/liveliness", 10)
        _, body = client.get("/v1/models")
        listed = [m["id"] for m in json.loads(body)["data"]]
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL proxy not reachable at {args.url}: {type(exc).__name__}. Start it with: bash ops/proxy/start.sh", file=sys.stderr)
        return 1
    if args.model not in listed:
        print(f"FAIL the proxy does not list {args.model!r}. It lists: {', '.join(listed)}", file=sys.stderr)
        return 1

    print(f"Gauntlet for {args.model} through {args.url} (tests: {', '.join(wanted)})")
    started = datetime.now(timezone.utc)
    outcomes = {}
    for name in wanted:
        print(f"...  {name} running", flush=True)
        outcome = run_test(client, name, TESTS[name])
        outcomes[name] = outcome
        print(outcome.line(args.model), flush=True)

    scores = " ".join(f"{n}={o.score}" for n, o in outcomes.items())
    tainted = [n for n, o in outcomes.items() if o.foreign(args.model)]
    print(f"Scores for {args.model}: {scores}" + (f"   (tainted: {', '.join(tainted)})" if tainted else ""))
    print(f"{client.requests} requests sent.")

    out_dir = Path(args.out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = started.strftime("%Y%m%dT%H%M%SZ")
    path = out_dir / f"{safe_name(args.model)}-{stamp}.json"
    result = {"script_version": SCRIPT_VERSION, "model": args.model, "proxy": args.url,
              "started_utc": started.isoformat(timespec="seconds"),
              "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "requests": client.requests,
              "scores": {n: o.score for n, o in outcomes.items()},
              "tainted": tainted,
              "tests": {n: o.as_dict(args.model) for n, o in outcomes.items()}}
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Result written to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
