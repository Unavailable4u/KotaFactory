# 04. Factory design

## Principle

**No seat marks its own homework.** The builder writes code. The verifier writes the tests
and a reference model from the requirements alone. The critic reviews and attacks. The lead
plans and accepts. Deterministic checks (clean build, tests, harness) judge; models operate
the machinery. A model's opinion that something "looks right" is never a gate.

## Seats and mandates

| Seat | Owns | Never |
|---|---|---|
| `lead` | Ledger (numbered obligations and rulings), planning, handoffs, acceptance, the state file | Writes product code; asks the human |
| `builder` | All core product code, small commits naming ledger ids | Edits tests, ledger or verdicts; opens the organizer's check source |
| `verifier` | Black-box tests, reference model, random replay, the only seat that runs the organizer's check command | Writes product code; reports PASS for what it did not run |
| `critic` | Plan review, diff review, mutation attacks in a scratch copy | Fixes anything |
| `specialist` (optional) | One module: dashboard, decision quality, or performance | Hardcodes values from simulator internals |

Mandate files: `mandates/<seat>.md`, named exactly like the seat in the room (case and
punctuation ignored). **`mandates/` must contain only seat mandate files** (the checker treats
every `.md` in it as a mandate, so a `README.md` there would fail the gate).

Mandate rules: describe *how the seat works*, never *what is being built*; plain words only;
about 250 to 520 words each; first lines are `Harness:`, `Model:`, optional `Provider:`,
`Effort:`, `Fallbacks:`. Lint after every edit with `ops/lint/lint-mandates.sh`.

## The stage loop

```text
Lead opens stage N's requirements
 -> Lead writes ledger N (obligations + rulings; hard rules vs objectives)
 -> Critic reviews the ledger
 -> Lead hands small items (full requirements pasted) to Builder / Specialist
 -> Builder commits, posts commit id
 -> Verifier: clean build -> own tests -> seeded random replay vs reference model
              -> organizer's check in isolated mode -> simulator quarters + audit -> verdict file naming the commit
 -> Critic: diff review + mutation run -> verdict file naming the commit
 -> Lead accepts only if both verdicts name the SAME commit and ledger version
 -> Lead freezes and tags stage N, records it in the state file
 -> only now: stage N+1 opens; its folder starts as a copy of stage N
```

## Evidence folder (created inside each result repository by the seats)

```text
evidence/
  state.md             current stage, open items, last accepted commit
  ledger-stage-N.md    numbered obligations and rulings
  tests/               verifier's tests and reference model
  verdicts/            append-only verdict files (one file each, never edited)
```

## Design choices for weak, free models

1. Small work items (about 150 changed lines at most).
2. A state file so a seat can resume after a stall or a model switch.
3. Cheap checks first, expensive checks last; never spend critic tokens on a commit that does not build.
4. Three-strikes rule: after three rounds with no new evidence, the lead re-plans in writing.
5. Infrastructure failures (rate limit, crash, timeout) are retried and classified separately; an errored check counts as failed; a check not run is "not checked".
6. Builder and critic run different model families so their blind spots differ.
7. Fewer seats generating at once than we have independent key pools.
8. Token diet: short mandates, short messages, read only what the item needs.

## Commit traceability

Seats commit with their own seat name and email, and end every message with trailers
`Seat:` and `Ledger:`. (This is the seats' trailer convention, unrelated to the rule that
**our** commits carry no co-author lines.)

## What the shipped checks never ask (generic categories safe to put in mandates)

Every error case and the order errors are checked in; boundaries on every limit; malformed
and extra input; repeated requests with the same key, including after a restart; concurrent
requests; a hard kill and restart; the largest allowed data volume and the slowest request;
state export and import; ordering and tie-breaking; a seeded random replay against an
independent reference model.
