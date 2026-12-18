# Seat model assignment

**Decision source:** `docs/status/gauntlet-results.md`, section 4, and the
proxy model inventory in `docs/platform/proxy.md`.

All seats use OpenCode through the local LiteLLM proxy at
`http://127.0.0.1:4000/v1`. The proxy key is a public placeholder; real keys
remain outside the repository. Effort is `none` for every seat.

| Seat | Model | Key pool | Fallbacks, in order | Gauntlet evidence and reason |
|---|---|---|---|---|
| lead | `gemini-3.5-flash-lite` | Google Gemini, 6 projects | `gemini-3.1-flash-lite`, `@cf/openai/gpt-oss-120b` | T4 2, T7 2, T6 2. Selected after the 18 Dec Band hand-off test showed it ends turns without the `gemini-3.1-flash-lite` no-reply loop. |
| builder | `gemini-3.1-flash-lite` | Google Gemini, 6 projects | `@cf/openai/gpt-oss-120b`, `gemini-3.5-flash-lite` | T1 2, T2a 2, T2 1, T3 1, T5 2. The largest available pool is assigned to the heaviest seat. |
| verifier | `@cf/openai/gpt-oss-120b` | Cloudflare Workers AI, 12 accounts | `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite` | T1 2, T2a 2, T5 2. Uses a different pool from the builder. |
| critic | `@cf/openai/gpt-oss-120b` | Cloudflare Workers AI, 12 accounts | `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite` | T4 2, T7 2. Uses a different model family from the builder. |
| specialist | `gemini-3.1-flash-lite` | Same pool as builder; no separate allocation | Same as builder | Folded into builder. This mandate is not an instruction to create a fifth heavy seat. |

## Selection notes

- Gemini is assigned to lead and builder because its pool has more daily
  capacity. The builder is expected to consume the most requests and tokens.
- Cloudflare gpt-oss is assigned to verifier and critic. It passed the
  required tool and edit-loop checks and keeps the critic in a different
  model family from the builder.
- The gpt-oss pool has a smaller daily capacity than Gemini. The proxy's
  fallback order protects seats when a pool is exhausted or a request is
  too large for the first model.
- `gemini-3.5-flash-lite` is a last fallback only. It failed T2 and its T2a
  result is tainted; it is not a primary seat assignment.
- The explicit Gemini model ids inherit the live key pool established by
  the key probe. The proxy status check remains the operational confirmation
  that each public model name answers against the real provider.

- The lead uses `gemini-3.5-flash-lite` because the 18 Dec Band test showed
  that it can finish a hand-off turn; `gemini-3.1-flash-lite` repeatedly
  called the no-reply tool instead of ending its turn.

## After the toy run

Review `proxy-usage.jsonl` and the usage report. Check whether the shared
Gemini pool is sufficient for lead and builder, and whether verifier or
critic frequently fall back from Cloudflare. Revisit the assignment only
with observed usage and fresh gauntlet evidence.
