# 09. Decisions, gates and risks

## Decisions to make (write the answer next to each, then commit)

| ID | Decision | Recommendation | Answer |
|---|---|---|---|
| D1 | Which repository is the **submission**? | This repo (`KotaFactory`) is the working kit. The judged result is a **fresh repository per run** made by `ops/run/new-run.sh`; the final one is published as e.g. `KotaFactory-submission`. Reason: the guide requires a fresh result repo for the judged run, with history made by the seats. If you prefer the name `KotaFactory` for the public entry, rename this kit repo first (for example `KotaFactory-kit`). | |
| D2 | Which machine is the run host? | The one with more RAM and a stable connection, Member A's | |
| D3 | Band Desktop topology (T1, T2, T3) | Decided by the spike, gate G2 | |
| D4 | Four seats or five? | Four (lead, builder, verifier, critic). Add the specialist only if practice shows the dashboard or planning quality needs it and limits allow | |
| D5 | Free only, or a few dollars on the builder? | Decided at gate G1 from the probe and gauntlet | |
| D6 | One room for all stages, or one per stage? | One room (simpler for the log); per-stage rooms only if a room becomes unusable | |
| D7 | Public or private kit repo | Private is fine; nothing secret is in it | |

## Gate G1: can free models carry agents? (Wed night)

Inputs: `docs/status/key-report.md` (largest accepted request, rate limits, aggregate capacity) and `docs/status/gauntlet-results.md`.

My planning thresholds (estimates, adjust once we measure real usage in the toy run):

- At least one model that passes tool calling and the edit loop **and** accepts requests of about 30k tokens.
- Aggregate usable capacity per day across the pool of at least several tens of millions of tokens, **or** a plan to stay within what we have by limiting scope.

| Result | Action |
|---|---|
| Passes | Go on with the free pool |
| Capable models exist but the daily capacity is too small | Scope to stages 1 and 2 solid; spend any paid credit on the builder only |
| Nothing accepts agent-sized requests | Stop. Decide on a few dollars of paid credit on one provider, or ask Discord about credits |

## Gate G2: topology (Wed noon)

From `docs/platform/topology-decision.md`. If no topology gives a seat git, docker and the harness, ask on Discord how other WSL2 teams did it **before** spending more time.

## Gate G3: freeze (Fri night)

Practice 2 ran without us, or we understand exactly why it stalled and fixed it generically; mandates lint passes in `--final`; both agree.

## Gate G4: go (Sat morning)

`bash ops/run/preflight.sh final-01` passes. No fresh unknowns in provider status.

## Gate G5: valid? (Sun)

A valid final run means `stage-1/` builds in isolated mode and the room shows two-way handoffs. If not, rerun on Sun.

## Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Free tier cannot carry agent-sized requests | Medium | Severe | Size probe and gauntlet first; keep the paid option open for the builder |
| Daily quota runs out mid-stage | High | Severe (no reruns inside the run) | Many keys, start after reset, fallback providers, state file |
| Rate-limit storms from parallel seats | High | Medium | Four seats, cooldown and retries in the proxy |
| Provider bans keys | Low to medium | Catastrophic | Only keys we hold; no new accounts to dodge limits |
| Key leaks into `room.json` | Medium | Severe | Vault user separation, `scan-leaks`, placeholder key not shaped like a key |
| Approval popup blocks a seat | Medium | Severe (counts as steering) | Pre-approved permissions, smoke test per seat |
| Mandate names a track term | Medium | Disqualifying | Linter stricter than the organizers', no README in `mandates/` |
| A seat opens a later spec early | Medium | Lowers scores | Lead mandate, dispatch text, state file timestamps |
| Human types code in `stage-N/` | Low | Stage does not count | Nobody touches it, ever; hooks and process |
| Stage folder carries its own `.git` | Medium | Stage empty for judges | Builder mandate, fresh-clone check |
| Works in host mode, fails isolated | Medium | Stage fails | Isolated mode for each stage's final check |
| Windows and WSL friction | Medium | Lost hours | Topology spike on day 0 |
| WSL out of memory during checks | Medium | False failures | `.wslconfig` memory, one check at a time |
| CRLF line endings in scripts | Medium | Scripts fail | `.gitattributes`, `core.autocrlf input` |
| Laptop sleeps during the run | Medium | Run stalls | Power settings, preflight reminder |
| Both of us touch the room during the judged run | Low | Autonomy score lost | Written hands-off protocol; B keeps the clock |
| AI assistant adds a co-author line | Medium | Authorship breach | Commit hook rejects it |
| Run too slow to finish four stages | High | Lower score | Stages 1 and 2 solid first; later stages are bonus |
