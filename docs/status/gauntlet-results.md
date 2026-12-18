# Gauntlet results and seat assignment

Fill this in after running the tests in `docs/status/gauntlet-howto.md`. Commit it. It is the input to Gate G1
(`docs/09-DECISIONS-AND-RISKS.md`) and to patch P-B07 (the `Model:` and `Fallbacks:` lines in the mandates).

Run date: 2026-12-17   Proxy models at the time: `@cf/openai/gpt-oss-120b`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`

## 1. Results table

Scores are 0 to 2 (2 pass, 1 weak, 0 fail), `-` = not run, `*` = tainted (part of the test was answered by a fallback
model; rerun before relying on it). Paste the automatic columns from
`python3 ops/gauntlet/summarize.py`, then add T2, T3 and T6 by hand.

| Model | T1 tool call | T2a loop (auto) | T4 context | T5 rate | T7 memory | T2 loop in OpenCode | T3 in Band | T6 hand-off | Result file | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| `@cf/openai/gpt-oss-120b` | 2 | 2 | 2 | 2 | 2 | 1 | 1 | - | | T4 31 s. T2: green, tests untouched, about 11 tool calls, 2 of them malformed `bash` calls (with a `timeout` argument), recovered. 6.4k to 8.4k prompt tokens per step. T3 (Band): green, tests untouched, 10 tool calls (score 1: more than 8), 12 requests in 43 s, all answered by gpt-oss itself (no fallback, no errors), prompts of 17.5k to 19.4k tokens accepted, no permission card, the seat answered in the room. T6 not run: only the lead seat needs it. |
| `gemini-3.5-flash-lite` | 2 | 2* | 2 | 2 | 2 | 0 | - | 2† | | T4 2 s. T2a tainted on both runs: one request got HTTP 500 and was answered by `gemini-3.1-flash-lite`. T2: 5 OpenCode runs, all ended on an empty reply; tests green in 3, red in 2. Last 3 runs ended with `MALFORMED_RESPONSE` (2) and an empty `STOP` (1). Scored 0; moved to last in the fallback order. T3 and T6 not run. |
| `gemini-3.1-flash-lite` | 2 | 2 | 2 | 2 | 2 | 1 | 1 | 2 | | T4 4 s. The first T7 run scored 0 on a 180 s request timeout; the rerun scored 2. T2: green, tests untouched, tests run after every change, 10 tool calls (3 were todo list updates), none malformed. T3 (Band): green, tests untouched, 13 tool calls (score 1: more than 8), 11 requests in 24 s, no errors, no fallback, prompts of 21.2k to 23.5k tokens; no permission card reported. T6 (alpha and beta in Band, same model): the `@beta` message, the `@alpha` reply and the final report all arrived in the room, no human message after the task, 2 minutes in total; 33 requests (26 tool calls over both seats), all answered by this model, no errors, prompts of 21.2k to 25.5k tokens; 2 requests ended empty (0 completion tokens) and the run still finished. |

† T6 for `gemini-3.5-flash-lite` was run on 18 Dec 2026 in the lead role with the real seats (builder
`gemini-3.1-flash-lite`), not as two seats of one model. First attempt 0 (the builder's report was lost, see
`docs/platform/band-seat-setup.md` section 9), retest with the `band send` rule 2 (about a minute, files and tests green).

Raw numbers worth copying into the notes column (they go into `FACTORY.md` later): T4 obligations correct out of
40, T5 median latency, number of requests the T2 run needed, which tests were tainted and why.

Reading the columns: **T1 and T2a/T2** decide whether a model may write or verify code at all. **T4 and T7** decide
whether it can plan and hand off from a long, rule-heavy conversation. **T5** says whether it survives five seats
talking at once. **T3 and T6** say whether it works in the room.

## 2. Decision rubric per seat

A model qualifies for a seat when every "must" in its row is met. Models are ranked inside a seat by the sum of the
listed columns, then by T5, then by whichever pool has the most free capacity today.

| Seat | Must | Prefer | Out if |
|---|---|---|---|
| lead (plans, routes, accepts) | T4 at least 1, T7 = 2, T6 at least 1 | T4 = 2; long context window | T7 below 2: it forgets its own rules |
| builder (writes the code) | T1 = 2, T2a and T2 both at least 1, T3 at least 1, T5 at least 1 | T2 = 2 with few tool calls | T1 or T2 or T2a = 0 |
| verifier (tests, runs the checks) | T1 = 2, T2a at least 1, T5 at least 1 | its own key pool, different from the builder's | T1 or T2a = 0 |
| critic (reviews and attacks) | T4 at least 1, T7 at least 1 | a different model family from the builder | T7 = 0 |
| specialist (optional, one module) | the builder's "must" row | only if daily limits allow another heavy seat | as builder |

Families available today: Google Gemini (two ids) and the open gpt-oss model on Cloudflare. Builder and critic
must come from different families, so one of them is gpt-oss and the other is Gemini.

Daily capacity still applies: `@cf/openai/gpt-oss-120b` allows about 15 steps of 20,000 tokens per account per
day (12 accounts), and each Gemini id allows 500 requests per project per day (6 projects). A seat that would use
more than its pool holds in a run needs a fallback, written in its `Fallbacks:` line.

## 3. Gate G1 (can free models carry agents?)

Tick one, after the table is filled. This follows the playbook's section 4.4.

- [x] At least one model scores 2 on T1 and at least 1 on T2a and T2 -> build the free-pool plan and continue.
- [ ] Only mid-quality models (T1 = 2 but T2 or T2a = 1 everywhere) -> free pool for lead, critic and specialist;
      put a paid cheap model on the builder if possible; fold the specialist into the builder (four seats).
- [ ] No model passes T1 and T2a -> stop. Decide on a few dollars of credit or ask the organizers whether credits exist.

Status 2026-12-17: `@cf/openai/gpt-oss-120b` and `gemini-3.1-flash-lite` meet the condition of the first box (T1 = 2, T2a = 2, T2 = 1, T3 = 1). The box is ticked; the decision line below is for both of us to fill in.

Decision: ______________________   Decided by: __________   Date and time: __________

Reasons (two or three lines, with the numbers that decided it):

- Two models pass tool calling and the edit loop through the proxy and inside Band (T1 = 2, T2a = 2, T2 = 1, T3 = 1), with prompts of 17k to 25k tokens accepted and no error in the 12-request and 33-request Band runs. `gemini-3.1-flash-lite` also passed the two-seat hand-off (T6 = 2).
- Capacity is the limit, not quality: `@cf/openai/gpt-oss-120b` holds about 3.6M tokens a day (12 accounts), roughly 180 steps of 20k tokens, and one T3 run used 12 of them. The Gemini pools are larger (500 requests a day per project, 6 projects, two ids), so the heaviest seats go there.
- `gemini-3.5-flash-lite` failed T2 (0), so it takes no builder or verifier seat. Since 18 Dec 2026 it is the lead's model: the lead's row needs no T2, and `gemini-3.1-flash-lite` kept calling Band's no-reply tool in a loop in the lead seat (`docs/platform/band-seat-setup.md`, section 8), where `gemini-3.5-flash-lite` ended its turns.

## 4. Seat-to-model assignment

Write the **exact public model names** from the proxy. These are the lines P-B07 copies into the mandates.
The `Fallbacks:` line lists the models the proxy tries when the first one's keys fail, in order
(`ops/proxy/policy.json` holds the order; change it there if the assignment needs a different one).

| Seat | `Model:` | `Provider:` | `Effort:` | `Fallbacks:` | Why (scores) |
|---|---|---|---|---|---|
| lead | `gemini-3.5-flash-lite` | proxy line below | none | `gemini-3.1-flash-lite`, `@cf/openai/gpt-oss-120b` | T4 2, T7 2, T6 2† (lead role with the real seats, 18 Dec). Moved from `gemini-3.1-flash-lite` on 18 Dec: that model looped on Band's no-reply tool in this seat (170 requests in six minutes); this one needed 7 requests for a hand-off |
| builder | `gemini-3.1-flash-lite` | proxy line below | none | `@cf/openai/gpt-oss-120b`, `gemini-3.5-flash-lite` | T1 2, T2a 2, T2 1, T3 1, T5 2. The heaviest seat gets the largest pool; gpt-oss scored the same but holds only about 180 big steps a day |
| verifier | `@cf/openai/gpt-oss-120b` | proxy line below | none | `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite` | T1 2, T2a 2, T5 2. A pool different from the builder's (rubric preference); it needs few steps |
| critic | `@cf/openai/gpt-oss-120b` | proxy line below | none | `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite` | T4 2, T7 2. A different family from the builder (rubric rule) |
| specialist (or "folded into builder") | folded into builder | | | | No spare capacity for a fifth heavy seat; revisit after the toy run if usage is lower than expected |

Provider line to use for every proxy model: `local proxy at http://127.0.0.1:4000/v1 (Cloudflare Workers AI or Google Gemini behind it)`.

Notes on this assignment:

- The lead uses the `gemini-3.5-flash-lite` pool and the builder the `gemini-3.1-flash-lite` pool, so they no longer share one; measure both in the run.
- The key probe saw 23k tokens as the largest request `@cf/openai/gpt-oss-120b` accepted, and Band prompts already reach 19k. When a gpt-oss seat outgrows what Cloudflare takes, the proxy sends the request to `gemini-3.1-flash-lite` (context-window fallback in `ops/proxy/policy.json`), so a long verifier or critic session may end up on Gemini. Check the usage log after the toy run.
- `gemini-3.5-flash-lite` is the lead's model only: T2 = 0 and its T2a score is tainted, which keeps it away from the builder and the verifier.

After filling this in:

1. Tell Member B the table in section 4 (P-B07 depends on it).
2. If a seat needs a model that is not exposed, or a different fallback order, edit `ops/proxy/policy.json`,
   run `ops/proxy/gen_config.py`, restart the proxy and rerun `ops/proxy/status.sh`.
3. Re-run the automatic tests for any model whose results were tainted.
