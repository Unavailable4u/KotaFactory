# Usage report: how to get the numbers for FACTORY.md

`python -m harness usage` reads only Claude Code and Codex logs, so it sees nothing of OpenCode seats. The numbers for
`FACTORY.md` (model, tokens, time, spend, hardware) come from the local proxy's own log instead.

## After the run

```bash
python3 ops/run/usage-report.py final-01
```

It reads `~/kota-runs/final-01/proxy-usage.jsonl` and `run.json`, prints the report, and writes `usage-report.md` and
`usage-report.json` into the run folder (not into the result repository). Open `usage-report.md` and copy the part
under **Paste into FACTORY.md**: a models table, a time and rate table, and a hardware line.

| In the report | Meaning |
|---|---|
| Attempts ok / Errors / 429 | One log line is one upstream request. A request that falls back or retries counts several times |
| Prompt / Completion tokens | The provider's own counts, on the attempts that succeeded. Failed attempts have none |
| Wall-clock window | First to last request in the log, not the length of the judged run if the proxy ran longer |
| Attempts per hour | Attempts divided by the window |
| Fallbacks (details section) | **Estimated**: an ok line for model B within 10 seconds after an error line for model A counts as `A -> B`. Concurrent seats can make the pairing off by a few |
| Spend | `0.00 USD` unless the model is listed in `ops/run/prices.json` (empty: all keys are free tier) |
| Hardware | What WSL sees. Replace it with the laptop's real model and memory from Windows |

## Things to check before pasting

- The proxy ran with `RUN_LABEL=final-01` for the whole run. If it was started under another label, the log is in another
  folder and the report says "nothing to report".
- "attempts older than the run folder" in the notes means probes and tests with the same label are in the numbers. They are real
  usage, so they stay in; say so in `FACTORY.md` if it matters.
- "successful attempts carried no token counts" means the token total is a lower bound. Say "at least".
- Requests that bypassed the proxy are not in the log. The seat config has `enabled_providers: ["kota"]` to prevent that; the
  numbers here are only as complete as that rule.
- `usage.json` for the submission: the harness's `usage` command finds nothing for OpenCode, so the file is empty or absent. Write
  one sentence in `FACTORY.md` ("seats ran on OpenCode; usage is measured by the local proxy, see the table") and ask on Discord if
  an empty `usage.json` is accepted (docs/10-DISCORD-QUESTIONS.md, question 4).

## Per seat: why the report is per model

The log has no seat name, so the report is per model. This is nearly per seat: lead is the only seat on
`gemini-3.5-flash-lite`, builder (and specialist) the only ones on `gemini-3.1-flash-lite`; only verifier and critic share
`@cf/openai/gpt-oss-120b`. The seats column comes from the `Model:` lines of the mandates in the result repository.

**The cheap option for a seat field** (investigated, not installed, not tested):

1. In the seat config template, give the `kota` provider a header: `"options": { "baseURL": ..., "apiKey": ..., "headers": { "x-kota-seat": "@@SEAT@@" } }`, and make `render-opencode-config.sh` fill `@@SEAT@@` with the seat name (about 5 lines).
2. In `ops/proxy/kota_usage.py`, add to `_fields`: `row["seat"] = ((params.get("metadata") or {}).get("headers") or {}).get("x-kota-seat")` (about 3 lines).
3. `usage-report.py` already prints a per-seat table when the lines carry `seat`.

Why it is not in this patch: it changes the proxy callback, the seat template and the render script, none of which belong to
this patch's allowed paths; the sandbox has no LiteLLM to test where the incoming header lands in the callback's `kwargs`
(my belief: `litellm_params.metadata.headers`, **unverified**); and OpenCode's provider `options.headers` was not tested
against 1.19.6. Changing seat configs and the callback just before the judged run is a risk with no reward the rules ask for
(they ask for model, tokens, time and spend, not per seat). If wanted later: make a patch, test it with one request on a toy run,
check `tail -1 ~/kota-runs/<label>/proxy-usage.jsonl` shows a `seat` value, and only then use it.
