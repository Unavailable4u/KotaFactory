# Key report (redacted)

Generated 2026-12-16 21:22 UTC (2026-12-17 03:22 Dhaka) by `ops/keys/test_keys.py`. Key **names** only: no values, no account ids.

Mode: full. Size ladder: 2000, 6000, 12000, 30000 tokens. Keys loaded: 48.

Every figure marked *estimate* is derived, not measured. Daily limits are not visible in response headers, so they come from provider documentation (see `ops/keys/models.json`) or `ops/keys/limits-override.json`.

## Capacity table

| Provider | Model | Live keys / tested | Independent pools | Largest request accepted | Tool call | Per-minute limit seen | Tokens per day, all live keys (estimate) | Basis |
|---|---|---:|---:|---:|---|---|---|---|
| groq | `openai/gpt-oss-120b` | 17 / 17 | 17 | 5k | yes | 8,000 | 3.4M | 200,000 tokens per day per organisation, 17 pool(s) seen in headers |
| groq | `openai/gpt-oss-20b` | 17 / 17 | 17 | 5k | yes | 8,000 | 3.4M | 200,000 tokens per day per organisation, 17 pool(s) seen in headers |
| groq | `qwen/qwen3.8-27b` | 17 / 17 | 17 | 5k | yes | 8,000 | 3.4M | 200,000 tokens per day per organisation, 17 pool(s) seen in headers |
| groq | `llama-3.3-70b-versatile` | 0 / 1 | unknown | none | not tested | not shown | 0 | no live key |
| cloudflare | `@cf/openai/gpt-oss-120b` | 12 / 12 | 12 | 23k | yes | not shown | 3.6M | 10,000 Neurons per day per account, 95% input / 5% output, 12 account(s) |
| cloudflare | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | 12 / 12 | 12 | 9k | yes | not shown | 3.4M | 10,000 Neurons per day per account, 95% input / 5% output, 12 account(s) |
| cloudflare | `@cf/qwen/qwen2.5-coder-32b-instruct` | 12 / 12 | 12 | 23k | no | not shown | unknown | unknown: read the limits in the provider console and fill in limits-override.json |
| gemini | `gemini-flash-latest` | 5 / 6 | unknown | 23k | yes | not shown | unknown | unknown: read the limits in the provider console and fill in limits-override.json |
| gemini | `gemini-flash-lite-latest` | 6 / 6 | unknown | 23k | yes | not shown | unknown | unknown: read the limits in the provider console and fill in limits-override.json |
| gemini | `gemini-3.8-flash` | 6 / 6 | unknown | 5k | yes | not shown | unknown | unknown: read the limits in the provider console and fill in limits-override.json |
| openrouter | `openai/gpt-oss-120b:free` | 0 / 1 | unknown | none | not tested | not shown | 0 | no live key |
| openrouter | `qwen/qwen3-coder:free` | 0 / 1 | unknown | none | not tested | not shown | 0 | no live key |

An agent request is usually 10k to 40k tokens. A model whose largest accepted request is below that cannot carry an agent, however many keys are alive.

## groq: per-key results

