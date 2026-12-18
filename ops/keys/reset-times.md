# When the free-tier limits reset

Checked on Sat 19 Dec 2026 against the providers' own pages (fetched copies, dates below). Every Dhaka time is Dhaka
local time (UTC+6, no daylight saving). **Rows marked UNVERIFIED are not stated on the cited page**; plan with the
safe assumption written beside them.

## Summary

| Provider | Pool the kit uses it for | Daily limit resets | Dhaka time of the reset | Status |
|---|---|---|---|---|
| Google Gemini (AI Studio keys) | `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite` (lead, builder) | midnight **Pacific time**, per Google project | **14:00** (Pacific standard time, from the first Sunday of November to the second Sunday of March); 13:00 in summer (daylight time) | VERIFIED |
| Cloudflare Workers AI | `@cf/openai/gpt-oss-120b` (verifier, critic) | **00:00 UTC**, per account | **06:00** | VERIFIED |
| OpenRouter (`:free` models, small tasks only) | not used for seats | UTC day, **inferred** | 06:00 | UNVERIFIED (inferred) |
| Groq (small models only) | not used for seats | not stated | unknown | UNVERIFIED |

Next resets after the date above: Cloudflare **Sat 19 Dec 06:00** and Sun 20 Dec 06:00 Dhaka; Gemini **Sat 19 Dec 14:00** and
Sun 20 Dec 14:00 Dhaka. Do not trust this table after the middle of March 2027: Pacific time moves to daylight time and the
Gemini reset becomes 13:00 Dhaka.

## Per provider

### Google Gemini

- **Daily (requests per day, RPD):** "Requests per day (RPD) quotas reset at midnight Pacific time." VERIFIED.
- **Scope:** "Rate limits are applied per project, not per API key." VERIFIED. A second key in the same Google project shares the pool; the six-project count in `ops/proxy/policy.json` only holds if the keys come from six different projects.
- **Per model:** the kit treats each model id as its own pool (3.1 and 3.5 have separate limits in the AI Studio table of 17 Dec 2026, see `ops/proxy/policy.json`). The page was read for the reset rule, not for those numbers.
- **Per minute (RPM, TPM):** the page gives per-minute limits, but what I read does not say whether the window is a fixed minute or a sliding one. UNVERIFIED. Assume sliding: after a 429, wait a full 60 seconds, not until the next clock minute. The proxy already cools a model for `cooldown_time` (120 s).
- **Source:** https://ai.google.dev/gemini-api/docs/rate-limits (copy retrieved 2 Nov 2026; the reset sentence is old and stable, but look at the page once if time allows).
- **Free tier note:** the limits that apply to a project are shown in AI Studio, Usage and limits. That table, not this page, is the number to use.

### Cloudflare Workers AI

- **Daily (Neurons):** "Our free allocation allows anyone to use a total of 10,000 Neurons per day at no charge." "All limits reset daily at 00:00 UTC." VERIFIED.
- **When exceeded:** "further operations will fail with an error." So a spent account answers with an error, not a slow answer: the proxy sees it and moves to the next key or the fallback.
- **Scope:** per account is my reading (the quoted sentence says "anyone", not "account"; the account is Cloudflare's billing unit, so two tokens of one account should share the 10,000). UNVERIFIED wording. The "12 accounts" in the planning notes only hold with 12 separate accounts.
- **Per minute:** text generation is "300 requests per minute" per the limits page; the page does not say when or how that window resets. UNVERIFIED. It is far above what a seat does (about 10 a minute), so it does not matter here.
- **Sources:** https://developers.cloudflare.com/workers-ai/platform/pricing/ (copy retrieved 18 Dec 2026), https://developers.cloudflare.com/workers-ai/platform/limits/ (copy retrieved 18 Dec 2026).

### OpenRouter (only for the small free models)

- Free (`:free`) models: 20 requests a minute; 50 a day with fewer than 10 credits bought. The daily counter is described as "Free-model requests recorded so far in the current UTC day", so the day rolls over at 00:00 UTC (06:00 Dhaka). That is an **inference**, the page gives no reset time. UNVERIFIED.
- Source: https://openrouter.ai/docs/api-reference/limits (copy retrieved 5 Nov 2026).

### Groq (only for the small models)

- The page gives no reset schedule or time zone for the free plan; it says the exact limits are in the account's limits page, and its response headers (`x-ratelimit-reset-requests`, `x-ratelimit-reset-tokens`) carry the time to the next reset for the day and the minute counter. UNVERIFIED. If it ever matters, read those headers.
- Source: https://console.groq.com/docs/rate-limits (copy retrieved 18 Dec 2026).

## What this means for the final run

- The two big pools reset at different times: Cloudflare (gpt-oss, verifier and critic) at 06:00 Dhaka, Gemini (lead and builder) at 14:00 Dhaka. gpt-oss is the scarcer pool (about 3.6M tokens a day for all accounts, see `ops/proxy/policy.json`), so a start shortly after 06:00 Dhaka gets a full gpt-oss day.
- A run that crosses a reset gets the new day's pool part-way through. `ops/keys/start-planner.py` replays this; give it what is left now and what the run needs.
- Nobody can read what is left: neither provider reports remaining quota. "Left" is the daily size minus what `usage_report.py` (this laptop's proxy only) shows, so use today's day boundary of the provider, not midnight Dhaka. Use of the same keys outside the proxy (the key probe, other tests, a teammate) is not in that number.

```bash
python3 ops/keys/start-planner.py --now 2026-12-19T03:30 --hours 6 \
    --gemini31-left 2500 --gemini31-need 1200 \
    --gemini35-left 2800 --gemini35-need 800 \
    --gptoss-left 2400000 --gptoss-need 3000000
```

(The numbers in that example are samples, not measurements.)
