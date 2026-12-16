#!/usr/bin/env python3
"""Key tester: which free-tier keys can carry an agent? (patch P-A02)

Reads ~/kota-secrets/keys.env (names and values live there, never in the repository).
For every provider group it sends:
  1. a tiny chat completion per key and model        (is the key alive?)
  2. a size probe: prompts of about 2k, 6k, 12k, 30k tokens, stopping at the first failure
  3. a function-calling probe                       (does it return a valid tool call?)
  4. for Gemini: a retest of the names that had a zero quota, with other models
  5. optional --burst N: parallel requests, to tell shared limits from separate ones

It writes:
  ~/kota-secrets/key-report.json     full detail, stays outside the repository
  docs/status/key-report.md          redacted: key NAMES, results, capacity table

It never prints or stores a key value or an account id. Every message is passed through a
redactor first. Standard library only (Python 3.10 or newer).

Endpoints and model ids come from ops/keys/models.json. They were checked against provider
documentation on 2026-12-16 and change often: confirm them in each console.

Free-tier tokens are a daily budget. Every probe spends some of it. Use --dry-run to see the plan.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
DHAKA = dt.timezone(dt.timedelta(hours=6))
USER_AGENT = "kota-key-probe/1"
DEFAULT_SIZES = (2000, 6000, 12000, 30000)
PRINT_LOCK = threading.Lock()


# ---------------------------------------------------------------- redaction

class Redactor:
    """Removes every loaded secret value, and anything shaped like a credential, from text."""

    PATTERNS = [
        (re.compile(r"Bearer\s+[A-Za-z0-9._~+/=-]{6,}", re.I), "Bearer [redacted]"),
        (re.compile(r"\b(?:gsk|sk|pk|ghp|gho|ghs|hf|xox[a-z])[_-][A-Za-z0-9_-]{10,}"), "[redacted]"),
        (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}"), "[redacted]"),
        (re.compile(r"\bAQ\.[0-9A-Za-z_.-]{16,}"), "[redacted]"),
        (re.compile(r"\b[0-9a-f]{32}\b"), "[redacted-id]"),
        (re.compile(r"\borg_[0-9A-Za-z]{8,}"), "org_[redacted]"),
        (re.compile(r"(?i)\b(api[_-]?key|token|secret|password|authorization)(\"?\s*[:=]\s*\"?)[^\s\",}]{6,}"),
         r"\1\2[redacted]"),
    ]

    def __init__(self) -> None:
        self.values: set[str] = set()

    def add(self, value: str) -> None:
        if value and len(value) >= 6:
            self.values.add(value)

    def __call__(self, text, limit: int = 300, flatten: bool = True) -> str:
        s = str(text)
        for _, v in sorted(((len(v), v) for v in self.values), reverse=True):
            s = s.replace(v, "[redacted]")
        for pat, rep in self.PATTERNS:
            s = pat.sub(rep, s)
        if flatten:
            s = re.sub(r"\s+", " ", s).strip()
        return s if len(s) <= limit else s[: limit - 1] + "…"


# --------------------------------------------------------------------- HTTP

class Resp:
    __slots__ = ("status", "headers", "text", "ms", "err")

    def __init__(self, status, headers, text, ms, err=""):
        self.status, self.headers, self.text, self.ms, self.err = status, headers, text, ms, err


def http_post(url: str, token: str, payload: dict, timeout: float, extra_headers=None) -> Resp:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("User-Agent", USER_AGENT)
    for k, v in (extra_headers or {}).items():
        req.add_header(k, v)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, headers, body = r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        status, headers, body = e.code, e.headers, e.read()
    except (urllib.error.URLError, TimeoutError, OSError) as e:  # noqa: PERF203
        ms = int((time.perf_counter() - t0) * 1000)
        return Resp(0, {}, "", ms, type(e).__name__ + ": " + str(getattr(e, "reason", e)))
    ms = int((time.perf_counter() - t0) * 1000)
    hdrs = {k.lower(): v for k, v in headers.items()}
    return Resp(status, hdrs, body.decode("utf-8", "replace"), ms)


def classify(resp: Resp) -> str:
    s, t = resp.status, resp.text or ""
    low = t.lower()
    squeezed = low.replace(" ", "").replace("_", "")
    if s == 0:
        return "timeout" if "timed out" in resp.err.lower() else "network"
    if 200 <= s < 300:
        try:
            body = json.loads(t)
            ok = isinstance(body, dict) and bool(body.get("choices"))
        except ValueError:
            ok = False
        return "ok" if ok else "bad_response"
    if s == 401:
        return "auth"
    if s == 403:
        return "blocked" if "block" in low else "auth"
    if s == 402:
        return "payment"
    if s == 404:
        return "model_missing"
    if s == 413:
        return "too_large"
    if s == 429:
        if re.search(r'quota_limit_value"?\s*[:=]\s*"?0\b', t) or re.search(r"limit:\s*0\b", low):
            return "no_quota"
        if "perday" in squeezed or "per day" in low or "(tpd)" in low or "(rpd)" in low \
                or "daily" in low or "neurons" in low:
            return "daily_limit"
        if "request too large" in low or "too large" in low:
            return "too_large"
        return "rate_limit"
    if s == 400:
        if any(w in low for w in ("context length", "too long", "too large", "maximum context",
                                  "token limit", "input token count", "exceeds the")):
            return "too_large"
        if "model" in low and any(w in low for w in ("not found", "does not exist", "not supported",
                                                      "unknown", "decommission", "invalid model")):
            return "model_missing"
        return "bad_request"
    if s >= 500:
        return "server"
    return f"http_{s}"


def parse_wait(resp: Resp, cls: str, attempt: int) -> float:
    h = resp.headers
    ra = h.get("retry-after")
    if ra:
        try:
            return float(ra)
        except ValueError:
            pass
    reset = h.get("x-ratelimit-reset-tokens") or h.get("x-ratelimit-reset-requests")
    if reset:
        total = 0.0
        for num, unit in re.findall(r"([0-9.]+)(ms|s|m|h)", reset):
            total += float(num) * {"ms": 0.001, "s": 1, "m": 60, "h": 3600}[unit]
        if total:
            return total
    m = re.search(r"try again in\s+([0-9.]+)\s*(ms|s|m)", resp.text or "", re.I)
    if m:
        return float(m.group(1)) * {"ms": 0.001, "s": 1, "m": 60}[m.group(2).lower()]
    return 20.0 if cls == "rate_limit" else 3.0 * (attempt + 1)


def short_message(text: str) -> str:
    """The human-readable error text from a provider reply, without the JSON wrapping."""
    try:
        body = json.loads(text)
    except ValueError:
        return text
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict) and err.get("message"):
            return str(err["message"])
        if isinstance(err, str):
            return err
        errs = body.get("errors")
        if isinstance(errs, list) and errs and isinstance(errs[0], dict) and errs[0].get("message"):
            return str(errs[0]["message"])
        if body.get("message"):
            return str(body["message"])
    if isinstance(body, list) and body and isinstance(body[0], dict):
        err = body[0].get("error")
        if isinstance(err, dict) and err.get("message"):
            return str(err["message"])
    return text


def limits_seen(resp: Resp) -> dict:
    """Limits visible in headers or in an error message. Numbers only."""
    seen = {}
    for k, v in resp.headers.items():
        if k.startswith("x-ratelimit-") or k.startswith("ratelimit-") or k == "retry-after":
            seen[k] = v[:40]
    t = resp.text or ""
    m = re.search(r"tokens per minute \(TPM\):\s*Limit\s+(\d+),\s*Requested\s+(\d+)", t, re.I)
    if m:
        seen["msg_tpm_limit"], seen["msg_requested"] = int(m.group(1)), int(m.group(2))
    m = re.search(r"tokens per day \(TPD\):\s*Limit\s+(\d+),\s*Used\s+(\d+)", t, re.I)
    if m:
        seen["msg_tpd_limit"], seen["msg_tpd_used"] = int(m.group(1)), int(m.group(2))
    m = re.search(r'quota_limit_value"?\s*[:=]\s*"?(\d+)', t)
    if m:
        seen["quota_limit_value"] = int(m.group(1))
    m = re.search(r"quotaId\"?\s*[:=]\s*\"?([A-Za-z0-9_.-]+)", t)
    if m:
        seen["quota_id"] = m.group(1)[:80]
    return seen


# ------------------------------------------------------------------ prompts

_WORDS = ("the of and to in is that it for was on are with as be at by this have from or had not but "
          "what all were when we there can an your which their said if do will each about how up out "
          "them then she many some so these would other into has more her two like him see time could "
          "no make than first been its who now people my made over did down only way find use may water "
          "long little very after words called just where most know get through back much before go good "
          "new write our used me man too any day same right look think also around another came come work "
          "three word must because does part even place well such here take why help put different away "
          "again off went old number great tell men say small every found still between name should home "
          "big give air line set own under read last never us left end along while might next sound below "
          "saw something thought both few those always show large often together asked house don world "
          "going want school important until form food keep children feet land side without boy once "
          "animal life enough took sometimes four head above kind began almost live page got earth need far "
          "hand high year mother light country father let night picture being study second soon story since "
          "white ever paper hard near sentence better best across during today however sure knew try told "
          "young sun thing whole hear example heard several change answer room sea against top turned "
          "learn point city play toward five using himself usually").split()


def filler(tokens: int) -> str:
    """Deterministic varied text of roughly `tokens` tokens (about 4 characters each)."""
    target = tokens * 4
    out, size, x = [], 0, 12345
    while size < target:
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        w = _WORDS[x % len(_WORDS)]
        out.append(w)
        size += len(w) + 1
    return " ".join(out)


def ping_payload(model: dict) -> dict:
    p = {"model": model["id"], "max_tokens": 64,
         "messages": [{"role": "user", "content": "Reply with the single word: ok"}]}
    p.update(model.get("extra") or {})
    return p


def size_payload(model: dict, tokens: int) -> dict:
    text = filler(tokens) + "\n\nIgnore the text above. Reply with the single word: ok"
    p = {"model": model["id"], "max_tokens": 64,
         "messages": [{"role": "system", "content": "You are a terse assistant."},
                      {"role": "user", "content": text}]}
    p.update(model.get("extra") or {})
    return p


def tool_payload(model: dict) -> dict:
    p = {"model": model["id"], "max_tokens": 200, "tool_choice": "auto",
         "messages": [{"role": "user",
                       "content": "What is the weather in Dhaka right now? You must call the tool."}],
         "tools": [{"type": "function", "function": {
             "name": "get_weather", "description": "Get the current weather for a city",
             "parameters": {"type": "object",
                            "properties": {"location": {"type": "string", "description": "City name"}},
                            "required": ["location"]}}}]}
    p.update(model.get("extra") or {})
    return p


def tool_call_ok(resp: Resp) -> tuple[bool, str]:
    try:
        msg = json.loads(resp.text)["choices"][0]["message"]
        calls = msg.get("tool_calls") or []
        if not calls:
            return False, "no tool call in the reply"
        fn = calls[0]["function"]
        args = fn.get("arguments")
        parsed = json.loads(args) if isinstance(args, str) else args
        if fn.get("name") != "get_weather" or not isinstance(parsed, dict) or "location" not in parsed:
            return False, "tool call arguments not valid"
        return True, ""
    except (ValueError, KeyError, IndexError, TypeError):
        return False, "reply not parseable as a tool call"


# ------------------------------------------------------------------- config

class Key:
    def __init__(self, name, token, account=None, retest=False):
        self.name, self.token, self.account, self.retest = name, token, account, retest


def load_env(path: Path) -> dict:
    out = {}
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for raw in fh:
            line = raw.rstrip("\r\n").strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            out[name.strip()] = value.strip()
    return out


def load_whitelist_sections(path: Path) -> dict:
    sect, out = "working", {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("#@section"):
            sect = line.split()[1]
        elif line and not line.startswith("#"):
            out[line] = sect
    return out


def resolve_keys(gname: str, cfg: dict, secrets: dict, sections: dict) -> list[Key]:
    keys = []
    if "pairs" in cfg:
        for p in cfg["pairs"]:
            for n in p.get("n", [None]):
                an = p["account"].format(n=n) if n is not None else p["account"]
                tn = p["token"].format(n=n) if n is not None else p["token"]
                if an in secrets and tn in secrets:
                    keys.append(Key(tn, secrets[tn], secrets[an], sections.get(tn) == "retest"))
    else:
        pats = [re.compile(p) for p in cfg["key_patterns"]]
        for _, name in sorted((len(n), n) for n in secrets):
            if any(p.match(name) for p in pats):
                keys.append(Key(name, secrets[name], None, sections.get(name) == "retest"))
    return keys


def chat_url(gname: str, cfg: dict, key: Key) -> str:
    base = os.environ.get(f"KOTA_PROBE_BASE_{gname.upper()}", cfg["base_url"])  # override: self-test only
    if "{account_id}" in base:
        base = base.replace("{account_id}", key.account or "")
    return base.rstrip("/") + "/chat/completions"


# -------------------------------------------------------------------- probes

class Ctx:
    def __init__(self, args, redact):
        self.args, self.redact = args, redact
        self.log_lines: list[str] = []

    def say(self, text: str) -> None:
        with PRINT_LOCK:
            print(text, flush=True)


def call(ctx: Ctx, gname: str, cfg: dict, key: Key, payload: dict):
    """One request with bounded retries on per-minute limits and 5xx. Returns (resp, cls, waited)."""
    waited, attempt = 0.0, 0
    extra = {"X-Title": "kota-key-probe"} if gname == "openrouter" else None
    while True:
        resp = http_post(chat_url(gname, cfg, key), key.token, payload, ctx.args.timeout, extra)
        cls = classify(resp)
        if cls in ("rate_limit", "server", "network", "timeout") and attempt < ctx.args.retries:
            wait = parse_wait(resp, cls, attempt)
            if wait <= ctx.args.max_wait:
                time.sleep(wait + 0.5)
                waited += wait + 0.5
                attempt += 1
                continue
        if ctx.args.delay:
            time.sleep(ctx.args.delay)
        return resp, cls, waited


def record(ctx, gname, stage, model, key, resp, cls, waited, target=None, extra=None) -> dict:
    prompt_tokens = None
    if cls == "ok":
        try:
            prompt_tokens = json.loads(resp.text).get("usage", {}).get("prompt_tokens")
        except ValueError:
            pass
    rec = {"group": gname, "stage": stage, "model": model["id"], "key": key.name,
           "target_tokens": target, "status": resp.status, "cls": cls, "ms": resp.ms,
           "prompt_tokens": prompt_tokens, "waited_s": round(waited, 1),
           "limits": limits_seen(resp),
           "msg": "" if cls == "ok" else ctx.redact(resp.err or short_message(resp.text))}
    if extra:
        rec.update(extra)
    return rec


def estimate_pools(ordered: list[tuple[str, dict]]):
    """Groq shows requests remaining in the day. Keys of one organisation count down together."""
    rows = []
    for name, h in ordered:
        try:
            rows.append((name, int(float(h["x-ratelimit-remaining-requests"]))))
        except (KeyError, ValueError):
            return None
    if len(rows) < 2:
        return None
    pools, last = [[rows[0][0]]], rows[0][1]
    for name, rem in rows[1:]:
        if 0 < last - rem <= 3:
            pools[-1].append(name)
        else:
            pools.append([name])
        last = rem
    return pools


def run_group(ctx: Ctx, gname: str, cfg: dict, keys: list[Key]) -> dict:
    args = ctx.args
    recs: list[dict] = []
    pools: dict = {}
    working = [k for k in keys if not k.retest]
    retest = [k for k in keys if k.retest]
    models = cfg["models"][:1] if args.quick else cfg["models"]
    if args.only_model:
        models = [m for m in models if args.only_model in m["id"]]
    do_size = cfg.get("size_probe", True) or (gname == "openrouter" and args.openrouter_full)
    sizes = args.sizes

    for model in models:
        mid = model["id"]
        alive: list[Key] = []
        ordered_headers = []
        missing = False
        for key in working:
            if missing:
                break
            resp, cls, waited = call(ctx, gname, cfg, key, ping_payload(model))
            rec = record(ctx, gname, "ping", model, key, resp, cls, waited)
            recs.append(rec)
            ctx.say(f"  [{gname}] {mid:<42} {key.name:<36} {cls:<14} {resp.ms:>5} ms")
            if cls == "ok":
                alive.append(key)
                ordered_headers.append((key.name, resp.headers))
            if cls == "model_missing":
                missing = True
                ctx.say(f"  [{gname}] {mid}: model not available, skipping its other keys")
        if not alive:
            continue

        pools[mid] = None
        if gname == "groq":
            p = estimate_pools(ordered_headers)
            pools[mid] = p
        elif gname == "cloudflare":
            uniq = {k.account for k in alive}
            pools[mid] = [[k.name for k in alive if k.account == a] for a in uniq]

        probe_keys = alive[: max(1, args.size_keys)]
        if not args.quick:
            tk = probe_keys[0]
            resp, cls, waited = call(ctx, gname, cfg, tk, tool_payload(model))
            ok, why = (tool_call_ok(resp) if cls == "ok" else (False, cls))
            recs.append(record(ctx, gname, "tools", model, tk, resp, cls, waited,
                               extra={"tool_ok": ok, "tool_note": why}))
            ctx.say(f"  [{gname}] {mid:<42} {tk.name:<36} tool call: {'yes' if ok else 'no (' + why + ')'}")
            if do_size:
                for key in probe_keys:
                    for tokens in sizes:
                        resp, cls, waited = call(ctx, gname, cfg, key, size_payload(model, tokens))
                        recs.append(record(ctx, gname, "size", model, key, resp, cls, waited, target=tokens))
                        ctx.say(f"  [{gname}] {mid:<42} {key.name:<36} ~{tokens // 1000}k tokens: {cls}")
                        if cls != "ok":
                            break
        else:
            tk = alive[0]
            resp, cls, waited = call(ctx, gname, cfg, tk, tool_payload(model))
            ok, why = (tool_call_ok(resp) if cls == "ok" else (False, cls))
            recs.append(record(ctx, gname, "tools", model, tk, resp, cls, waited,
                               extra={"tool_ok": ok, "tool_note": why}))

        if args.burst and not args.quick and len(alive) >= 1 and model is models[0]:
            recs.append(burst_probe(ctx, gname, cfg, model, alive, args.burst))

    if retest and not args.quick and not args.no_retest:
        rmodels = [m for m in cfg["models"] if m["id"] in cfg.get("retest_models", [])] or cfg["models"][:2]
        for key in retest:
            for model in rmodels:
                resp, cls, waited = call(ctx, gname, cfg, key, ping_payload(model))
                recs.append(record(ctx, gname, "retest", model, key, resp, cls, waited))
                ctx.say(f"  [{gname}] retest {model['id']:<34} {key.name:<20} {cls}")
    return {"records": recs, "pools": pools}


def burst_probe(ctx, gname, cfg, model, alive: list[Key], n: int) -> dict:
    """N parallel tiny requests spread over N keys, then N parallel requests on one key."""
    def fire(keys_for_calls):
        with cf.ThreadPoolExecutor(max_workers=n) as ex:
            futs = [ex.submit(http_post, chat_url(gname, cfg, k), k.token, ping_payload(model),
                              ctx.args.timeout) for k in keys_for_calls]
            return [classify(f.result()) for f in futs]

    spread = [alive[i % len(alive)] for i in range(n)]
    res_a = fire(spread)
    time.sleep(65)  # let per-minute windows reset before the second round
    res_b = fire([alive[0]] * n)
    ok_a, ok_b = res_a.count("ok"), res_b.count("ok")
    if len(alive) < 2:
        verdict = "only one live key, cannot compare"
    elif ok_a > ok_b:
        verdict = "spreading over keys helped: limits look per key or per project"
    elif ok_a == ok_b < n:
        verdict = "spreading did not help: limits look shared between keys"
    else:
        verdict = "limit not reached with this many requests"
    ctx.say(f"  [{gname}] burst {n}: spread ok {ok_a}/{n}, single key ok {ok_b}/{n}: {verdict}")
    return {"group": gname, "stage": "burst", "model": model["id"], "key": "-", "cls": "info",
            "n": n, "spread_ok": ok_a, "single_ok": ok_b, "verdict": verdict,
            "status": 0, "ms": 0, "limits": {}, "msg": ""}


# ------------------------------------------------------------------- report

def model_summary(gname, cfg, model, recs, pools, override):
    mid = model["id"]
    mine = [r for r in recs if r["model"] == mid and r["group"] == gname]
    pings = [r for r in mine if r["stage"] == "ping"]
    alive = [r for r in pings if r["cls"] == "ok"]
    size_ok = [r for r in mine if r["stage"] == "size" and r["cls"] == "ok"]
    size_bad = [r for r in mine if r["stage"] == "size" and r["cls"] != "ok"]
    tools = [r for r in mine if r["stage"] == "tools"]

    def best(r):
        return r.get("prompt_tokens") or r.get("target_tokens") or 0

    max_ok = max((best(r) for r in size_ok), default=None)
    if max_ok is None and alive:
        max_ok = max((r.get("prompt_tokens") or 0 for r in alive), default=0) or None
    seen_tpm = None
    for r in size_bad + pings:
        v = r["limits"].get("msg_tpm_limit") or r["limits"].get("x-ratelimit-limit-tokens")
        if v:
            seen_tpm = int(float(v))
            break
    p = pools.get(mid)
    n_alive = len(alive)
    n_pools = len(p) if p else None
    ovr = (override or {}).get(mid) or {}
    docs = {**(model.get("docs") or {}), **ovr}
    agg = aggregate(gname, docs, n_alive, n_pools, ovr)
    return {"model": mid, "keys_tested": len(pings), "keys_alive": n_alive, "pools": n_pools,
            "max_accepted": max_ok, "tool_ok": (tools[0].get("tool_ok") if tools else None),
            "first_failure": (size_bad[0]["cls"] if size_bad else None),
            "tpm_seen": seen_tpm, "docs": docs, "aggregate": agg}


def aggregate(gname, docs, n_alive, n_pools, override):
    """Estimated tokens per day across the live keys. Always an estimate."""
    if not n_alive:
        return {"low": 0, "high": 0, "basis": "no live key"}
    if gname == "groq" and docs.get("tpd"):
        tpd = docs["tpd"]
        low = (n_pools or 1) * tpd
        high = (n_pools or n_alive) * tpd
        return {"low": low, "high": high,
                "basis": f"{tpd:,} tokens per day per {docs.get('scope', 'pool')}, "
                         + (f"{n_pools} pool(s) seen in headers" if n_pools else "1 to " + str(n_alive) + " pools")}
    if gname == "cloudflare" and docs.get("neurons_per_m_in"):
        blended = 0.95 * docs["neurons_per_m_in"] + 0.05 * (docs.get("neurons_per_m_out") or docs["neurons_per_m_in"])
        per_acct = docs.get("neurons_free_per_day", 10000) / blended * 1_000_000
        n = n_pools or n_alive
        return {"low": int(per_acct * n), "high": int(per_acct * n),
                "basis": f"{docs.get('neurons_free_per_day', 10000):,} Neurons per day per account, "
                         f"95% input / 5% output, {n} account(s)"}
    if override and override.get("rpd") and override.get("pools"):
        tokens = override.get("avg_request_tokens", 20000)
        v = override["pools"] * override["rpd"] * tokens
        return {"low": v, "high": v,
                "basis": f"{override['pools']} project(s) x {override['rpd']} requests per day x {tokens:,} tokens"}
    if docs.get("rpd"):
        return {"low": None, "high": None, "basis": f"request-capped: {docs['rpd']} requests per day per {docs.get('scope', 'pool')}"}
    return {"low": None, "high": None, "basis": "unknown: read the limits in the provider console and fill in limits-override.json"}


def fmt_tokens(v):
    if v is None:
        return "unknown"
    if v >= 1_000_000:
        return f"{v / 1_000_000:.1f}M"
    if v >= 1000:
        return f"{v / 1000:.0f}k"
    return str(v)


def render_md(meta, cfgs, results, summaries, overrides) -> str:
    L = []
    L.append("# Key report (redacted)\n")
    L.append(f"Generated {meta['utc']} UTC ({meta['dhaka']} Dhaka) by `ops/keys/test_keys.py`. "
             "Key **names** only: no values, no account ids.\n")
    L.append(f"Mode: {meta['mode']}. Size ladder: {', '.join(str(s) for s in meta['sizes'])} tokens. "
             f"Keys loaded: {meta['keys_loaded']}.\n")
    L.append("Every figure marked *estimate* is derived, not measured. Daily limits are not visible in "
             "response headers, so they come from provider documentation (see `ops/keys/models.json`) "
             "or `ops/keys/limits-override.json`.\n")

    L.append("## Capacity table\n")
    L.append("| Provider | Model | Live keys / tested | Independent pools | Largest request accepted | "
             "Tool call | Per-minute limit seen | Tokens per day, all live keys (estimate) | Basis |")
    L.append("|---|---|---:|---:|---:|---|---|---|---|")
    for gname, rows in summaries.items():
        for s in rows:
            if not s["keys_tested"]:
                continue
            a = s["aggregate"]
            if a["low"] is None:
                agg = "unknown"
            elif a["low"] == a["high"]:
                agg = fmt_tokens(a["low"])
            else:
                agg = f"{fmt_tokens(a['low'])} to {fmt_tokens(a['high'])}"
            tool = {True: "yes", False: "no", None: "not tested"}[s["tool_ok"]]
            pools = s["pools"] if s["pools"] else "unknown"
            maxr = fmt_tokens(s["max_accepted"]) if s["max_accepted"] else "none"
            tpm = f"{s['tpm_seen']:,}" if s["tpm_seen"] else "not shown"
            L.append(f"| {gname} | `{s['model']}` | {s['keys_alive']} / {s['keys_tested']} | {pools} | "
                     f"{maxr} | {tool} | {tpm} | {agg} | {a['basis']} |")
    L.append("")
    L.append("An agent request is usually 10k to 40k tokens. A model whose largest accepted request is "
             "below that cannot carry an agent, however many keys are alive.\n")

    for gname, recs in results.items():
        gr = [r for r in recs if r["stage"] == "ping"]
        if not gr:
            continue
        L.append(f"## {gname}: per-key results\n")
        L.append("| Key | Model | Result | Latency (ms) | Note |")
        L.append("|---|---|---|---:|---|")
        for r in gr:
            note = r["msg"] if r["cls"] != "ok" else ""
            if r["waited_s"]:
                note = (note + f" (waited {r['waited_s']} s)").strip()
            L.append(f"| `{r['key']}` | `{r['model']}` | {r['cls']} | {r['ms']} | {note.replace('|', '/')} |")
        L.append("")
        sz = [r for r in recs if r["stage"] == "size"]
        if sz:
            L.append(f"### {gname}: size probe\n")
            L.append("| Key | Model | Target tokens | Result | Prompt tokens counted | Note |")
            L.append("|---|---|---:|---|---:|---|")
            for r in sz:
                L.append(f"| `{r['key']}` | `{r['model']}` | {r['target_tokens']} | {r['cls']} | "
                         f"{r['prompt_tokens'] or ''} | {(r['msg'] if r['cls'] != 'ok' else '').replace('|', '/')} |")
            L.append("")
        bt = [r for r in recs if r["stage"] == "burst"]
        for r in bt:
            L.append(f"Burst probe ({r['model']}, {r['n']} parallel): spread over keys {r['spread_ok']}/{r['n']} "
                     f"ok, one key {r['single_ok']}/{r['n']} ok. {r['verdict']}.\n")

    rt = [r for g in results.values() for r in g if r["stage"] == "retest"]
    if rt:
        L.append("## Gemini retest of the names that had a zero quota\n")
        L.append("| Key | Model | Result | Quota limit value seen | Still zero |")
        L.append("|---|---|---|---:|---|")
        for r in rt:
            qv = r["limits"].get("quota_limit_value", "")
            L.append(f"| `{r['key']}` | `{r['model']}` | {r['cls']} | {qv} | {'yes' if r['cls'] == 'no_quota' else 'no'} |")
        L.append("")

    L.append("## How to read this\n")
    L.append("- `ok`: the request worked. `auth`: the key is rejected. `blocked`: the provider blocked "
             "inference on the account. `payment`: credit needed. `no_quota`: the project has a zero quota "
             "for this model. `rate_limit`: a per-minute limit; the probe waited and retried. "
             "`daily_limit`: the day's allowance is used up. `too_large`: the request exceeded a size or "
             "per-minute token limit. `model_missing`: this model id does not exist for the key. "
             "`server` and `network`: provider or connection trouble, not a verdict on the key.")
    L.append("- Keys of one organisation or project share limits. Counting live keys over-states capacity; "
             "use the *Independent pools* column.")
    L.append("- Free tiers can change daily. Re-run with `--quick` on the morning of the final run.")
    L.append("")
    return "\n".join(L)


# --------------------------------------------------------------------- main

def build_parser():
    ap = argparse.ArgumentParser(
        prog="test_keys.py",
        description="Test which free-tier keys can carry an agent. Names only in all output.")
    ap.add_argument("--keys-file", default=str(Path(os.environ.get("KOTA_SECRETS", Path.home() / "kota-secrets")) / "keys.env"))
    ap.add_argument("--models-file", default=str(HERE / "models.json"))
    ap.add_argument("--whitelist", default=str(HERE / "whitelist.txt"))
    ap.add_argument("--overrides", default=str(HERE / "limits-override.json"),
                    help="optional JSON with limits you read from the consoles")
    ap.add_argument("--out-json", default=str(Path(os.environ.get("KOTA_SECRETS", Path.home() / "kota-secrets")) / "key-report.json"))
    ap.add_argument("--out-md", default=str(REPO / "docs" / "status" / "key-report.md"))
    ap.add_argument("--groups", default="groq,cloudflare,gemini,openrouter",
                    help="comma list of provider groups to test")
    ap.add_argument("--only-model", default="", help="only models whose id contains this text")
    ap.add_argument("--sizes", default=",".join(str(s) for s in DEFAULT_SIZES),
                    help="size probe ladder in tokens, ascending")
    ap.add_argument("--size-keys", type=int, default=1,
                    help="size-probe this many live keys per model (default 1: keys of one pool behave alike)")
    ap.add_argument("--burst", type=int, default=0, metavar="N",
                    help="also fire N parallel requests spread over keys, then on one key (takes about 70 s per group)")
    ap.add_argument("--quick", action="store_true",
                    help="morning-of-the-run check: first model of each group, ping and tool call, no size probe or retest; writes JSON only")
    ap.add_argument("--no-retest", action="store_true", help="skip the Gemini zero-quota retest")
    ap.add_argument("--openrouter-full", action="store_true",
                    help="size-probe OpenRouter too (spends part of its 50 free requests a day)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan and send nothing")
    ap.add_argument("--timeout", type=float, default=90.0)
    ap.add_argument("--retries", type=int, default=2, help="retries after a per-minute limit or a 5xx")
    ap.add_argument("--max-wait", type=float, default=70.0, help="longest single wait before a retry, seconds")
    ap.add_argument("--delay", type=float, default=0.3, help="pause after each request, seconds")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    args.sizes = [int(s) for s in args.sizes.split(",") if s.strip()]
    redact = Redactor()

    keys_path = Path(args.keys_file)
    if not keys_path.is_file():
        print(f"error: {keys_path} not found. Run ops/keys/extract-from-minime.sh first.", file=sys.stderr)
        return 2
    if keys_path.stat().st_mode & 0o077:
        print(f"warning: {keys_path} is readable by others; run chmod 600 on it.", file=sys.stderr)
    secrets = load_env(keys_path)
    for v in secrets.values():
        redact.add(v)
    sections = load_whitelist_sections(Path(args.whitelist))
    cfgs_all = json.loads(Path(args.models_file).read_text(encoding="utf-8"))["providers"]
    overrides = {}
    if Path(args.overrides).is_file():
        overrides = json.loads(Path(args.overrides).read_text(encoding="utf-8"))
    wanted = [g.strip() for g in args.groups.split(",") if g.strip()]
    for g in wanted:
        if g not in cfgs_all:
            print(f"error: unknown group {g}", file=sys.stderr)
            return 2

    plan = {}
    for g in wanted:
        keys = resolve_keys(g, cfgs_all[g], secrets, sections)
        if keys:
            plan[g] = keys
    if not plan:
        print("error: no keys for the chosen groups in the vault.", file=sys.stderr)
        return 2

    ctx = Ctx(args, redact)
    est = 0
    print("Plan (names and counts only):")
    for g, keys in plan.items():
        cfg = cfgs_all[g]
        models = cfg["models"][:1] if args.quick else cfg["models"]
        if args.only_model:
            models = [m for m in models if args.only_model in m["id"]]
        working = [k for k in keys if not k.retest]
        retest = [k for k in keys if k.retest]
        n_req = len(working) * len(models) + len(models)  # pings + tool calls
        tok = len(working) * len(models) * 30
        if not args.quick and (cfg.get("size_probe", True) or args.openrouter_full):
            n_req += len(models) * args.size_keys * len(args.sizes)
            tok += len(models) * args.size_keys * sum(args.sizes)
        if retest and not args.quick and not args.no_retest:
            n_req += len(retest) * 2
        est += tok
        print(f"  {g:<11} {len(working)} keys (+{len(retest)} to retest), {len(models)} model(s), "
              f"up to ~{n_req} requests, up to ~{fmt_tokens(tok)} tokens")
    print(f"  Upper bound of tokens sent: about {fmt_tokens(est)} (a failed size step stops that ladder early).")
    if args.dry_run:
        print("Dry run: nothing sent.")
        return 0

    started = time.time()
    results, pools_by_group = {}, {}
    with cf.ThreadPoolExecutor(max_workers=len(plan)) as ex:
        futs = {g: ex.submit(run_group, ctx, g, cfgs_all[g], plan[g]) for g in plan}
        for g, fut in futs.items():
            out = fut.result()
            results[g] = out["records"]
            pools_by_group[g] = out["pools"]

    summaries = {}
    for g in plan:
        ov = overrides.get(g, {})
        models = cfgs_all[g]["models"][:1] if args.quick else cfgs_all[g]["models"]
        summaries[g] = [model_summary(g, cfgs_all[g], m, results[g], pools_by_group[g], ov) for m in models]

    now = dt.datetime.now(dt.timezone.utc)
    meta = {"utc": now.strftime("%Y-%m-%d %H:%M"), "dhaka": now.astimezone(DHAKA).strftime("%Y-%m-%d %H:%M"),
            "mode": "quick" if args.quick else "full", "sizes": args.sizes,
            "keys_loaded": sum(len(k) for k in plan.values()), "seconds": int(time.time() - started)}

    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    full = {"meta": meta, "summaries": summaries, "records": results,
            "pools": {g: {m: p for m, p in d.items()} for g, d in pools_by_group.items()}}
    tmp = out_json.with_suffix(".json.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(full, fh, indent=1)
    os.replace(tmp, out_json)

    if not args.quick:
        md = render_md(meta, cfgs_all, results, summaries, overrides)
        md = redact(md, limit=10**7, flatten=False)
        Path(args.out_md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_md).write_text(md + "\n", encoding="utf-8")

    print("\nSummary (live keys / tested):")
    for g, rows in summaries.items():
        for s in rows:
            if s["keys_tested"]:
                mx = fmt_tokens(s["max_accepted"]) if s["max_accepted"] else "none"
                print(f"  {g:<11} {s['model']:<42} {s['keys_alive']:>2}/{s['keys_tested']:<2} "
                      f"largest accepted: {mx:<8} tool call: {s['tool_ok']}")
    print(f"\nFull detail: {out_json} (outside the repository)")
    if not args.quick:
        print(f"Redacted report: {args.out_md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