| Key | Model | Result | Latency (ms) | Note |
|---|---|---|---:|---|
| `SGA_GROQ_1` | `openai/gpt-oss-120b` | ok | 884 |  |
| `SGA_GROQ_2` | `openai/gpt-oss-120b` | ok | 823 |  |
| `SGA_GROQ_3` | `openai/gpt-oss-120b` | ok | 710 |  |
| `GROQ_API_KEY` | `openai/gpt-oss-120b` | ok | 617 |  |
| `GROQ_API_KEY_6` | `openai/gpt-oss-120b` | ok | 514 |  |
| `GROQ_API_KEY_7` | `openai/gpt-oss-120b` | ok | 511 |  |
| `GROQ_API_KEY_8` | `openai/gpt-oss-120b` | ok | 512 |  |
| `GROQ_API_KEY_9` | `openai/gpt-oss-120b` | ok | 616 |  |
| `GROQ_RESERVE_1` | `openai/gpt-oss-120b` | ok | 513 |  |
| `GROQ_RESERVE_2` | `openai/gpt-oss-120b` | ok | 524 |  |
| `GROQ_API_KEY_10` | `openai/gpt-oss-120b` | ok | 705 |  |
| `GROQ_API_KEY_11` | `openai/gpt-oss-120b` | ok | 217 |  |
| `GROQ_API_KEY_12` | `openai/gpt-oss-120b` | ok | 611 |  |
| `GROQ_API_KEY_13` | `openai/gpt-oss-120b` | ok | 654 |  |
| `GROQ_API_KEY_14` | `openai/gpt-oss-120b` | ok | 618 |  |
| `EO_INSPECTOR_GROQ_KEY_1` | `openai/gpt-oss-120b` | ok | 567 |  |
| `EO_INSPECTOR_GROQ_KEY_2` | `openai/gpt-oss-120b` | ok | 414 |  |
| `SGA_GROQ_1` | `openai/gpt-oss-20b` | ok | 594 |  |
| `SGA_GROQ_2` | `openai/gpt-oss-20b` | ok | 534 |  |
| `SGA_GROQ_3` | `openai/gpt-oss-20b` | ok | 608 |  |
| `GROQ_API_KEY` | `openai/gpt-oss-20b` | ok | 622 |  |
| `GROQ_API_KEY_6` | `openai/gpt-oss-20b` | ok | 617 |  |
| `GROQ_API_KEY_7` | `openai/gpt-oss-20b` | ok | 617 |  |
| `GROQ_API_KEY_8` | `openai/gpt-oss-20b` | ok | 1021 |  |
| `GROQ_API_KEY_9` | `openai/gpt-oss-20b` | ok | 508 |  |
| `GROQ_RESERVE_1` | `openai/gpt-oss-20b` | ok | 850 |  |
| `GROQ_RESERVE_2` | `openai/gpt-oss-20b` | ok | 385 |  |
| `GROQ_API_KEY_10` | `openai/gpt-oss-20b` | ok | 507 |  |
| `GROQ_API_KEY_11` | `openai/gpt-oss-20b` | ok | 920 |  |
| `GROQ_API_KEY_12` | `openai/gpt-oss-20b` | ok | 613 |  |
| `GROQ_API_KEY_13` | `openai/gpt-oss-20b` | ok | 627 |  |
| `GROQ_API_KEY_14` | `openai/gpt-oss-20b` | ok | 714 |  |
| `EO_INSPECTOR_GROQ_KEY_1` | `openai/gpt-oss-20b` | ok | 1319 |  |
| `EO_INSPECTOR_GROQ_KEY_2` | `openai/gpt-oss-20b` | ok | 716 |  |
| `SGA_GROQ_1` | `qwen/qwen3.8-27b` | ok | 204 |  |
| `SGA_GROQ_2` | `qwen/qwen3.8-27b` | ok | 301 |  |
| `SGA_GROQ_3` | `qwen/qwen3.8-27b` | ok | 311 |  |
| `GROQ_API_KEY` | `qwen/qwen3.8-27b` | ok | 512 |  |
| `GROQ_API_KEY_6` | `qwen/qwen3.8-27b` | ok | 174 |  |
| `GROQ_API_KEY_7` | `qwen/qwen3.8-27b` | ok | 343 |  |
| `GROQ_API_KEY_8` | `qwen/qwen3.8-27b` | ok | 172 |  |
| `GROQ_API_KEY_9` | `qwen/qwen3.8-27b` | ok | 548 |  |
| `GROQ_RESERVE_1` | `qwen/qwen3.8-27b` | ok | 264 |  |
| `GROQ_RESERVE_2` | `qwen/qwen3.8-27b` | ok | 455 |  |
| `GROQ_API_KEY_10` | `qwen/qwen3.8-27b` | ok | 209 |  |
| `GROQ_API_KEY_11` | `qwen/qwen3.8-27b` | ok | 420 |  |
| `GROQ_API_KEY_12` | `qwen/qwen3.8-27b` | ok | 505 |  |
| `GROQ_API_KEY_13` | `qwen/qwen3.8-27b` | ok | 316 |  |
| `GROQ_API_KEY_14` | `qwen/qwen3.8-27b` | ok | 316 |  |
| `EO_INSPECTOR_GROQ_KEY_1` | `qwen/qwen3.8-27b` | ok | 498 |  |
| `EO_INSPECTOR_GROQ_KEY_2` | `qwen/qwen3.8-27b` | ok | 347 |  |
| `SGA_GROQ_1` | `llama-3.3-70b-versatile` | model_missing | 207 | The model `llama-3.3-70b-versatile` does not exist or you do not have access to it. |

### groq: size probe

