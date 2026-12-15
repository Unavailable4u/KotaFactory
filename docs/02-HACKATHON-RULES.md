# 02. The rules that decide our entry (condensed)

Source of truth: `docs/participant-guide.md` in the kickoff repo. This is our digest.

## Four gates (fail one and the entry is not ranked)

1. At least **3 distinct seats** we configured, each with a mandate file named after the seat that starts with `Harness:` and `Model:` lines.
2. The room log shows **`@handle` messages between two of our seats, with a reply in each direction**.
3. `stage-1/` **builds and starts from a clean container** following its `RUN.md` (checked with `python -m harness run --repo ... --stage 1 --mode isolated`).
4. **Mandates are generic**, and code is written to the spec, not the tests.

`python -m harness check <repo> --track exposure` also fails: missing `README.md` or `FACTORY.md`, a stage folder containing its own `.git`, a seat in the room with no mandate, a file that looks like a credential (including `room.json`).

## The three rules that quietly disqualify

1. **Hand-built code does not count.** Code in `stage-N/` that a human typed is not the band's.
2. **Code written to the tests disqualifies.** Seeing a failing log is allowed; shaping code to the shipped tests is not.
3. **Non-generic mandates disqualify.** The checker scans mandates for 62 track identifiers (paths, snake_case and kebab-case terms). Safest: no slash-paths, no snake_case, no kebab-case in mandates.

## Rubric

| Criterion | Weight |
|---|---|
| Factory (generic, effective, reusable; `FACTORY.md` + `mandates/`) | 25% |
| Exposure score (planning quality on three held quarters per stage; stage N counts N/10) | 30% |
| Agent Teamwork (distributed work, real review, traceable commits, no human steering) | 25% |
| App (the stage-2 dashboard) | 20% |

Tie-break: faster delivery (time between first and last seat message in the room log).

## The judged run ("dark factory")

- The dispatch is the **only** human input. No "looks good, continue", no approvals, no hints, no reruns.
- **A permission popup waiting for a click is steering.** Pre-approve everything.
- **No seat reads a stage's spec until the previous folder is final**, and no folder changes after a later spec is opened. Each stage starts from a copy of the previous folder (delete any `.git` inside the copy).
- Fresh room, fresh result repository, **empty agent memory**.
- Each stage folder is graded against every suite up to its number; it counts if it passes at least 50% of each suite (held-back files count triple). A folder that also passes the *next* stage's whole suite claims nothing.
- The chain counts: a stage counts only if every earlier one counts.

## Resource limits the service must meet

2 vCPU, 3 GiB, start within 60 s, up to 50 concurrent requests, each request under 1 s (10 s for the two test-only reset/import calls), no outbound network at run time, state survives a hard kill and restart.

## Evidence the judges read

Room log (`room.json`, downloaded unchanged via Band console, Download full session) and git history. Push history without amending, rebasing or squashing. Anything a human commits under `stage-N/` counts as not written by the band.

## Reporting

`python -m harness usage <WORKSPACE> --out ...` reads **only Claude Code and Codex** logs. Seats on OpenCode are reported by hand in `FACTORY.md`: model, tokens, time, spend (zero), hardware.
