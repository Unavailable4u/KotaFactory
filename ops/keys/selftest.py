#!/usr/bin/env python3
"""Self-test for test_keys.py. Starts a fake provider on 127.0.0.1 and runs the real tester against it.

No network, no real keys: the "keys" are made-up strings whose text tells the fake server how to behave.
Run:  python3 ops/keys/selftest.py
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_keys  # noqa: E402

ACCT_A = "a" * 8 + "0123456789abcdef" + "b" * 8  # 32 hex-looking characters
ACCT_B = "c" * 8 + "fedcba9876543210" + "d" * 8

STATE = {"hits": 0, "calls": {}, "orgs": {}}
LOCK = threading.Lock()


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silence
        pass

    def reply(self, status, body, headers=None):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):  # noqa: N802
        n = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(n) or b"{}")
        bearer = self.headers.get("Authorization", "").replace("Bearer ", "")
        model = payload.get("model", "")
        provider = self.path.strip("/").split("/")[0]
        with LOCK:
            STATE["hits"] += 1
            STATE["calls"][bearer] = STATE["calls"].get(bearer, 0) + 1
            count = STATE["calls"][bearer]
        text = " ".join(m["content"] for m in payload.get("messages", []) if isinstance(m.get("content"), str))
        est_tokens = len(text) // 4

        if "dead" in bearer:
            return self.reply(401, {"error": {"message": "Invalid API key " + bearer}})
        if "blocked" in bearer:
            return self.reply(403, {"error": {"message": "Inference is blocked on this account"}})
        if "noquota" in bearer and "lite" not in model:
            return self.reply(429, {"error": {"message": "You exceeded your current quota. Quota exceeded for metric "
                                              "generate_content_free_tier_requests, limit: 0",
                                              "details": [{"quota_limit_value": "0"}]}})
        if "server500" in bearer:
            return self.reply(500, {"error": {"message": "internal error"}})
        if "flaky" in bearer and count == 1:
            return self.reply(503, {"error": {"message": "overloaded"}})
        if "limited" in bearer and count <= 1:
            return self.reply(429, {"error": {"message": "Rate limit reached on tokens per minute (TPM)"}},
                              {"Retry-After": "1"})
        if provider == "groq" and "qwen3.8" in model:
            return self.reply(404, {"error": {"message": "The model `" + model + "` does not exist"}})
        if provider == "groq" and est_tokens > 8000:
            return self.reply(413, {"error": {"message": f"Request too large for model `{model}` in organization "
                                              f"org_01abcdefghjkmnpqrstvwxyz service tier on_demand on tokens per minute (TPM): "
                                              f"Limit 8000, Requested {est_tokens}, please reduce your message size"}})
        if provider == "cloudflare" and est_tokens > 24000:
            return self.reply(400, {"errors": [{"message": "This model's maximum context length is 24000 tokens"}]})

        headers = {}
        if provider == "groq":
            org = "A" if "orgA" in bearer else "B"
            with LOCK:
                STATE["orgs"][org] = STATE["orgs"].get(org, 1000) - 1
                rem = STATE["orgs"][org]
            headers = {"x-ratelimit-limit-requests": "1000", "x-ratelimit-remaining-requests": str(rem),
                       "x-ratelimit-limit-tokens": "8000"}
        if payload.get("tools") and not model.endswith("-20b"):
            msg = {"role": "assistant", "content": None, "tool_calls": [
                {"id": "c1", "type": "function",
                 "function": {"name": "get_weather", "arguments": json.dumps({"location": "Dhaka"})}}]}
        else:
            msg = {"role": "assistant", "content": "ok"}
        return self.reply(200, {"choices": [{"message": msg}], "usage": {"prompt_tokens": est_tokens}}, headers)


def kv(name: str, value: str) -> str:
    return name + "=" + value + "\n"


def check(cond: bool, what: str, failures: list) -> None:
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond:
        failures.append(what)


def main() -> int:
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    os.environ["KOTA_PROBE_BASE_GROQ"] = base + "/groq"
    os.environ["KOTA_PROBE_BASE_GEMINI"] = base + "/gemini"
    os.environ["KOTA_PROBE_BASE_OPENROUTER"] = base + "/openrouter"
    os.environ["KOTA_PROBE_BASE_CLOUDFLARE"] = base + "/cloudflare/{account_id}"

    secrets = {
        "GROQ_API_KEY": "fakegroq-orgA-1",
        "GROQ_API_KEY_6": "fakegroq-orgA-2",
        "GROQ_API_KEY_7": "fakegroq-orgB-1",
        "GROQ_API_KEY_8": "fakegroq-orgB-dead",
        "GROQ_API_KEY_9": "fakegroq-orgB-flaky",
        "GROQ_API_KEY_10": "fakegroq-orgB-limited",
        "CLOUDFLARE_ACCOUNT_ID_1": ACCT_A, "CLOUDFLARE_API_KEY_1": "fakecf-one",
        "CLOUDFLARE_ACCOUNT_ID_2": ACCT_B, "CLOUDFLARE_API_KEY_2": "fakecf-two",
        "GEMINI_API_KEY_1": "fakegem-ok-1",
        "GEMINI_API_KEY_3": "fakegem-server500",
        "GEMINI_API_KEY_4": "fakegem-dead-4",
        "GEMINI_API_KEY_2": "fakegem-noquota-2",
        "GEMINI_API_KEY_5": "fakegem-ok-5",
        "OPENROUTER_API_KEY_4": "fakeor-blocked",
    }
    failures: list = []
    with tempfile.TemporaryDirectory() as tmp:
        tmpd = Path(tmp)
        keys = tmpd / "keys.env"
        keys.write_text("".join(kv(k, v) for k, v in secrets.items()))
        os.chmod(keys, 0o600)
        out_json, out_md = tmpd / "r.json", tmpd / "r.md"
        common = ["--keys-file", str(keys), "--out-json", str(out_json), "--out-md", str(out_md),
                  "--delay", "0", "--retries", "1", "--timeout", "10"]

        print("dry run sends nothing")
        before = STATE["hits"]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = test_keys.main(common + ["--dry-run"])
        check(rc == 0 and STATE["hits"] == before and "Dry run" in buf.getvalue(), "dry run: no requests sent", failures)

        print("full run against the fake provider")
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            rc = test_keys.main(common)
        stdout = buf.getvalue()
        check(rc == 0, "full run exits 0 even though keys fail (401, 403, 500)", failures)
        data = json.loads(out_json.read_text())
        md = out_md.read_text()
        recs = [r for g in data["records"].values() for r in g]

        def cls(group, model, key, stage="ping"):
            hit = [r for r in recs if r["group"] == group and r["model"] == model and r["key"] == key and r["stage"] == stage]
            return hit[0]["cls"] if hit else None

        m120 = "openai/gpt-oss-120b"
        check(cls("groq", m120, "GROQ_API_KEY") == "ok", "groq live key is ok", failures)
        check(cls("groq", m120, "GROQ_API_KEY_8") == "auth", "groq dead key is auth", failures)
        check(cls("groq", m120, "GROQ_API_KEY_9") == "ok", "5xx once, then retried to ok", failures)
        check(cls("groq", m120, "GROQ_API_KEY_10") == "ok", "429 per minute: waited then ok", failures)
        waited = [r for r in recs if r["key"] == "GROQ_API_KEY_10" and r["waited_s"] > 0]
        check(bool(waited), "the wait is recorded", failures)
        check(cls("gemini", "gemini-flash-latest", "GEMINI_API_KEY_3") == "server", "persistent 500 is class server, no crash", failures)
        check(cls("openrouter", "openai/gpt-oss-120b:free", "OPENROUTER_API_KEY_4") == "blocked", "403 inference blocked is class blocked", failures)
        qwen = [r for r in recs if r["model"] == "qwen/qwen3.8-27b" and r["stage"] == "ping"]
        check(len(qwen) == 1 and qwen[0]["cls"] == "model_missing", "missing model: one request, other keys skipped", failures)

        sizes = {r["target_tokens"]: r["cls"] for r in recs
                 if r["group"] == "groq" and r["model"] == m120 and r["stage"] == "size"}
        check(sizes.get(2000) == "ok" and sizes.get(6000) == "ok" and sizes.get(12000) == "too_large" and 30000 not in sizes,
              "groq size ladder: 2k ok, 6k ok, 12k too_large, stops there", failures)
        too = [r for r in recs if r["group"] == "groq" and r["stage"] == "size" and r["cls"] == "too_large"]
        check(bool(too) and too[0]["limits"].get("msg_tpm_limit") == 8000, "per-minute token limit read from the error text", failures)
        tools120 = [r for r in recs if r["stage"] == "tools" and r["model"] == m120 and r["group"] == "groq"]
        tools20 = [r for r in recs if r["stage"] == "tools" and r["model"] == "openai/gpt-oss-20b"]
        check(tools120 and tools120[0]["tool_ok"] is True, "tool call detected", failures)
        check(tools20 and tools20[0]["tool_ok"] is False, "missing tool call reported as no, not as an error", failures)

        pools = data["pools"]["groq"][m120]
        check(pools is not None and len(pools) == 2, f"groq pools estimated from headers: 2 (got {None if pools is None else len(pools)})", failures)
        cfp = data["pools"]["cloudflare"]["@cf/openai/gpt-oss-120b"]
        check(len(cfp) == 2, "cloudflare: two accounts, two pools", failures)
        cfsz = {r["target_tokens"]: r["cls"] for r in recs if r["group"] == "cloudflare" and r["stage"] == "size"
                and r["model"] == "@cf/openai/gpt-oss-120b"}
        check(cfsz.get(12000) == "ok" and cfsz.get(30000) == "too_large", "cloudflare context limit found between 12k and 30k", failures)
        gsz = [r for r in recs if r["group"] == "gemini" and r["stage"] == "size" and r["cls"] == "ok"]
        check(any(r["target_tokens"] == 30000 for r in gsz), "gemini accepts 30k in the fake", failures)

        rt = {(r["key"], r["model"]): r["cls"] for r in recs if r["stage"] == "retest"}
        check(rt.get(("GEMINI_API_KEY_2", "gemini-flash-latest")) == "no_quota", "retest: zero quota recognised", failures)
        check(rt.get(("GEMINI_API_KEY_2", "gemini-flash-lite-latest")) == "ok", "retest: other model works", failures)
        check("Gemini retest" in md and "Capacity table" in md, "report has capacity table and retest table", failures)

        blob = "\n".join([stdout, err.getvalue(), md, out_json.read_text()])
        leaked = [v for v in secrets.values() if v in blob]
        check(not leaked, "no key value and no account id in stdout, stderr, report or JSON", failures)
        check("Bearer " not in md, "no Authorization text in the report", failures)
        check("org_01abcdefghjkmnpqrstvwxyz" not in md and "org_[redacted]" in md,
              "organisation id from an error message is redacted", failures)
        check(oct(out_json.stat().st_mode & 0o777) == "0o600", "JSON written with mode 600", failures)
        check("Invalid API key" in md, "error text is kept in the report (key inside it removed)", failures)

        print("quick run")
        out_md2 = tmpd / "quick.md"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc = test_keys.main(["--keys-file", str(keys), "--out-json", str(tmpd / "q.json"),
                                 "--out-md", str(out_md2), "--delay", "0", "--retries", "1", "--quick"])
        q = json.loads((tmpd / "q.json").read_text())
        stages = {r["stage"] for g in q["records"].values() for r in g}
        check(rc == 0 and not out_md2.exists() and stages <= {"ping", "tools"}, "quick: ping and tool call only, no report file", failures)

        print("missing vault")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc = test_keys.main(["--keys-file", str(tmpd / "nope.env")])
        check(rc == 2, "missing vault file exits 2 with a message", failures)

    print("\n" + ("ALL PASSED" if not failures else f"{len(failures)} FAILED"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