| Key | Model | Target tokens | Result | Prompt tokens counted | Note |
|---|---|---:|---|---:|---|
| `SGA_GROQ_1` | `openai/gpt-oss-120b` | 2000 | ok | 1603 |  |
| `SGA_GROQ_1` | `openai/gpt-oss-120b` | 6000 | ok | 4645 |  |
| `SGA_GROQ_1` | `openai/gpt-oss-120b` | 12000 | too_large |  | Request too large for model `openai/gpt-oss-120b` in organization `org_01kwq9kzb0f1trcx5g173qmt7q` service tier `on_demand` on tokens per minute (TPM): Limit 8000, Requested 9247, please reduce your message size and try again. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/… |
| `SGA_GROQ_1` | `openai/gpt-oss-20b` | 2000 | ok | 1603 |  |
| `SGA_GROQ_1` | `openai/gpt-oss-20b` | 6000 | ok | 4645 |  |
| `SGA_GROQ_1` | `openai/gpt-oss-20b` | 12000 | too_large |  | Request too large for model `openai/gpt-oss-20b` in organization `org_01kwq9kzb0f1trcx5g173qmt7q` service tier `on_demand` on tokens per minute (TPM): Limit 8000, Requested 9201, please reduce your message size and try again. Need more tokens? Upgrade to Dev Tier today at https://console.groq.com/s… |
| `SGA_GROQ_1` | `qwen/qwen3.8-27b` | 2000 | ok | 1546 |  |
| `SGA_GROQ_1` | `qwen/qwen3.8-27b` | 6000 | ok | 4588 |  |
| `SGA_GROQ_1` | `qwen/qwen3.8-27b` | 12000 | too_large |  | Request too large for model `qwen/qwen3.8-27b` in organization `org_01kwq9kzb0f1trcx5g173qmt7q` service tier `on_demand` on input tokens per minute (ITPM): Limit 7000, Requested 9126, please reduce your message size and try again. Need more tokens? Upgrade to Dev Tier today at https://console.groq.… |

## cloudflare: per-key results

| Key | Model | Result | Latency (ms) | Note |
|---|---|---|---:|---|
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/openai/gpt-oss-120b` | ok | 2008 |  |
| `CF_SCANNER_RESERVE_2_API_TOKEN` | `@cf/openai/gpt-oss-120b` | ok | 1628 |  |
| `CF_SCANNER_RESERVE_3_API_TOKEN` | `@cf/openai/gpt-oss-120b` | ok | 1226 |  |
| `CLOUDFLARE_API_KEY_1` | `@cf/openai/gpt-oss-120b` | ok | 1632 |  |
| `CLOUDFLARE_API_KEY_2` | `@cf/openai/gpt-oss-120b` | ok | 831 |  |
| `CLOUDFLARE_API_KEY_3` | `@cf/openai/gpt-oss-120b` | ok | 1009 |  |
| `CLOUDFLARE_API_KEY_4` | `@cf/openai/gpt-oss-120b` | ok | 1230 |  |
| `CLOUDFLARE_API_KEY_5` | `@cf/openai/gpt-oss-120b` | ok | 655 |  |
| `CLOUDFLARE_API_KEY_6` | `@cf/openai/gpt-oss-120b` | ok | 1283 |  |
| `CLOUDFLARE_API_KEY_7` | `@cf/openai/gpt-oss-120b` | ok | 841 |  |
| `CLOUDFLARE_API_KEY_8` | `@cf/openai/gpt-oss-120b` | ok | 1274 |  |
| `EO_PANEL_CLOUDFLARE_API_TOKEN` | `@cf/openai/gpt-oss-120b` | ok | 963 |  |
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | ok | 981 |  |
| `CF_SCANNER_RESERVE_2_API_TOKEN` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | ok | 918 |  |
| `CF_SCANNER_RESERVE_3_API_TOKEN` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | ok | 717 |  |
| `CLOUDFLARE_API_KEY_1` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | ok | 717 |  |
| `CLOUDFLARE_API_KEY_2` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | ok | 2039 |  |
| `CLOUDFLARE_API_KEY_3` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | ok | 615 |  |
| `CLOUDFLARE_API_KEY_4` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | ok | 718 |  |
| `CLOUDFLARE_API_KEY_5` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | ok | 614 |  |
| `CLOUDFLARE_API_KEY_6` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | ok | 609 |  |
| `CLOUDFLARE_API_KEY_7` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | ok | 622 |  |
| `CLOUDFLARE_API_KEY_8` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | ok | 647 |  |
| `EO_PANEL_CLOUDFLARE_API_TOKEN` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | ok | 784 |  |
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/qwen/qwen2.5-coder-32b-instruct` | ok | 1002 |  |
| `CF_SCANNER_RESERVE_2_API_TOKEN` | `@cf/qwen/qwen2.5-coder-32b-instruct` | ok | 632 |  |
| `CF_SCANNER_RESERVE_3_API_TOKEN` | `@cf/qwen/qwen2.5-coder-32b-instruct` | ok | 503 |  |
| `CLOUDFLARE_API_KEY_1` | `@cf/qwen/qwen2.5-coder-32b-instruct` | ok | 837 |  |
| `CLOUDFLARE_API_KEY_2` | `@cf/qwen/qwen2.5-coder-32b-instruct` | ok | 707 |  |
| `CLOUDFLARE_API_KEY_3` | `@cf/qwen/qwen2.5-coder-32b-instruct` | ok | 413 |  |
| `CLOUDFLARE_API_KEY_4` | `@cf/qwen/qwen2.5-coder-32b-instruct` | ok | 927 |  |
| `CLOUDFLARE_API_KEY_5` | `@cf/qwen/qwen2.5-coder-32b-instruct` | ok | 611 |  |
| `CLOUDFLARE_API_KEY_6` | `@cf/qwen/qwen2.5-coder-32b-instruct` | ok | 945 |  |
| `CLOUDFLARE_API_KEY_7` | `@cf/qwen/qwen2.5-coder-32b-instruct` | ok | 684 |  |
| `CLOUDFLARE_API_KEY_8` | `@cf/qwen/qwen2.5-coder-32b-instruct` | ok | 528 |  |
| `EO_PANEL_CLOUDFLARE_API_TOKEN` | `@cf/qwen/qwen2.5-coder-32b-instruct` | ok | 701 |  |

