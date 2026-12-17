# The key proxy (P-A03)

One local address in front of all our provider keys. Seats talk to it as if it were one OpenAI-style
provider; it spreads the load over the keys, cools a key down after a 429, retries, and falls back to
another model when a whole pool fails. It also writes a usage log (metadata only) that we report in
`FACTORY.md`.

```text
seats (OpenCode, WSL2) --> http://127.0.0.1:4000/v1  (key: local-seat-key, a placeholder)
                                   |
                       LiteLLM proxy (own venv, pinned)
          +------------------------+---------------------------+
          | gemini-3.5-flash-lite   | gemini-3.1-flash-lite      | @cf/openai/gpt-oss-120b
          | 6 deployments (projects)| 6 deployments (projects)   | 12 deployments (accounts)
          +-------- Google ---------+----------- Google ---------+-------- Cloudflare ------
   fallback order: each model falls back to the next one in `ops/proxy/policy.json`
```

## What is exposed, and why

The proxy exposes a model only if the key report (`docs/status/key-report.md`, `~/kota-secrets/key-report.json`)
shows a live key, a working tool call and a request of at least 20,000 tokens accepted. Public names equal the
real model ids, so the `Model:` line in a mandate is true.

| Public model name | Keys | Role | Fallbacks (in order) |
|---|---:|---|---|
| `@cf/openai/gpt-oss-120b` | 12 accounts | hardest steps; about 15 steps of 20k tokens per account per day | `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite` (also when a request is too long for it) |
| `gemini-3.5-flash-lite` | 6 projects | volume: 15 requests a minute and 500 a day per project | `gemini-3.1-flash-lite`, `@cf/openai/gpt-oss-120b` |
| `gemini-3.1-flash-lite` | 6 projects | volume, its own quota | `@cf/openai/gpt-oss-120b`, `gemini-3.5-flash-lite` |

Left out on purpose: Groq (the free plan refuses requests above about 5k tokens, so it cannot carry an agent),
Cloudflare Llama (24k context) and Cloudflare Qwen coder (no tool calls), OpenRouter (the free models are gone),
`gemini-flash-latest` (it points at a model with only 20 requests a day). `python ops/proxy/gen_config.py --include-small`
exposes the small-request models too, for small helper tasks only.

**Not yet proven:** the two explicit Gemini ids were not probed by name in P-A02 (the probe used the alias
`gemini-flash-lite-latest`). `gen_config.py` gives them the live keys of that alias and says so. `status.sh` is the
real test: if one prints FAIL, remove it from `policy.json` and generate again.
Whether these models can edit code reliably is what P-A04 (the gauntlet) measures.

## Versions and what was verified

Pinned in `ops/proxy/requirements.txt`: `litellm[proxy]==1.114.0` and `a2a-sdk==1.4.1` (LiteLLM imports it at
start-up but its proxy extra does not install it). The full package list of your install is written to
`~/kota/.venv-proxy/freeze.txt`.

Verified on 17 Dec 2026 on Python 3.12.3 in a clean venv, against **fake** Google and Cloudflare servers
(`python ops/proxy/selftest.py`): config syntax of this version (model list, `router_settings`
`usage-based-routing-v2`, `cooldown_time`, `fallbacks`, `context_window_fallbacks`, per-deployment `rpm` and `tpm`,
callback loaded from `litellm_settings.callbacks`), master key `local-seat-key` accepted, 429 cooldown, request limit
per project, streaming, tool-call pass-through, fallback, usage log, redaction. **Not verified against the real
providers yet**: that is the first `status.sh` you run.

## First-time setup

```bash
cd ~/kota/KotaFactory
bash ops/proxy/install.sh          # venv ~/kota/.venv-proxy, pinned LiteLLM (a few minutes)
python ops/proxy/gen_config.py     # reads ~/kota-secrets/key-report.json, writes ~/kota-secrets/litellm.config.yaml
bash ops/proxy/start.sh            # background; first start takes up to a minute
bash ops/proxy/status.sh           # health, then OK or FAIL per model
curl -s http://127.0.0.1:4000/v1/models -H 'Authorization: Bearer local-seat-key'
bash ops/proxy/stop.sh
```

| Script | Does |
|---|---|
| `install.sh` | creates `$KOTA_HOME/.venv-proxy`, installs the pinned versions, checks the version |
| `gen_config.py` | key report + `policy.json` -> `litellm.config.yaml`, plus two name-only sidecar files |
| `start.sh [--disable PROVIDER]` | refuses if the key file or folder is readable by others; loads keys into the proxy process only |
| `status.sh [--model TEXT]` | health check, then one 16-token completion per model (one request each; Gemini allows 500 a day per project) |
| `stop.sh` | stops the proxy it started, by pid file |
| `usage_report.py [--md] [--tail N]` | summary of the usage log; `--md` prints a table for `FACTORY.md` |
| `selftest.py` | end-to-end test against fake providers (about 1 minute) |
| `run_proxy.py`, `kota_usage.py` | the launcher and the usage-log callback (used by the scripts above) |

