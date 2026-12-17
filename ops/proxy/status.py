#!/usr/bin/env python3
"""Proxy health check: liveliness, the model list, then one small completion per model.

Prints OK or FAIL for each model. A model that answered through a fallback is marked, because
that means its own keys did not answer. Exit code 1 if anything failed. Standard library only.
Never prints a key value; the only key used is the public placeholder.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request


def get(url: str, key: str, timeout: float):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace"), r.headers


def post(url: str, key: str, body: dict, timeout: float):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace"), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), e.headers
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}", {}


def main(argv=None) -> int:
    port = os.environ.get("KOTA_PROXY_PORT", "4000")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url", default=f"http://127.0.0.1:{port}")
    ap.add_argument("--key", default="local-seat-key", help="the public placeholder key")
    ap.add_argument("--model", default="", help="only models whose name contains this text")
    ap.add_argument("--timeout", type=float, default=120.0)
    args = ap.parse_args(argv)

    try:
        code, _, _ = get(args.url + "/health/liveliness", args.key, 10)
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL proxy not reachable at {args.url}: {type(exc).__name__}. Start it with: bash ops/proxy/start.sh")
        return 1
    print(f"OK   proxy answers at {args.url} (health {code})")

    try:
        _, body, _ = get(args.url + "/v1/models", args.key, 15)
        names = [m["id"] for m in json.loads(body)["data"]]
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL could not list models: {type(exc).__name__}")
        return 1
    names = [n for n in names if args.model in n]
    if not names:
        print("FAIL the proxy lists no model" + (f" matching '{args.model}'" if args.model else ""))
        return 1

    failed = 0
    for name in names:
        t0 = time.time()
        status, text, headers = post(args.url + "/v1/chat/completions", args.key, {
            "model": name, "max_tokens": 16,
            "messages": [{"role": "user", "content": "Reply with the single word: ok"}]}, args.timeout)
        secs = time.time() - t0
        served = (headers.get("x-litellm-model-id") or "") if headers else ""
        served_model = served.partition("@")[2]
        if status == 200:
            try:
                ok = bool(json.loads(text).get("choices"))
            except ValueError:
                ok = False
        else:
            ok = False
        if ok:
            via = f"  via {served}" if served else ""
            note = f"  ANSWERED BY FALLBACK ({served_model})" if served_model and served_model != name else ""
            print(f"OK   {name:<44} {secs:5.1f}s{via}{note}")
        else:
            failed += 1
            try:
                msg = json.loads(text).get("error", {}).get("message", "")
            except ValueError:
                msg = text
            print(f"FAIL {name:<44} http {status}  {msg[:160].replace(chr(10), ' ')}")
    print(f"{len(names) - failed} of {len(names)} models OK")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
