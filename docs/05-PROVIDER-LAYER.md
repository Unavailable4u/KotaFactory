# 05. Provider layer: our real keys and how seats will use them

## Key test result (MiniMe `scripts/test_all_keys.py`, 15 Dec 2026)

Only a one-word "ping" was sent. **A pass proves the key is alive, not that it can carry an agent.**

| Provider | Keys tested | Working | Not working, and why |
|---|---:|---:|---|
| Groq | 17 | **17** | none |
| Cloudflare Workers AI | 12 | **12** | none |
| Gemini | 18 | **6** (`GEMINI_API_KEY_1, 3, 4, 10, 11, 12`) | 12 returned 429 with `quota_limit_value: 0` (`GEMINI_API_KEY_2, 5, 6, 7, 8, 9, 13, 14, 15, 16, 17, 18`) |
| OpenRouter | 13 | **1** (`OPENROUTER_API_KEY_4`) | 12 returned 403 "Inference is blocked on this account" |
| Hugging Face | 10 | 0 | 402: needs prepaid credits or PRO |
| Mistral | 10 | 0 | 402: needs a subscription |
| **Total** | **80** | **36** | |

How to read the failures:

- **Gemini 429 with limit value 0** means *no quota is allocated* to that project for that metric and region (here `asia-southeast1`). It is not "too many requests". Retest those 12 with a different model before writing them off (patch `P-A02`).
- **OpenRouter 403 "inference blocked"** is an account-level block by the provider. Do **not** open new accounts to get around it; that is exactly the kind of evasion that gets accounts banned. Treat OpenRouter as one key at most.
- Hugging Face and Mistral are out unless we pay.

Working key names (whitelist for the vault; **names only**):

- Groq (17): `EO_INSPECTOR_GROQ_KEY_1`, `EO_INSPECTOR_GROQ_KEY_2`, `GROQ_API_KEY`, `GROQ_API_KEY_6` to `GROQ_API_KEY_14`, `GROQ_RESERVE_1`, `GROQ_RESERVE_2`, `SGA_GROQ_1` to `SGA_GROQ_3`.
- Cloudflare (12 account-id and token pairs): `CF_SCANNER_RESERVE_1..3` (`_ACCOUNT_ID` and `_API_TOKEN`), `CLOUDFLARE_ACCOUNT_ID_1..8` with `CLOUDFLARE_API_KEY_1..8`, `EO_PANEL_CLOUDFLARE_ACCOUNT_ID` with `EO_PANEL_CLOUDFLARE_API_TOKEN`.
- Gemini (6): `GEMINI_API_KEY_1`, `_3`, `_4`, `_10`, `_11`, `_12`.
- OpenRouter (1): `OPENROUTER_API_KEY_4`.

## The big risk: can a free tier carry a coding agent?

An agent harness resends its system prompt, tool definitions and the growing conversation on
every step, so single requests can be **10k to 40k tokens**. Free tiers often cap **tokens per
minute** and **tokens per day** per key or per organisation. From memory (to be verified in
each provider's console, they change): Groq's free plan for the 120B open model allows
roughly 8k tokens per minute and about 200k per day. If that is still true, a single agent
request can exceed the per-minute cap and be rejected outright, and 17 keys would give only
a few million tokens per day in total, against my rough estimate of **tens of millions** for
a full four-stage run.

So **we measure before we commit** (patch `P-A02` size probe, `P-A04` gauntlet) and decide at
**Gate G1** (`docs/09-DECISIONS-AND-RISKS.md`). Possible outcomes: free pool is enough; free
pool for most seats plus a few dollars for the builder only; or scope the run to stages 1 and 2.

## Design

```text
seats (OpenCode, in WSL2)  --->  LiteLLM proxy 127.0.0.1:4000  --->  Groq pool / Cloudflare pool / Gemini pool / OpenRouter
        |                              |
        |                              +- rotates keys, cools down a key after 429, falls back to another provider
        +- sees one stable address and a placeholder key; never a real key
```

- Config and keys live in `~/kota-secrets/` (mode 700), **outside** every repository and outside anything a seat can read. Ideally seats run as a different Linux user or the proxy runs on the Windows side.
- Name proxy models after the **real model ids** so the `Model:` line in each mandate is truthful. Declare fallbacks in a `Fallbacks:` line and in `FACTORY.md`.
- The proxy placeholder key must **not** look like a key: use `local-seat-key`, never an `sk-` prefix.
- Tell seats never to print environment variables. A line in `room.json` that assigns a value to a name ending in KEY or TOKEN fails `harness check`.
- Log request metadata only (model, token counts, status, latency), never prompts or keys.

## Terms-of-service note

Using several keys on accounts we legitimately own is normal. Creating extra accounts to
dodge a provider's limits is often prohibited and can get **every** account banned in the
middle of the final run, when we cannot rerun. Do not create accounts for this. Free tiers
may also use prompts to improve products; never put secrets in a prompt.

## Daily reset times (Dhaka, UTC+6)

Many providers reset at 00:00 UTC (06:00 Dhaka) or at midnight Pacific (about 14:00 Dhaka in
winter). Verify each one in its console (patch `P-A13`) and start the final run just after the
pool that matters resets.

## Seat assignment: provisional until the gauntlet

| Seat | Needs | First guess |
|---|---|---|
| lead | long context, planning | strongest long-context model that passed the gauntlet |
| builder | tool reliability, code quality | best coder that passed (an open 120B-class model on Groq is the first try) |
| verifier | reliability, patience | a different key pool from the builder |
| critic | different blind spot | a different model family from the builder |
| specialist (optional) | builder-grade | same as builder, only if limits allow |
