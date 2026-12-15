# Patches

28 patches. Each file is a complete instruction for an AI assistant. Give it the repo and say
"Make patch P-XXX. Follow `prompts/ai-patch-request.md`." Then apply, verify and commit as yourself
(`docs/07-PATCH-PROTOCOL.md`).

**P0** = must have. **P1** = should have. **P2** = nice to have, skip first if time is short.
Do not start a patch before its dependencies are applied. A patch is *done* when
`patches/status/<ID>.md` exists on `main`.

## Member A: Platform ("engine room")

| ID | Title | Prio | Target | Depends on |
|---|---|---|---|---|
| [P-A00](P-A00.md) | Repo guards: authorship and secret hooks, context bundler | P0 | Tue 15 Dec | - |
| [P-A01](P-A01.md) | WSL2 environment setup, doctor, and Band Desktop topology spike | P0 | Tue 15 to Wed 16 Dec | P-A00 |
| [P-A02](P-A02.md) | Key vault, key tester with size probe, key report | P0 | Tue 15 to Wed 16 Dec | P-A01 |
| [P-A03](P-A03.md) | LiteLLM proxy: config generator, start/stop/status, usage log | P0 | Wed 16 Dec | P-A02 |
| [P-A04](P-A04.md) | Model gauntlet: scripts and scoring sheet | P0 | Wed 16 Dec | P-A03 |
| [P-A05](P-A05.md) | OpenCode config, Band seat setup, seat smoke test | P0 | Wed 16 Dec | P-A03, P-A01 |
| [P-A06](P-A06.md) | Run directory scripts: new-run and new-toy | P0 | Wed 16 Dec | P-A01, P-B01, P-B03 |
| [P-A07](P-A07.md) | Stage check wrappers | P0 | Wed 16 Dec | P-A06 |
| [P-A08](P-A08.md) | Leak scanner for room logs and repositories | P0 | Thu 17 Dec | P-A02 |
| [P-A09](P-A09.md) | Usage meter: tokens, time and cost report per run | P1 | Thu 17 Dec | P-A03 |
| [P-A10](P-A10.md) | Preflight and post-run scripts | P0 | Fri 18 Dec | P-A07, P-A08, P-A03, P-B01 |
| [P-A11](P-A11.md) | Marks and recording rig | P1 | Fri 18 Dec | P-A06 |
| [P-A12](P-A12.md) | Fresh-clone verifier | P0 | Sun 20 Dec | P-A07 |
| [P-A13](P-A13.md) | Quota planner and reset-time sheet | P2 | Fri 18 Dec | P-A02 |

## Member B: Factory ("design room")

| ID | Title | Prio | Target | Depends on |
|---|---|---|---|---|
| [P-B01](P-B01.md) | Mandates v1 and the mandate linter | P0 | Tue 15 to Wed 16 Dec | P-A00 |
| [P-B02](P-B02.md) | Dispatch prompt templates and renderer | P0 | Wed 16 Dec | P-B01 |
| [P-B03](P-B03.md) | Evidence templates | P0 | Wed 16 Dec | P-B01 |
| [P-B04](P-B04.md) | Toy rehearsal runbook | P0 | Wed 16 Dec | P-A05, P-A06, P-A07, P-B02 |
| [P-B05](P-B05.md) | Practice run runbooks and observation protocol | P0 | Thu 17 Dec | P-B04 |
| [P-B06](P-B06.md) | Retro process and mandate change log | P0 | Thu 17 Dec | P-B04 |
| [P-B07](P-B07.md) | Apply the model assignment to the mandates | P0 | Wed 16 Dec (evening) | P-A04, P-B01 |
| [P-B08](P-B08.md) | Mandates v2 (from practice run 1) | P0 | Thu 17 Dec (evening) | P-B05, P-B06, P-B07 |
| [P-B09](P-B09.md) | Score estimation runbook and baseline procedure | P1 | Fri 18 Dec | P-B02, P-A07 |
| [P-B10](P-B10.md) | Mandates v3 and freeze | P0 | Fri 18 Dec (evening) | P-B08 |
| [P-B11](P-B11.md) | Final run day runbook | P0 | Fri 18 Dec | P-A10, P-B02 |
| [P-B12](P-B12.md) | FACTORY.md and README templates for the submission | P1 | Fri 18 Dec | P-A09 |
| [P-B13](P-B13.md) | Video and presentation kit | P1 | Sat 19 Dec | P-A11 |
| [P-B14](P-B14.md) | Final packaging fill-in | P0 | Sun 20 Dec | P-B12, P-A12 |

## Order of attack

```text
Tue 15 Dec   A: P-A00 -> P-A01 (+ topology spike) -> start P-A02        B: Discord questions -> P-B01
Wed 16 Dec   A: P-A02 -> P-A03 -> P-A04 -> P-A05 -> P-A06 -> P-A07      B: P-B02, P-B03, then P-B07 (after P-A04), P-B04
             evening: Gate G1 (can free models carry agents?) and G2 (topology), toy run
Thu 17 Dec   A: P-A08, P-A09                                            B: P-B05, P-B06; practice run 1; P-B08
Fri 18 Dec   A: P-A10, P-A11, P-A13                                     B: P-B09, P-B11, P-B12; practice run 2; P-B10 (freeze)
Sat 19 Dec   FINAL RUN (A: machine, B: timeline)                        B: P-B13 during/after
Sun 20 Dec   A: P-A12                                                   B: P-B14; contingency rerun if needed
Mon 21 Dec   submit by midday
```

## Dependency notes

- `P-A06` needs the mandates and templates to exist: apply `P-B01` and `P-B03` first (B should finish those early on Wed).
- `P-B07` needs the gauntlet results from `P-A04`. This is the A to B hand-off that matters most.
- `P-A10` and `P-B11` are the final-run safety nets. Do not drop them.

## Writing a new patch

Copy `patches/_TEMPLATE.md`, fill it, put it in the right track, add a row here.