### cloudflare: size probe

| Key | Model | Target tokens | Result | Prompt tokens counted | Note |
|---|---|---:|---|---:|---|
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/openai/gpt-oss-120b` | 2000 | ok | 1596 |  |
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/openai/gpt-oss-120b` | 6000 | ok | 4638 |  |
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/openai/gpt-oss-120b` | 12000 | ok | 9176 |  |
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/openai/gpt-oss-120b` | 30000 | ok | 22807 |  |
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | 2000 | ok | 1564 |  |
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | 6000 | ok | 4606 |  |
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | 12000 | ok | 9144 |  |
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | 30000 | too_large |  | AiError: Ai: The estimated number of input and maximum output tokens (30056) exceeded this model context window limit (24000). (7ae50100-b1da-4f67-8783-a41d6c82bcdf) |
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/qwen/qwen2.5-coder-32b-instruct` | 2000 | ok | 1542 |  |
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/qwen/qwen2.5-coder-32b-instruct` | 6000 | ok | 4584 |  |
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/qwen/qwen2.5-coder-32b-instruct` | 12000 | ok | 9122 |  |
| `CF_SCANNER_RESERVE_1_API_TOKEN` | `@cf/qwen/qwen2.5-coder-32b-instruct` | 30000 | ok | 22753 |  |

## gemini: per-key results

| Key | Model | Result | Latency (ms) | Note |
|---|---|---|---:|---|
| `GEMINI_API_KEY_1` | `gemini-flash-latest` | ok | 77842 | (waited 3.5 s) |
| `GEMINI_API_KEY_3` | `gemini-flash-latest` | timeout | 90704 | TimeoutError: The read operation timed out (waited 10.0 s) |
| `GEMINI_API_KEY_4` | `gemini-flash-latest` | ok | 5611 | (waited 3.5 s) |
| `GEMINI_API_KEY_10` | `gemini-flash-latest` | ok | 11294 |  |
| `GEMINI_API_KEY_11` | `gemini-flash-latest` | ok | 20459 |  |
| `GEMINI_API_KEY_12` | `gemini-flash-latest` | ok | 25760 |  |
| `GEMINI_API_KEY_1` | `gemini-flash-lite-latest` | ok | 3079 |  |
| `GEMINI_API_KEY_3` | `gemini-flash-lite-latest` | ok | 1244 |  |
| `GEMINI_API_KEY_4` | `gemini-flash-lite-latest` | ok | 1949 |  |
| `GEMINI_API_KEY_10` | `gemini-flash-lite-latest` | ok | 2970 |  |
| `GEMINI_API_KEY_11` | `gemini-flash-lite-latest` | ok | 1537 |  |
| `GEMINI_API_KEY_12` | `gemini-flash-lite-latest` | ok | 1824 |  |
| `GEMINI_API_KEY_1` | `gemini-3.8-flash` | ok | 9136 | (waited 3.5 s) |
| `GEMINI_API_KEY_3` | `gemini-3.8-flash` | ok | 32453 |  |
| `GEMINI_API_KEY_4` | `gemini-3.8-flash` | ok | 17306 |  |
| `GEMINI_API_KEY_10` | `gemini-3.8-flash` | ok | 42055 |  |
| `GEMINI_API_KEY_11` | `gemini-3.8-flash` | ok | 3673 |  |
| `GEMINI_API_KEY_12` | `gemini-3.8-flash` | ok | 5295 |  |

### gemini: size probe

| Key | Model | Target tokens | Result | Prompt tokens counted | Note |
|---|---|---:|---|---:|---|
| `GEMINI_API_KEY_1` | `gemini-flash-latest` | 2000 | ok | 1531 |  |
| `GEMINI_API_KEY_1` | `gemini-flash-latest` | 6000 | ok | 4573 |  |
| `GEMINI_API_KEY_1` | `gemini-flash-latest` | 12000 | ok | 9111 |  |
| `GEMINI_API_KEY_1` | `gemini-flash-latest` | 30000 | ok | 22742 |  |
| `GEMINI_API_KEY_1` | `gemini-flash-lite-latest` | 2000 | ok | 1531 |  |
| `GEMINI_API_KEY_1` | `gemini-flash-lite-latest` | 6000 | ok | 4573 |  |
| `GEMINI_API_KEY_1` | `gemini-flash-lite-latest` | 12000 | ok | 9111 |  |
| `GEMINI_API_KEY_1` | `gemini-flash-lite-latest` | 30000 | ok | 22742 |  |
| `GEMINI_API_KEY_1` | `gemini-3.8-flash` | 2000 | ok | 1531 |  |
| `GEMINI_API_KEY_1` | `gemini-3.8-flash` | 6000 | ok | 4573 |  |
| `GEMINI_API_KEY_1` | `gemini-3.8-flash` | 12000 | timeout |  | TimeoutError: The read operation timed out |

## openrouter: per-key results

| Key | Model | Result | Latency (ms) | Note |
|---|---|---|---:|---|
| `OPENROUTER_API_KEY_4` | `openai/gpt-oss-120b:free` | model_missing | 801 | This model is unavailable for free. The paid version is available now - use this slug instead: openai/gpt-oss-120b |
| `OPENROUTER_API_KEY_4` | `qwen/qwen3-coder:free` | model_missing | 287 | This model is unavailable for free. The paid version is available now - use this slug instead: qwen/qwen3-coder |

## Gemini retest of the names that had a zero quota

| Key | Model | Result | Quota limit value seen | Still zero |
|---|---|---|---:|---|
| `GEMINI_API_KEY_2` | `gemini-flash-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_2` | `gemini-flash-lite-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_5` | `gemini-flash-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_5` | `gemini-flash-lite-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_6` | `gemini-flash-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_6` | `gemini-flash-lite-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_7` | `gemini-flash-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_7` | `gemini-flash-lite-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_8` | `gemini-flash-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_8` | `gemini-flash-lite-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_9` | `gemini-flash-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_9` | `gemini-flash-lite-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_13` | `gemini-flash-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_13` | `gemini-flash-lite-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_14` | `gemini-flash-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_14` | `gemini-flash-lite-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_15` | `gemini-flash-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_15` | `gemini-flash-lite-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_16` | `gemini-flash-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_16` | `gemini-flash-lite-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_17` | `gemini-flash-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_17` | `gemini-flash-lite-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_18` | `gemini-flash-latest` | no_quota | 0 | yes |
| `GEMINI_API_KEY_18` | `gemini-flash-lite-latest` | no_quota | 0 | yes |

## How to read this

- `ok`: the request worked. `auth`: the key is rejected. `blocked`: the provider blocked inference on the account. `payment`: credit needed. `no_quota`: the project has a zero quota for this model. `rate_limit`: a per-minute limit; the probe waited and retried. `daily_limit`: the day's allowance is used up. `too_large`: the request exceeded a size or per-minute token limit. `model_missing`: this model id does not exist for the key. `server` and `network`: provider or connection trouble, not a verdict on the key.
- Keys of one organisation or project share limits. Counting live keys over-states capacity; use the *Independent pools* column.
- Free tiers can change daily. Re-run with `--quick` on the morning of the final run.

