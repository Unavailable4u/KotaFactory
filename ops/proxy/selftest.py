#!/usr/bin/env python3
"""End-to-end self-test of the proxy scripts against fake providers. No network, no real keys.

Needs the proxy venv (bash ops/proxy/install.sh). Runs the real gen_config.py, start.sh, status.sh,
stop.sh against a fake Google server and a fake Cloudflare server on 127.0.0.1, in a temporary folder.

Usage: python ops/proxy/selftest.py [--keep]
Takes about three minutes (the proxy starts twice).
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
PROMPT_MARKER = "PROMPT-MARKER-" + secrets.token_hex(4)

# ----------------------------------------------------------------------------- fake upstream

SEEN: list[dict] = []
SEEN_LOCK = threading.Lock()
RATE_LIMITED: set[str] = set()   # credential values that get HTTP 429
DISABLED_PREFIX = "disabled-for-fallback-test"


class Upstream(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _sse(self, chunks):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()
        for c in chunks:
            self.wfile.write(b"data: " + (c if isinstance(c, bytes) else json.dumps(c).encode()) + b"\n\n")
        self.wfile.flush()
        self.close_connection = True

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n) or b"{}"
        body = json.loads(raw)
        parsed = urllib.parse.urlparse(self.path)
        cred = (self.headers.get("x-goog-api-key")
                or urllib.parse.parse_qs(parsed.query).get("key", [""])[0]
                or self.headers.get("Authorization", "").replace("Bearer ", ""))
        gemini = "enerateContent" in parsed.path
        with SEEN_LOCK:
            SEEN.append({"kind": "gemini" if gemini else "cloudflare", "cred": cred, "path": parsed.path,
                         "model": body.get("model") or parsed.path})
        if cred.startswith(DISABLED_PREFIX):
            return self._send(401, {"error": {"message": "invalid credential", "code": 401}})
        if cred in RATE_LIMITED:
            return self._send(429, {"error": {"message": "quota exceeded", "code": 429, "status": "RESOURCE_EXHAUSTED"}})
        tool = b"get_time" in raw
        if gemini:
            part = {"functionCall": {"name": "get_time", "args": {}}} if tool else {"text": "ok"}
            cand = {"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}],
                    "usageMetadata": {"promptTokenCount": 11, "candidatesTokenCount": 2, "totalTokenCount": 13}}
            if "streamGenerateContent" in parsed.path:
                return self._sse([cand])
            return self._send(200, cand)
        usage = {"prompt_tokens": 9, "completion_tokens": 1, "total_tokens": 10}
        if body.get("stream"):
            base = {"id": "x", "object": "chat.completion.chunk", "created": 1, "model": body.get("model")}
            delta = ({"role": "assistant", "tool_calls": [{"index": 0, "id": "call_1", "type": "function",
                                                          "function": {"name": "get_time", "arguments": "{}"}}]}
                     if tool else {"role": "assistant", "content": "ok"})
            return self._sse([{**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                              {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls" if tool else "stop"}], "usage": usage},
                              b"[DONE]"])
        msg = ({"role": "assistant", "content": None, "tool_calls": [{"id": "call_1", "type": "function",
                                                                       "function": {"name": "get_time", "arguments": "{}"}}]}
               if tool else {"role": "assistant", "content": "ok"})
        self._send(200, {"id": "x", "object": "chat.completion", "created": 1, "model": body.get("model"),
                         "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if tool else "stop"}], "usage": usage})


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ----------------------------------------------------------------------------- helpers

class Check:
    def __init__(self):
        self.failed = 0

    def __call__(self, ok: bool, what: str, detail: str = ""):
        print(("  PASS " if ok else "  FAIL ") + what + (f"  [{detail}]" if detail and not ok else ""))
        if not ok:
            self.failed += 1


def run(cmd, env, timeout=300):
    return subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout)


def chat(port, model, content="hello", timeout=120):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions", method="POST",
        data=json.dumps({"model": model, "max_tokens": 8, "messages": [{"role": "user", "content": content}]}).encode(),
        headers={"Authorization": "Bearer local-seat-key", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="keep the temporary folder")
    ap.add_argument("--venv", default=str(Path(os.environ.get("KOTA_HOME", str(Path.home() / "kota"))) / ".venv-proxy"))
    args = ap.parse_args()
    venv = Path(args.venv)
    if not (venv / "bin" / "litellm").is_file():
        print(f"The proxy venv is missing at {venv}. Run: bash ops/proxy/install.sh")
        return 2

    check = Check()
    tmp = Path(tempfile.mkdtemp(prefix="kota-proxy-selftest-"))
    secrets_dir, runs, home = tmp / "secrets", tmp / "runs", venv.parent
    secrets_dir.mkdir(mode=0o700)
    up_port = free_port()
    proxy_port = free_port()
    srv = ThreadingHTTPServer(("127.0.0.1", up_port), Upstream)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    # fake vault: three Gemini projects, two Cloudflare accounts. Values are random and obviously fake.
    gem_names = ["GEMINI_API_KEY_1", "GEMINI_API_KEY_3", "GEMINI_API_KEY_4"]
    cf_pairs = [("CLOUDFLARE_ACCOUNT_ID_1", "CLOUDFLARE_API_KEY_1"), ("CLOUDFLARE_ACCOUNT_ID_2", "CLOUDFLARE_API_KEY_2")]
    values = {n: "fakegem-" + secrets.token_hex(10) for n in gem_names}
    for acct, tok in cf_pairs:
        values[acct] = secrets.token_hex(16)
        values[tok] = "fakecf-" + secrets.token_hex(10)
    kf = secrets_dir / "keys.env"
    kf.write_text("".join(f"{n}={v}\n" for n, v in values.items()), encoding="utf-8")
    os.chmod(kf, 0o600)

    def ping(group, model, keyname):
        return {"group": group, "stage": "ping", "model": model, "key": keyname, "cls": "ok"}

    cf_model, gem_alias = "@cf/openai/gpt-oss-120b", "gemini-flash-lite-latest"
    report = {
        "meta": {}, "pools": {},
        "summaries": {
            "cloudflare": [{"model": cf_model, "keys_alive": 2, "max_accepted": 22800, "tool_ok": True},
                           {"model": "@cf/meta/llama-3.3-70b-instruct-fp8-fast", "keys_alive": 2, "max_accepted": 9100, "tool_ok": True}],
            "gemini": [{"model": gem_alias, "keys_alive": 3, "max_accepted": 22700, "tool_ok": True}],
            "groq": [{"model": "openai/gpt-oss-120b", "keys_alive": 0, "max_accepted": 5000, "tool_ok": True}],
        },
        "records": {
            "cloudflare": [ping("cloudflare", cf_model, t) for _, t in cf_pairs],
            "gemini": [ping("gemini", gem_alias, n) for n in gem_names],
            "groq": [],
        },
    }
    (secrets_dir / "key-report.json").write_text(json.dumps(report), encoding="utf-8")

    env = dict(os.environ)
    env.update({"KOTA_HOME": str(home), "KOTA_RUNS": str(runs), "KOTA_SECRETS": str(secrets_dir),
                "RUN_LABEL": "selftest", "KOTA_PROXY_PORT": str(proxy_port)})
    started = False

    def stop():
        run(["bash", str(HERE / "stop.sh")], env, 60)

    try:
        print("1. config generator")
        out = run([sys.executable, str(HERE / "gen_config.py"),
                   "--test-base", f"gemini=http://127.0.0.1:{up_port}/v1beta",
                   "--test-base", f"cloudflare=http://127.0.0.1:{up_port}/client/v4/accounts/{{value}}/ai/v1"], env)
        check(out.returncode == 0, "gen_config.py exits 0", out.stderr[-300:])
        cfg = (secrets_dir / "litellm.config.yaml").read_text(encoding="utf-8")
        all_out = out.stdout + out.stderr + cfg + (secrets_dir / "litellm.index.json").read_text() + (secrets_dir / "litellm.derived.json").read_text()
        check(not any(v in all_out for v in values.values()), "no key value or account id in the config, sidecars or output")
        check(all(f"os.environ/{n}" in cfg for n in gem_names), "keys are referenced by variable name")
        check("local-seat-key" in cfg and "sk-" not in cfg, "master key is the placeholder, no sk- literal")
        for m in (cf_model, "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"):
            check(f'"{m}"' in cfg, f"exposes {m}")
        check("llama-3.3-70b" not in cfg, "small-request models left out by default")
        check(oct((secrets_dir / "litellm.config.yaml").stat().st_mode & 0o777) == "0o600", "config file mode 600")

        print("2. start.sh refuses a readable key file")
        os.chmod(kf, 0o644)
        out = run(["bash", str(HERE / "start.sh")], env)
        check(out.returncode != 0 and "chmod" in out.stderr, "refuses to start", out.stderr[-200:])
        os.chmod(kf, 0o600)

        print("3. start with all providers")
        out = run(["bash", str(HERE / "start.sh")], env, 200)
        started = out.returncode == 0
        check(started, "start.sh reports the proxy is listening", out.stderr[-400:] + out.stdout[-200:])
        if not started:
            return 1
        req = urllib.request.Request(f"http://127.0.0.1:{proxy_port}/v1/models", headers={"Authorization": "Bearer local-seat-key"})
        names = sorted(m["id"] for m in json.load(urllib.request.urlopen(req))["data"])
        check(names == sorted([cf_model, "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]), "/v1/models lists the model names", str(names))
        req = urllib.request.Request(f"http://127.0.0.1:{proxy_port}/v1/models", headers={"Authorization": "Bearer wrong"})
        try:
            urllib.request.urlopen(req)
            check(False, "a wrong key is refused")
        except urllib.error.HTTPError as e:
            check(e.code in (401, 403), "a wrong key is refused", str(e.code))

        print("4. status.sh")
        out = run(["bash", str(HERE / "status.sh")], env, 300)
        check(out.returncode == 0 and out.stdout.count("\nOK ") >= 3 and "FAIL" not in out.stdout, "OK for every model", out.stdout[-500:])

        print("5. load spreads over keys, rate-limited key is cooled down")
        with SEEN_LOCK:
            SEEN.clear()
        RATE_LIMITED.add(values["GEMINI_API_KEY_3"])
        codes = [chat(proxy_port, "gemini-3.5-flash-lite", PROMPT_MARKER)[0] for _ in range(18)]
        check(all(c == 200 for c in codes), "18 requests all answered although one project returns 429", str(codes))
        with SEEN_LOCK:
            creds = [s["cred"] for s in SEEN if s["kind"] == "gemini"]
        used = {c for c in creds if c in values.values()}
        hits_limited = sum(1 for c in creds if c == values["GEMINI_API_KEY_3"])
        check(len(used) >= 2, "requests spread over more than one project", f"{len(used)} used")
        check(hits_limited <= 4, "the rate-limited project is cooled down, not hammered", f"{hits_limited} hits")
        if os.environ.get("KOTA_SELFTEST_DEBUG"):
            names_of = {v: k for k, v in values.items()}
            print("   sequence:", [names_of.get(c, "?")[-1] for c in creds])
        RATE_LIMITED.clear()

        print("5b. per-project request limit is respected (14 a minute each)")
        with SEEN_LOCK:
            SEEN.clear()
        codes = [chat(proxy_port, "gemini-3.5-flash-lite")[0] for _ in range(60)]
        with SEEN_LOCK:
            per = {}
            for s_ in SEEN:
                if s_["kind"] == "gemini":
                    per[(s_["cred"], s_["model"])] = per.get((s_["cred"], s_["model"]), 0) + 1
        check(all(c == 200 for c in codes), "60 requests in a burst are all answered (overflow goes to the fallbacks)", str(sorted(set(codes))))
        check(max(per.values(), default=0) <= 14, "no project is sent more than 14 requests of one model in the minute", str(sorted(per.values())))

        print("5c. streaming and tool calls pass through (what a coding agent sends)")
        tools = [{"type": "function", "function": {"name": "get_time", "description": "time", "parameters": {"type": "object", "properties": {}}}}]
        for model in ("gemini-3.5-flash-lite", cf_model):
            req = urllib.request.Request(
                f"http://127.0.0.1:{proxy_port}/v1/chat/completions", method="POST",
                data=json.dumps({"model": model, "stream": True, "max_tokens": 8, "tools": tools,
                                 "messages": [{"role": "user", "content": "what time is it"}]}).encode(),
                headers={"Authorization": "Bearer local-seat-key", "Content-Type": "application/json"})
            text = urllib.request.urlopen(req, timeout=60).read().decode()
            check("data: [DONE]" in text and "get_time" in text, f"streamed tool call arrives: {model}", text[:200])
            status, body = chat(proxy_port, model)
            check(status == 200 and body["choices"][0]["message"].get("content") is not None, f"plain answer: {model}")

        print("6. usage log")
        time.sleep(2)
        logf = runs / "selftest" / "proxy-usage.jsonl"
        rows = [json.loads(line) for line in logf.read_text().splitlines()] if logf.is_file() else []
        check(len(rows) >= 18, "usage log has a line per attempt", str(len(rows)))
        good = [r for r in rows if r.get("status") == "ok" and r.get("model") == "gemini-3.5-flash-lite"]
        check(bool(good) and all(r.get("prompt_tokens") == 11 and r.get("completion_tokens") == 2 and r.get("deployment", "").startswith("gemini-")
                                 and r.get("latency_ms") is not None and r.get("ts") and r.get("finish") for r in good),
              "ok lines carry model, deployment, token counts, latency, time, finish reason")
        check(any(r.get("status") == "error" and r.get("http") == 429 for r in rows), "the 429 attempts are logged as errors")
        blob = logf.read_text()
        check(PROMPT_MARKER not in blob and not any(v in blob for v in values.values()), "usage log holds no prompt text and no key value")
        check(oct(logf.stat().st_mode & 0o777) == "0o600", "usage log mode 600")
        rep = run([sys.executable, str(HERE / "usage_report.py")], env)
        check(rep.returncode == 0 and "gemini-3.5-flash-lite" in rep.stdout, "usage_report.py summarises it", rep.stdout[-200:] + rep.stderr[-200:])

        print("7. stop and restart with Cloudflare disabled (fallback test)")
        out = run(["bash", str(HERE / "stop.sh")], env, 60)
        check(out.returncode == 0 and "stopped" in out.stdout.lower(), "stop.sh stops it", out.stdout + out.stderr)
        started = False
        with SEEN_LOCK:
            SEEN.clear()
        out = run(["bash", str(HERE / "start.sh"), "--disable", "cloudflare"], env, 200)
        started = out.returncode == 0
        check(started, "start.sh --disable cloudflare", out.stderr[-300:])
        if started:
            status, body = chat(proxy_port, cf_model, PROMPT_MARKER)
            check(status == 200 and body.get("choices"), "a request for the Cloudflare model is still answered", str(status))
            with SEEN_LOCK:
                kinds = [s["kind"] for s in SEEN]
            check("cloudflare" in kinds and "gemini" in kinds, "Cloudflare was tried and failed, Gemini answered", str(kinds))
            out = run(["bash", str(HERE / "status.sh")], env, 300)
            check(out.returncode == 0 and "ANSWERED BY FALLBACK" in out.stdout, "status.sh marks the fallback", out.stdout[-400:])
            time.sleep(2)
            rows = [json.loads(line) for line in logf.read_text().splitlines()]
            check(any(r["model"] == cf_model and r["status"] == "error" for r in rows)
                  and any(r["model"].startswith("gemini") and r["status"] == "ok" for r in rows[-8:]), "log shows the failed attempt, then the answer from another model")

        print("8. proxy log is redacted and quiet")
        plog = (runs / "proxy" / "proxy.log").read_text(errors="replace")
        check(not any(v in plog for v in values.values()) and PROMPT_MARKER not in plog, "proxy.log holds no key value, account id or prompt text")
        check(oct((runs / "proxy" / "proxy.log").stat().st_mode & 0o777) == "0o600", "proxy.log mode 600")
    finally:
        if started:
            stop()
        srv.shutdown()
        if not args.keep:
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            print(f"kept {tmp}")
    print("\nALL PASSED" if check.failed == 0 else f"\n{check.failed} CHECK(S) FAILED")
    return 1 if check.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
