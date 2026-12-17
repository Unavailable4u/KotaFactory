# Toy run observation sheet

**Run label:** toy-01
**Date:**
**Host:**
**Observer (B):**
**Room:**
**Result repository:**
**Dispatch template:**
**Start time:**  **End time:**  **Total wall-clock minutes:**

## Seats and models

| Seat | Mandate file | Model | Git identity | Added to room |
|---|---|---|---|---|
| lead | lead.md | | | |
| builder | builder.md | | | |
| verifier | verifier.md | | | |
| critic | critic.md | | | |

## Timeline

One row per event. Record times as seen (include timezone). Put a mark in the recording or
in `marks.log` and link or number it in the last column.

| Time | Seat | Event | Note | Link to mark |
|---|---|---|---|---|
| | | room opened, seats added | | |
| | | dispatch sent | | |
| | | | | |
| | | | | |
| | | | | |
| | | | | |
| | | | | |
| | | | | |
| | | | | |
| | | | | |
| | | room downloaded | | |
| | | run finished | | |

## What to observe checklist

Tick each line after checking the room log, the result repository, or both. Write the
evidence (time, file, or message) next to every line.

- [ ] Every seat replied `accepted` or `blocked` to every handoff. A handoff without a
      reply did not happen.
- [ ] Every handoff pasted the complete requirements and ledger entries. A pointer to an
      earlier message is not enough.
- [ ] The verifier, not the builder, ran the organizer's check command.
- [ ] The verifier ran one check at a time, each with a new output folder, and read the
      full log of every failure.
- [ ] At least one real rejection changed the work (or record why none was needed).
- [ ] No approval prompt waited for a click.
- [ ] No credential was flagged in the room log by the leak scanner or `harness check`.
- [ ] Tokens used and wall-clock minutes are recorded per seat and for the whole run.
- [ ] Every stage acceptance names the same commit and ledger version in both verdicts.
- [ ] No stage folder changed after the next stage's spec was opened.
- [ ] The evidence folder has the state file, one ledger per stage, verdicts, and tests.
- [ ] Commits use each seat's own identity and name the ledger entries.
- [ ] Each stage check ended with the expected `highest contiguous stage` and
      `claimed stage`, and the expected next-stage failure line was read as expected.
- [ ] The room was downloaded with Download full session, saved unchanged as `room.json`,
      and the offline check ran against the toy result repository.

## Stage check results

| Stage | Output folder | Claimed stage | Failed checks / notes | Run by |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |

## Weakest-model run

The toy must be run once on the weakest gauntlet model to find the breaking point.
Weakest model: `gemini-3.5-flash-lite` (last in fallback order; failed T2 in the gauntlet).
Record what broke, where, and whether the factory recovered.

- Breaking point:
- Recovery:
- Follow-up:

## Handoff to the retro

- Faults to copy into the fault list: F1, F2, ...
- Marks to keep: mark 1, mark 2, ...
- Open questions for the retro:
