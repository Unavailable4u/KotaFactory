# Retro process — 60 minutes, two humans

**Participants:** A (run host/platform) and B (observer/factory). Bring the completed observation sheet, marks, fault list, run logs and seat mandates. Work from copies outside the result repository; never edit a `stage-N/` folder during retro.

| Minutes | Activity | Output / rule |
|---|---|---|
| 00–08 | List faults | B reads every fault from both run records. Give each a stable F-number; include symptom, seat, timestamp, run label and evidence. Do not merge similar symptoms yet. |
| 08–18 | Find root causes | For each fault, ask what failed immediately before it and why the existing instruction/check did not prevent or detect it. Separate seat behavior, process gaps and infrastructure failures. |
| 18–30 | Write the generic line | Draft one behavior rule per actionable root cause. Describe what any seat should do in any project; remove product, track, endpoint, field, test and provider specifics. |
| 30–38 | Choose the mandate | Assign the line to the one seat whose responsibility controls the behavior. If it changes shared ownership or multiple seats, stop and agree a joint change rather than duplicating rules. |
| 38–48 | Review and lint | Read the target mandate in context. Keep it short, plain-language and non-duplicative. Run the mandate linter; fix every flag and rerun. |
| 48–55 | Decide and log | Mark each fault open, fixed, or dropped with a reason. Add a changelog row with version, date, change, reason, run label and timestamp evidence. |
| 55–60 | Commit and hand off | Review `git diff`, stage only agreed mandate and retro files, commit as the human owner with no trailers. Tell the teammate the commit, changed seat, fault IDs and remaining risks. |

## Decision rules

- A human steer is evidence of a factory failure, not a successful autonomous recovery. Preserve why the factory could not solve it alone.
- A stalled hands-off practice 2 is never rescued. Its stall point and cause become faults.
- Do not turn an infrastructure failure into a product PASS. Record retries, crashes, timeouts and checks that never ran separately.
- A generic line belongs in the mandate of the seat that can prevent the behavior. Do not add track words or identifiers to any seat-facing file.
- Add a rule only when evidence supports it. Prefer one precise sentence over a long checklist.

## Commands

Run from the kit root after the mandate edit:
```bash
bash ops/lint/lint-mandates.sh
git diff --check
git diff
```
**Expect:** the linter reports zero flags; `git diff --check` prints nothing; the diff contains only the reviewed changes.
**If it differs:** do not commit. Fix the flagged line or whitespace, rerun both checks, and ask the other human to review any ownership ambiguity.

Commit as the human who owns the changed mandate, using the repository's normal message convention. Do not add co-author or generated-by trailers.