Variables: `KOTA_HOME` (`~/kota`), `KOTA_RUNS` (`~/kota-runs`), `KOTA_SECRETS` (`~/kota-secrets`),
`RUN_LABEL` (default `dev`; set it to the run name, for example `final-01`), `KOTA_PROXY_PORT` (4000).

Files it writes (all outside the repository): `~/kota-secrets/litellm.config.yaml` (variable **names** only),
`litellm.derived.json` and `litellm.index.json` (names only; the index maps `gemini-3` to a key name, so a usage-log
line can be traced without the key), `~/kota-runs/proxy/proxy.log` (every secret value replaced), `proxy.pid`,
and `~/kota-runs/<RUN_LABEL>/proxy-usage.jsonl`.

## How seats connect

Every seat uses the same provider settings:

- base URL `http://127.0.0.1:4000/v1`
- API key `local-seat-key` (a placeholder, not a secret; it must never look like a real key)
- model name exactly as in the table above

`ops/run` and `docs/platform/band-seat-setup.md` (P-A05) turn this into the OpenCode config. Seats must never
print environment variables or read `~/kota-secrets`.

## How routing behaves

- **Spreading.** Each key is one deployment of the model name. `usage-based-routing-v2` picks the deployment with
  the least use this minute and respects the `rpm` (14, one below Google's 15) and `tpm` set per Gemini
  deployment. When every deployment of a model is at its limit, the request falls back to the next model.
- **Cooldown.** A 429 puts that deployment out of rotation for 120 seconds (`cooldown_time`). A deployment with a
  daily limit that is used up keeps answering 429, so it is tried again every two minutes and fails fast.
- **Retries and fallback.** Two retries on other deployments, then the model's fallback list. A request that is too
  long for Cloudflare's gpt-oss-120b goes straight to Gemini (1M-token window).
- **Not enforced locally:** daily request counts and Cloudflare's daily Neuron budget. The proxy learns about them
  from the 429. Counters live in memory and reset when the proxy restarts.
- **Risk to test in P-A04:** Gemini 3 models want a "thought signature" echoed back on multi-turn tool calls.
  LiteLLM's Gemini provider handles this in its own format; the gauntlet must run a multi-turn edit loop through the
  proxy to prove it.

## Reading the usage log

Ok lines carry `finish` (the provider's finish reason) and `tool_calls` (a count). An empty answer with
`finish` = `MALFORMED_RESPONSE` or `MALFORMED_FUNCTION_CALL` is an answer the provider could not read. Restart the proxy after updating
`kota_usage.py`.

```bash
python ops/proxy/usage_report.py                 # per model: ok, errors, tokens, mean latency
python ops/proxy/usage_report.py --md            # same, as a Markdown table for FACTORY.md
python ops/proxy/usage_report.py --tail 20       # last 20 raw lines
```

One line per upstream attempt: `ts`, `model`, `deployment` (`gemini-3` is the third Gemini key, not the key),
`status` (`ok` or `error`), `prompt_tokens`, `completion_tokens`, `latency_ms`, and on error `http` and `error`
(the exception class). Never prompts, never keys. A request that fell back shows error lines for the first model,
then an ok line under another model name. The hand-reported provider spend in `FACTORY.md` comes from this file.

## Adding or changing a key

1. Add its name to `ops/keys/whitelist.txt`, copy it into the vault (`bash ops/keys/extract-from-minime.sh --force`).
2. Re-run the probe: `python ops/keys/test_keys.py`.
3. `python ops/proxy/gen_config.py`, then `bash ops/proxy/stop.sh && bash ops/proxy/start.sh`, then `bash ops/proxy/status.sh`.

To drop a model or change a fallback or a limit, edit `ops/proxy/policy.json` (not the generated file) and repeat step 3.

## Testing the fallback

```bash
bash ops/proxy/stop.sh
bash ops/proxy/start.sh --disable cloudflare      # Cloudflare keys are replaced by an invalid value
bash ops/proxy/status.sh                          # @cf/openai/gpt-oss-120b: OK ... ANSWERED BY FALLBACK (gemini-...)
python ops/proxy/usage_report.py --tail 6         # error lines for the Cloudflare model, then an ok line from a Gemini model
bash ops/proxy/stop.sh && bash ops/proxy/start.sh # back to normal
```

`--disable` accepts `cloudflare`, `gemini` or `groq`. It sends a few requests with an invalid credential to the
real provider; do it once, not in a loop.

## Where the keys live, and the separate vault user

**What protects the keys today (level 1).** `~/kota-secrets` is mode 700, `keys.env` is mode 600, `start.sh`
refuses to run otherwise, the keys exist only in the proxy process, the proxy log and the usage log never hold a
value, and seats get a placeholder. **A seat runs as your Linux user, so it can technically read that folder.**
What stops it is the mandate rule "never read `~/kota-secrets`, never print the environment" and the repository
hooks, not the operating system. OpenCode's own `~/.local/share/opencode/auth.json` is in the same position: run
`opencode auth logout` for every provider once the proxy is in use.

**Level 2: a separate Linux user owns the vault and runs the proxy.** Seats then cannot read the keys or the proxy's
environment even if told to. Everything below was run in a clean sandbox; the scripts are the same ones, only the
paths and the user change. It needs `sudo`, so do it deliberately, before the final run, not in the middle of one.

```bash
# 1. the user, its vault and its state folder
sudo useradd --system --create-home --home-dir /var/lib/kotaproxy --shell /usr/sbin/nologin kotaproxy
sudo install -d -m 700 -o kotaproxy -g kotaproxy /var/lib/kotaproxy/secrets
sudo install -d -m 750 -o kotaproxy -g kotaproxy /var/lib/kotaproxy/runs
# 2. a root-owned copy of the proxy scripts and its own venv (seats cannot edit what the proxy runs)
sudo install -d -m 755 /opt/kotaproxy/ops/keys
sudo cp -r ops/proxy /opt/kotaproxy/ops/ && sudo cp ops/keys/models.json /opt/kotaproxy/ops/keys/
sudo KOTA_HOME=/opt/kotaproxy bash /opt/kotaproxy/ops/proxy/install.sh
# 3. move the keys and the report into the new vault, then delete the old copies
sudo install -m 600 -o kotaproxy -g kotaproxy ~/kota-secrets/keys.env /var/lib/kotaproxy/secrets/keys.env
sudo install -m 600 -o kotaproxy -g kotaproxy ~/kota-secrets/key-report.json /var/lib/kotaproxy/secrets/key-report.json
shred -u ~/kota-secrets/keys.env ~/kota-secrets/key-report.json ~/kota-secrets/litellm.* 2>/dev/null || true
# 4. run everything as that user
export KP="sudo -u kotaproxy env KOTA_HOME=/opt/kotaproxy KOTA_SECRETS=/var/lib/kotaproxy/secrets KOTA_RUNS=/var/lib/kotaproxy/runs RUN_LABEL=dev"
$KP python3 /opt/kotaproxy/ops/proxy/gen_config.py
$KP bash /opt/kotaproxy/ops/proxy/start.sh
$KP bash /opt/kotaproxy/ops/proxy/status.sh
$KP python3 /opt/kotaproxy/ops/proxy/usage_report.py --md      # the logs belong to that user too
```

Checked in the sandbox with an ordinary user standing in for a seat: it could use `http://127.0.0.1:4000/v1`, and got
"Permission denied" for the vault, for the proxy's environment (`/proc/<pid>/environ`) and for the logs.
Consequences: the key probe (`ops/keys/test_keys.py`) must then also run as `kotaproxy` with `KOTA_SECRETS` set the same
way; adding a key means `sudo -u kotaproxy` editing. A seat is kept out only if your own `sudo` asks for a password; check with
`sudo -k; sudo -n true` (it must answer "a password is required"). The sandbox test ran as root, so that
part is not tested. Level 2 is optional hardening; decide it in the `P-A05` seat setup.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `start.sh`: "has mode 644" | `chmod 600 ~/kota-secrets/keys.env` and `chmod 700 ~/kota-secrets` |
| `start.sh`: "did not answer within 90 seconds" | read `~/kota-runs/proxy/proxy.log`; the first start is slow, a second try is usually fast |
| "the config refers to variables that are not in the key file" | a key was removed from `keys.env`: run `gen_config.py` again |
| `status.sh` FAIL on one Gemini name, others OK | that id is wrong or unavailable: delete it from `policy.json`, run `gen_config.py`, restart |
| a model "ANSWERED BY FALLBACK" without `--disable` | its pool is cooling down or out of quota today; see `usage_report.py --tail 20` |
| seats get 429 from the proxy | every pool of the model and its fallbacks is exhausted; this is the real daily limit |
| port 4000 busy | `KOTA_PROXY_PORT=4001 bash ops/proxy/start.sh`, and use that port in the seat config |
