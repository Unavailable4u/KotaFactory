#!/usr/bin/env python3
"""Write the LiteLLM proxy config from the key report.

Reads   $KOTA_SECRETS/key-report.json   (written by ops/keys/test_keys.py)
        ops/proxy/policy.json            (what to expose, fallbacks, limits)
        ops/keys/models.json             (only for the Cloudflare account/token name pairs)
Writes  $KOTA_SECRETS/litellm.config.yaml   keys are referenced by environment variable NAME only
        $KOTA_SECRETS/litellm.derived.json  how run_proxy.py builds derived variables (names only)
        $KOTA_SECRETS/litellm.index.json    deployment id -> key name, for humans (names only)

Never prints or writes a key value or an account id. Standard library only.
Run again after the key report changes.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent


def natural(name: str):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", name)]


def yaml_scalar(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    if isinstance(v, (int, float)):
        return json.dumps(v)
    return json.dumps(str(v))  # JSON strings are valid YAML strings and always safe to quote


def to_yaml(obj, indent: int = 0) -> str:
    pad = "  " * indent
    lines: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)) and v:
                lines.append(f"{pad}{yaml_scalar(k)}:")
                lines.append(to_yaml(v, indent + 1))
            else:
                empty = "{}" if isinstance(v, dict) else "[]" if isinstance(v, list) else yaml_scalar(v)
                lines.append(f"{pad}{yaml_scalar(k)}: {empty}")
    else:
        for item in obj:
            if isinstance(item, dict):
                first = True
                for k, v in item.items():
                    lead = f"{pad}- " if first else f"{pad}  "
                    first = False
                    if isinstance(v, (dict, list)) and v:
                        lines.append(f"{lead}{yaml_scalar(k)}:")
                        lines.append(to_yaml(v, indent + 2))
                    else:
                        empty = "{}" if isinstance(v, dict) else "[]" if isinstance(v, list) else yaml_scalar(v)
                        lines.append(f"{lead}{yaml_scalar(k)}: {empty}")
            else:
                lines.append(f"{pad}- {yaml_scalar(item)}")
    return "\n".join(lines)


def load_json(path: Path, what: str):
    if not path.is_file():
        sys.exit(f"error: {what} not found at {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        sys.exit(f"error: {what} at {path} is not valid JSON: {exc}")


def alive_keys(report: dict, group: str, model_id: str) -> list[str]:
    recs = report.get("records", {}).get(group, [])
    seen: list[str] = []
    for r in recs:
        if r.get("stage") == "ping" and r.get("model") == model_id and r.get("cls") == "ok":
            if r["key"] not in seen:
                seen.append(r["key"])
    return seen


def summary_for(report: dict, group: str, model_id: str) -> dict | None:
    for s in report.get("summaries", {}).get(group, []):
        if s.get("model") == model_id:
            return s
    return None


def main(argv=None) -> int:
    secrets = Path(os.environ.get("KOTA_SECRETS", str(Path.home() / "kota-secrets")))
    ap = argparse.ArgumentParser(description="Generate the LiteLLM proxy config from the key report.")
    ap.add_argument("--report", default=str(secrets / "key-report.json"))
    ap.add_argument("--policy", default=str(HERE / "policy.json"))
    ap.add_argument("--models-file", default=str(REPO / "ops" / "keys" / "models.json"))
    ap.add_argument("--out", default=str(secrets / "litellm.config.yaml"),
                    help="output file, or - to print the config (it holds variable names only)")
    ap.add_argument("--include-small", action="store_true",
                    help="also expose models that only take small requests (Groq free plan, Cloudflare Llama)")
    ap.add_argument("--allow-untested-tools", action="store_true",
                    help="expose models whose tool call was not shown to work (not recommended)")
    ap.add_argument("--test-base", action="append", default=[], metavar="PROVIDER=URL",
                    help="self-test only: send a provider to a fake server (Cloudflare URL may contain {value} for the account id)")
    args = ap.parse_args(argv)

    policy = load_json(Path(args.policy), "policy file")
    report = load_json(Path(args.report), "key report (run ops/keys/test_keys.py first)")
    models_cfg = load_json(Path(args.models_file), "models file")["providers"]

    min_tokens = int(policy.get("agent_min_request_tokens", 20000))
    need_tools = bool(policy.get("require_tool_call", True)) and not args.allow_untested_tools
    pl = policy["provider_litellm"]

    # Cloudflare: token name -> account id variable name
    cf_account_of: dict[str, str] = {}
    for p in models_cfg.get("cloudflare", {}).get("pairs", []):
        for n in p.get("n", [None]):
            tn = p["token"].format(n=n) if n is not None else p["token"]
            an = p["account"].format(n=n) if n is not None else p["account"]
            cf_account_of[tn] = an

    test_base = dict(item.split("=", 1) for item in args.test_base)

    exposed: dict[str, dict] = {}
    notes: list[str] = []
    for mid, mp in policy["models"].items():
        group = mp["provider"]
        small = bool(mp.get("small"))
        if small and not args.include_small:
            continue
        evidence = mp.get("inherit_keys_from") or mid
        summ = summary_for(report, group, evidence)
        if not summ or not summ.get("keys_alive"):
            notes.append(f"skipped {mid}: no live key in the report for {evidence}")
            continue
        if not small:
            if need_tools and summ.get("tool_ok") is not True:
                notes.append(f"skipped {mid}: the report does not show a working tool call")
                continue
            if (summ.get("max_accepted") or 0) < min_tokens:
                notes.append(f"skipped {mid}: largest request accepted was {summ.get('max_accepted')} tokens, need {min_tokens}")
                continue
        names = alive_keys(report, group, evidence)
        if not names:
            notes.append(f"skipped {mid}: report lists no per-key results for {evidence}")
            continue
        exposed[mid] = {"policy": mp, "group": group, "keys": names, "inherited": evidence != mid, "evidence": evidence}
        if evidence != mid:
            notes.append(f"note: {mid} was not probed by name; it uses the live keys of {evidence}. Run status.sh to confirm it answers.")

    if not exposed:
        sys.exit("error: no model qualifies. Check docs/status/key-report.md and ops/proxy/policy.json.")

    # stable key index per provider (1-based, natural order of key names)
    index: dict[str, dict[str, int]] = {}
    for group in sorted({e["group"] for e in exposed.values()}):
        found = {k for e in exposed.values() if e["group"] == group for k in e["keys"]}
        names = [n for _, n in sorted((natural(n), n) for n in found)]
        index[group] = {n: i + 1 for i, n in enumerate(names)}

    model_list: list[dict] = []
    deployments_index: dict[str, dict] = {}
    derived: dict[str, dict] = {}
    for mid, e in exposed.items():
        group, mp = e["group"], e["policy"]
        prov = pl[group]
        for n, kname in sorted((index[group][k], k) for k in e["keys"]):
            params: dict = {"model": f"{prov['prefix']}{mid}", "api_key": f"os.environ/{kname}"}
            if group == "cloudflare":
                acct = cf_account_of.get(kname)
                if not acct:
                    notes.append(f"skipped {kname} for {mid}: no Cloudflare account variable known for it in {args.models_file}")
                    continue
                base_var = f"{prov['base_env_prefix']}{n}"
                params["api_base"] = f"os.environ/{base_var}"
                derived[base_var] = {
                    "from": acct,
                    "template": test_base.get("cloudflare", models_cfg["cloudflare"]["base_url"]).replace("{account_id}", "{value}"),
                }
            if group in test_base and group != "cloudflare":
                params["api_base"] = test_base[group]
            if mp.get("rpm"):
                params["rpm"] = mp["rpm"]
            if mp.get("tpm"):
                params["tpm"] = mp["tpm"]
            for mdl in models_cfg.get(group, {}).get("models", []):
                if mdl["id"] == mid and mdl.get("extra"):
                    params.update(mdl["extra"])
            dep_id = f"{group}-{n}@{mid}"
            model_list.append({"model_name": mid, "litellm_params": params, "model_info": {"id": dep_id}})
            deployments_index[dep_id] = {"model": mid, "provider": group, "key_name": kname}

    def chain(field: str, mid: str) -> list[str]:
        return [m for m in exposed[mid]["policy"].get(field, []) if m in exposed and m != mid]

    fallbacks = [{m: chain("fallbacks", m)} for m in exposed if chain("fallbacks", m)]
    ctx_fallbacks = [{m: chain("context_window_fallbacks", m)} for m in exposed if chain("context_window_fallbacks", m)]

    router = dict(policy["router"])
    if fallbacks:
        router["fallbacks"] = fallbacks
    if ctx_fallbacks:
        router["context_window_fallbacks"] = ctx_fallbacks

    config = {
        "model_list": model_list,
        "litellm_settings": {
            "drop_params": True,
            "turn_off_message_logging": True,
            "telemetry": False,
            "callbacks": "kota_usage.handler",
        },
        "router_settings": router,
        "general_settings": {"master_key": policy["master_key"]},
    }
    header = ("# Generated by ops/proxy/gen_config.py from the key report. Do not edit; run the generator again.\n"
              "# Keys are referenced by environment variable name only. No key value or account id is written here.\n")
    text = header + to_yaml(config) + "\n"

    if args.out == "-":
        sys.stdout.write(text)
    else:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        os.chmod(out.parent, 0o700) if out.parent == secrets else None
        for path, body in ((out, text),
                           (out.with_name("litellm.derived.json"), json.dumps(derived, indent=1) + "\n"),
                           (out.with_name("litellm.index.json"), json.dumps(deployments_index, indent=1) + "\n")):
            tmp = path.with_suffix(path.suffix + ".tmp")
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(body)
            os.replace(tmp, path)

    log = sys.stderr if args.out == "-" else sys.stdout
    print("Models the proxy will expose (names and counts only):", file=log)
    for mid, e in exposed.items():
        n = sum(1 for m in model_list if m["model_name"] == mid)
        tag = "small requests only" if e["policy"].get("small") else "agent-sized"
        fb = " -> ".join(chain("fallbacks", mid)) or "none"
        print(f"  {mid:<44} {e['group']:<10} {n:>2} deployment(s)  {tag:<19} fallbacks: {fb}", file=log)
    for note in notes:
        print(f"  {note}", file=log)
    if args.out != "-":
        print(f"Wrote {args.out} (mode 600)", file=log)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
