# Mandate change log

Append one row for every mandate revision. Evidence must identify the run label and timestamp (include timezone); link or name the observation/fault record outside the repository. Do not put secrets or credential values here.

| Version | Date | Change | Reason | Evidence (run label and timestamp) |
|---|---|---|---|---|
| v1 | | Initial recorded baseline | Starting point for practice retros | |
| v2 | 2026-12-19 | Lead, rule 8: send each handoff once; treat several minutes of silence, not any silence, as a lost handoff | F3: the task went to the builder three times in one exchange. Cause not confirmed; the old "no reply means ask again" wording is the likely trigger | smoke-01, T6 attempt 2, 18 Dec 2026 11:57 (Asia/Dhaka, UTC+06:00); `patches/status/P-A05.md`; `docs/platform/band-seat-setup.md` section 9 |
| v2 | 2026-12-19 | Builder, rule 11: post one report | F3: the builder and the lead each reported twice. Cause not confirmed | smoke-01, T6 attempt 2, 18 Dec 2026 11:57 (Asia/Dhaka, UTC+06:00); `patches/status/P-A05.md`; `docs/platform/band-seat-setup.md` section 9 |
| v2 | 2026-12-19 | Lead, Handoffs and records: send the final report to the recipient named in the dispatch, never to a working seat | F4: with the lead on the Workers AI model, its last message went to the builder instead of the person who asked | smoke-01 seat tests, 18 Dec 2026 (Asia/Dhaka, UTC+06:00), time not recorded; `patches/status/P-A05.md` (room hand-off, item 7); `docs/platform/band-seat-setup.md` section 8, "Addressing" |
| v2 | 2026-12-19 | Lead: removed three lines to stay within 520 words: "Keep items small enough for one sitting", "You coordinate and judge; you do not implement" (repeats the opening lines), "Report what was observed, not what you expect" (overlaps "A confident statement is not proof") | Word cap, after the three additions above | Same as the rows above |
| v2 | 2026-12-19 | Builder: removed "Keep the diff focused" (repeats "Change only the current stage and assigned files") | Word cap, after the addition above | Same as the rows above |

## v2 review: faults with no mandate change

Practice runs 1 and 2 did not take place before the final run, so this review uses the faults from the Band seat
tests of 18 Dec 2026 (label `smoke-01`, a throwaway repository). They are not a practice run. Times are Asia/Dhaka
(UTC+06:00). Sources: `patches/status/P-A05.md` and `docs/platform/band-seat-setup.md` sections 8 and 9.

| Fault | Seat | Disposition |
|---|---|---|
| F1: the lead and builder on `gemini-3.1-flash-lite` could not end a turn after the no-reply tool and looped | lead, builder | No mandate line. An instruction to end the turn did not stop the loop (guide, section 8). Fixed outside the mandates: lead moved to `gemini-3.5-flash-lite` and each seat has a step cap. The builder still loops, bounded by its cap |
| F2: the builder's report never reached the lead (T6 attempt 1, 11:34, score 0) | builder | Already in v1: the Band messaging block (P-B07) is in all five mandates. Retest, T6 attempt 2, 11:57, scored 2 |
| F4, model part: the lead answered a different question than the one asked | lead | Model behaviour. No generic line; the recipient rule above covers the addressing part. Open |
| F5: the verifier's first run used Band's own folder because the Working directory was blank | verifier | Setup step, fixed in `docs/platform/band-seat-setup.md` (owner A) |
| F6: Band stops an idle agent after 600 s and the next session starts from a summary | all | Setup step, in the same guide, section 9 (owner A). Raise the idle timeout again for the final run |
| F7: the proxy died overnight and seats showed a connection timeout | lead, builder | Setup step: run the proxy in a terminal that stays open (owner A). Taken from the seat-test fault list; not cross-checked in the repository |
