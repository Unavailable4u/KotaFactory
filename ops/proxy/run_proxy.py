#!/usr/bin/env python3
"""Run the LiteLLM proxy in the foreground with the keys in its environment only.

start.sh runs this in the background; read docs/platform/proxy.md first.

What it does
- refuses to run if the key file is readable by group or others
- loads $KOTA_SECRETS/keys.env into the child's environment (nobody else's)
- builds the derived variables named in litellm.derived.json (Cloudflare base URLs)
- checks that every variable the config refers to exists, and names the missing ones
- starts the pinned LiteLLM from $KOTA_HOME/.venv-proxy
- copies the proxy's output to $KOTA_RUNS/proxy/proxy.log with every secret value replaced
- writes its own process id to $KOTA_RUNS/proxy/proxy.pid and removes it on exit

Standard library only. Never prints a key value or an account id.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
DISABLED_VALUE = "disabled-for-fallback-test"


def load_env(path: Path) -> dict:
    out = {}
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for raw in fh:
            line = raw.rstrip("\r\n").strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            out[name.strip()] = value.strip().strip("'\"")
    return out


class Redactor:
    PATTERNS = [
        (re.compile(r"AIza[0-9A-Za-z_\-]{30,}"), "[redacted]"),
        (re.compile(r"gsk_[0-9A-Za-z]{20,}"), "[redacted]"),
        (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{12,}"), r"\1[redacted]"),
        (re.compile(r"org_[0-9A-Za-z]{8,}"), "org_[redacted]"),
        (re.compile(r"/accounts/[0-9a-f]{32}"), "/accounts/[redacted]"),
    ]

    def __init__(self, values):
        self.values = [v for _, v in sorted(((-len(v), v) for v in set(values) if len(v) >= 8))]

    def __call__(self, text: str) -> str:
        for v in self.values:
            if v in text:
                text = text.replace(v, "[redacted]")
        for pat, rep in self.PATTERNS:
            text = pat.sub(rep, text)
        return text


def main(argv=None) -> int:
    home = Path.home()
    kota_home = Path(os.environ.get("KOTA_HOME", str(home / "kota")))
    runs = Path(os.environ.get("KOTA_RUNS", str(home / "kota-runs")))
    secrets = Path(os.environ.get("KOTA_SECRETS", str(home / "kota-secrets")))
    ap = argparse.ArgumentParser(description="Run the LiteLLM proxy with keys in its environment only.")
    ap.add_argument("--config", default=str(secrets / "litellm.config.yaml"))
    ap.add_argument("--keys", default=str(secrets / "keys.env"))
    ap.add_argument("--venv", default=str(kota_home / ".venv-proxy"))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=4000)
    ap.add_argument("--run-label", default=os.environ.get("RUN_LABEL", "dev"))
    ap.add_argument("--state-dir", default=str(runs / "proxy"))
    ap.add_argument("--disable", default="",
                    help="comma list of providers (cloudflare, gemini, groq) whose keys are replaced by an invalid value, to test the fallback")
    args = ap.parse_args(argv)
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print("error: the proxy must bind to the loopback address only.", file=sys.stderr)
        return 2

    keys_path, cfg_path = Path(args.keys), Path(args.config)
    for p, hint in ((keys_path, "run ops/keys/extract-from-minime.sh"), (cfg_path, "run python ops/proxy/gen_config.py")):
        if not p.is_file():
            print(f"error: {p} not found; {hint}.", file=sys.stderr)
            return 2
    if keys_path.stat().st_mode & 0o077:
        print(f"error: {keys_path} is readable by group or others. Run: chmod 600 {keys_path}", file=sys.stderr)
        return 2
    litellm_bin = Path(args.venv) / "bin" / "litellm"
    if not litellm_bin.is_file():
        print(f"error: {litellm_bin} not found; run bash ops/proxy/install.sh", file=sys.stderr)
        return 2

    secret_env = load_env(keys_path)
    derived_path = cfg_path.with_name("litellm.derived.json")
    derived = json.loads(derived_path.read_text(encoding="utf-8")) if derived_path.is_file() else {}
    index_path = cfg_path.with_name("litellm.index.json")
    index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.is_file() else {}

    env_for_child = dict(secret_env)
    for name, rule in derived.items():
        src = secret_env.get(rule["from"])
        if src:
            env_for_child[name] = rule["template"].replace("{value}", src)

    disabled = [p.strip() for p in args.disable.split(",") if p.strip()]
    for prov in disabled:
        names = {d["key_name"] for d in index.values() if d["provider"] == prov}
        if not names:
            print(f"error: no deployments of provider '{prov}' in the config; nothing to disable.", file=sys.stderr)
            return 2
        for n in names:
            env_for_child[n] = DISABLED_VALUE
        print(f"Fallback test: the keys of {prov} ({len(names)} deployment key(s)) are replaced by an invalid value.")

    needed = sorted(set(re.findall(r"os\.environ/([A-Za-z0-9_]+)", cfg_path.read_text(encoding="utf-8"))))
    missing = [n for n in needed if not env_for_child.get(n)]
    if missing:
        print("error: the config refers to variables that are not in the key file: " + ", ".join(missing), file=sys.stderr)
        return 2

    state = Path(args.state_dir)
    state.mkdir(parents=True, exist_ok=True)
    usage_log = runs / args.run_label / "proxy-usage.jsonl"
    usage_log.parent.mkdir(parents=True, exist_ok=True)
    log_path, pid_path = state / "proxy.log", state / "proxy.pid"
    os.umask(0o077)

    child_env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "TZ") if k in os.environ}
    child_env.update(env_for_child)
    child_env.update({
        "PYTHONPATH": str(HERE),
        "PYTHONUNBUFFERED": "1",
        "KOTA_PROXY_USAGE_LOG": str(usage_log),
        "LITELLM_LOCAL_MODEL_COST_MAP": "True",
        "LITELLM_TELEMETRY": "False",
        "LITELLM_MODE": "PRODUCTION",
        "DO_NOT_TRACK": "1",
    })
    redact = Redactor(list(secret_env.values()))

    proc = subprocess.Popen(
        [str(litellm_bin), "--config", str(cfg_path), "--host", args.host, "--port", str(args.port)],
        env=child_env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, errors="replace", bufsize=1,
    )
    pid_path.write_text(str(os.getpid()) + "\n", encoding="utf-8")

    def pump():
        fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as log:
            for line in proc.stdout:  # type: ignore[union-attr]
                log.write(redact(line))
                log.flush()

    t = threading.Thread(target=pump, daemon=True)
    t.start()

    def stop(_sig, _frm):
        if proc.poll() is None:
            proc.terminate()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        code = proc.wait()
    finally:
        t.join(timeout=3)
        try:
            pid_path.unlink()
        except FileNotFoundError:
            pass
    return 0 if code in (0, -signal.SIGTERM) else code


if __name__ == "__main__":
    raise SystemExit(main())
