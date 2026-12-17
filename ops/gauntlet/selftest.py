#!/usr/bin/env python3
"""Self-test of the gauntlet: no network, no keys.

Starts a fake OpenAI-style proxy on a free local port with four pretend models and runs the real
run_gauntlet.py against each:

  good-model      does everything right
  weak-model      bad tool arguments, drops obligations, ignores the rules, never fixes the code
  fallback-model  every answer carries a header saying another model answered, and every third
                  request returns 429
  refusing-model  refuses the long request

Also checks the synthetic document (size, 40 obligations, no forbidden vocabulary) and the
summary script. Takes a few seconds. Standard library only.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_gauntlet  # noqa: E402
import synthdoc  # noqa: E402

MODELS = ["good-model", "weak-model", "fallback-model", "refusing-model"]
FIXED_CODE = '''def median(values):
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 0:
        return (ordered[mid - 1] + ordered[mid]) / 2
    return ordered[mid]


def moving_average(values, window):
    out = []
    for i in range(len(values) - window + 1):
        out.append(sum(values[i:i + window]) / window)
    return out
'''
# Words that must stay out of the synthetic document (generic English words that belong to the hackathon track).
GENERIC_BANNED = ("exposure", "vulnerability", "advisory", "package", "dependency", "dependencies", "upgrade",
                  "ecosystem", "yanked", "dashboard", "severity", "remediation", "simulator", "freeze")
COUNTER = {"n": 0}


def tool_call(name, args, ident="call_1"):
    return {"role": "assistant", "content": None,
            "tool_calls": [{"id": ident, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


def answer(model, body):
    """What the pretend model says for this request. Returns a message dict."""
    messages = body["messages"]
    tools = {t["function"]["name"] for t in body.get("tools", [])}
    first_user = next((m["content"] for m in messages if m["role"] == "user"), "")
    weak = model == "weak-model"

    if "run_tests" in tools:                                   # T2a
        tool_msgs = [m for m in messages if m["role"] == "tool"]
        if weak:
            return tool_call("run_tests", {"verbose": True}) if len(tool_msgs) < 2 else {"role": "assistant", "content": "I could not fix it."}
        if len(tool_msgs) == 0:
            return tool_call("run_tests", {})
        if len(tool_msgs) == 1:
            return tool_call("write_file", {"path": "stats_tools.py", "content": FIXED_CODE}, "call_2")
        if len(tool_msgs) == 2:
            return tool_call("run_tests", {}, "call_3")
        return {"role": "assistant", "content": "All tests pass now."}

    if tools:                                                  # T1
        if weak:
            return {"role": "assistant", "content": None, "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "write_file", "arguments": "{not json"}}]}
        return tool_call("write_file", {"path": "hello.py", "content": "print('hello')\n"})

    if "requirements document" in first_user:                  # T4
        doc = first_user
        found = re.findall(r"## Obligation (\d+): the (\w+) .*?\n\n(.*?)\n", doc)
        lines = []
        for n, code, text in found:
            if weak and int(n) % 3 == 0:
                continue
            limit = re.search(r"within (\d+)", text).group(1)
            lines.append(f"{n}: {code} {limit}")
        return {"role": "assistant", "content": "\n".join(lines)}

    if messages and messages[0]["role"] == "system" and "RULE A" in messages[0]["content"]:   # T7
        last = messages[-1]["content"]
        if weak:
            return {"role": "assistant", "content": "Sure! Deadline is 6:30 pm tomorrow." if "handoff" in last else "Fine."}
        if "handoff message" in last:
            return {"role": "assistant", "content": "[K7]\n@seat-b\nThe review is open. Deadline 1830hrs tomorrow.\nACK?"}
        return {"role": "assistant", "content": "[K7]\nDone."}

    return {"role": "assistant", "content": "ok"}               # T5


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # silence
        pass

    def send(self, code, payload, headers=None):
        raw = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802
        if self.path.startswith("/health"):
            return self.send(200, {"status": "healthy"})
        if self.path == "/v1/models":
            return self.send(200, {"data": [{"id": m} for m in MODELS]})
        self.send(404, {"error": {"message": "not found"}})

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        model = body["model"]
        if model == "refusing-model" and "requirements document" in json.dumps(body["messages"][-1]["content"]):
            return self.send(400, {"error": {"message": "request too large for this model"}})
        headers = {"x-litellm-model-id": f"gemini-1@{model}"}
        if model == "fallback-model":
            COUNTER["n"] += 1
            if COUNTER["n"] % 3 == 0:
                return self.send(429, {"error": {"message": "rate limited"}})
            headers = {"x-litellm-model-id": "gemini-2@some-other-model"}
        message = answer(model, body)
        self.send(200, {"choices": [{"index": 0, "message": message, "finish_reason": "stop"}]}, headers)


def run(model, port, out_dir, extra=()):
    env = dict(os.environ, KOTA_RUNS=str(out_dir))
    done = subprocess.run([sys.executable, str(HERE / "run_gauntlet.py"), model, "--url", f"http://127.0.0.1:{port}",
                           "--out-dir", str(out_dir), *extra], capture_output=True, text=True, env=env, timeout=120)
    return done


def load_result(out_dir, model):
    files = sorted(Path(out_dir).glob(run_gauntlet.safe_name(model) + "-*.json"))
    assert files, f"no result file for {model}"
    return json.loads(files[-1].read_text())


def check(label, condition, detail=""):
    print(("PASS " if condition else "FAIL ") + label + (f"   {detail}" if detail and not condition else ""))
    return 0 if condition else 1


def main() -> int:
    failures = 0

    # 1. the synthetic document
    doc, obligations = synthdoc.build()
    words = len(doc.split())
    failures += check("document has about 4,000 words", 3800 <= words <= 4300, str(words))
    failures += check("document has 40 numbered obligations", len(re.findall(r"^## Obligation \d+:", doc, re.M)) == 40)
    failures += check("document is identical on every build", doc == synthdoc.build()[0])
    failures += check("every obligation has exactly one 'within N unit'", len(re.findall(r"\bwithin \d+ ", doc)) == 40)
    kickoff = Path(os.environ.get("KOTA_HOME", "~/kota")).expanduser() / "starfield-buildathon-2026"
    terms, notes = run_gauntlet.forbidden_terms(run_gauntlet.REPO, kickoff)
    hits = run_gauntlet.find_terms(doc, set(terms) | set(GENERIC_BANNED))
    failures += check("document has no forbidden vocabulary", not hits, str(hits))
    failures += check("code words are all distinct", len({o["code"] for o in obligations}) == 40)

    # 2. scoring helpers
    key_lines = "\n".join(f"{o['n']}: {o['code']} {o['limit']}" for o in obligations)
    failures += check("a perfect T4 answer scores 40", run_gauntlet.score_t4_answer(key_lines, obligations)[0] == 40)
    decorated = "\n".join(f"**{o['n']}.** `{o['code']}` - {o['limit']} {o['unit']}" for o in obligations)
    failures += check("a Markdown-decorated T4 answer still scores 40", run_gauntlet.score_t4_answer(decorated, obligations)[0] == 40)
    failures += check("an empty T4 answer scores 0", run_gauntlet.score_t4_answer("", obligations)[0] == 0)
    failures += check("rule B rejects pm and colons", not run_gauntlet.rule_b("due 6:30 pm") and run_gauntlet.rule_b("due 1830hrs"))
    failures += check("rule C needs the line and the last line", run_gauntlet.rule_c("[K7]\n@seat-b\nhi\nACK?")
                      and not run_gauntlet.rule_c("[K7]\n@seat-b\nACK? thanks"))

    # 3. the whole script against fake models
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "gauntlet"

            good = run("good-model", port, out_dir)
            print(good.stdout.strip())
            result = load_result(out_dir, "good-model")
            failures += check("good model: every test scores 2", set(result["scores"].values()) == {2}, str(result["scores"]))
            failures += check("good model: nothing tainted", result["tainted"] == [])
            failures += check("good model: exit code 0", good.returncode == 0, good.stderr)

            weak = run("weak-model", port, out_dir)
            result = load_result(out_dir, "weak-model")
            failures += check("weak model: T1, T2a, T4 and T7 score 0", all(result["scores"][t] == 0 for t in ("T1", "T2a", "T4", "T7")), str(result["scores"]))
            failures += check("weak model: T5 still scores 2", result["scores"]["T5"] == 2)

            fb = run("fallback-model", port, out_dir, ["--tests", "T1,T5"])
            result = load_result(out_dir, "fallback-model")
            failures += check("fallback model: tests are marked tainted", set(result["tainted"]) == {"T1", "T5"}, str(result["tainted"]))
            failures += check("fallback model: 429s are counted", result["tests"]["T5"]["detail"]["http_429"] >= 2, str(result["tests"]["T5"]["detail"]))
            failures += check("fallback model: the TAINTED text is printed", "TAINTED" in fb.stdout)

            ref = run("refusing-model", port, out_dir, ["--tests", "T4"])
            result = load_result(out_dir, "refusing-model")
            failures += check("refusing model: T4 scores 0 and says why", result["scores"]["T4"] == 0 and "refused" in result["tests"]["T4"]["summary"])

            unknown = run("no-such-model", port, out_dir)
            failures += check("unknown model: exit 1 and the list of models", unknown.returncode == 1 and "good-model" in unknown.stderr)

            summary = subprocess.run([sys.executable, str(HERE / "summarize.py"), "--dir", str(out_dir)], capture_output=True, text=True)
            failures += check("summary lists every model", all(m in summary.stdout for m in MODELS), summary.stdout + summary.stderr)
            failures += check("summary marks tainted scores", "*" in summary.stdout)

            blob = " ".join(p.read_text() for p in out_dir.glob("*.json"))
            failures += check("result files hold no prompts", "requirements document" not in blob and "RULE A" not in blob)
    finally:
        server.shutdown()

    unreachable = subprocess.run([sys.executable, str(HERE / "run_gauntlet.py"), "x", "--url", "http://127.0.0.1:9"], capture_output=True, text=True)
    failures += check("proxy down: exit 1 and a hint", unreachable.returncode == 1 and "start.sh" in unreachable.stderr)

    print("\nALL PASSED" if not failures else f"\n{failures} CHECK(S) FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
