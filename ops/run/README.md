# Run scripts

| Script | What it does |
|---|---|
| `new-run.sh <label> [--track exposure\|toy]` | Fresh run folder `~/kota-runs/<label>/` with a new result repository, one commit by you, `checks/`, `run.json`, `marks.log`. Refuses an existing label. Prints the path for the seats and what to reset first |
| `new-toy.sh <label>` | The same with `--track toy`. Does not copy the toy scaffold (see the script) |
| `check-stage.sh <label> <stage> [--mode host\|isolated] [--track exposure\|toy]` | Runs the harness on one stage folder of the run's result repository into a **new** folder `checks/s<stage>-<NN>/` (NN counts up: `s1-01`, `s1-02`), saves the console log beside it, prints a summary, and ends with `highest contiguous stage` and `claimed stage`. The exit code is the harness's |
| `check-all.sh <label> [--track exposure\|toy]` | The same for every stage folder, in isolated mode: `checks/all-<NN>/` with `summary.json`; ends with one line per folder |
| `summarize-report.py <report.json\|summary.json\|folder>` | Per stage pass rate, number of failed checks, and the names of the failing test files. `--selftest` checks it |
| `lib.sh` | Shared helpers (paths, colours, `die`). Not run by itself |

```bash
bash ops/run/new-run.sh final-01        # the judged run
git -C ~/kota-runs/final-01/result log --format='%an %s'   # one line: your name, "Initial mandates and evidence skeleton"
cat ~/kota-runs/final-01/run.json       # label, track, start time, kit commit, mandate checksums
```

Variables: `KOTA_HOME` (default `~/kota`), `KOTA_RUNS` (default `~/kota-runs`).

What the result repository holds after the script: `mandates/` (copied from the kit), `evidence/` (the five
templates, plus empty `tests/` and `verdicts/`). Nothing else. The seats create the stage folders, and nothing here
may be written into a stage folder.

The dispatch text comes from `bash ops/prompts/render-dispatch.sh <template> <label> [stage]` (templates in
`prompts/`: `dispatch-exposure-all-stages.md`, `dispatch-exposure-per-stage.md`, `dispatch-toy-all-stages.md`), which reads
`run.json` and takes the paths from it.

## Stage checks (for humans and for practice)

```bash
bash ops/run/check-stage.sh toy-01 1 --track toy       # s1-01, then s1-02 on the next call
bash ops/run/check-stage.sh final-01 3                 # exposure: isolated by default
bash ops/run/check-all.sh final-01                     # every stage folder, isolated, all-01/
```

Read the last two lines: `highest contiguous stage: N` and `claimed stage: N`. For `stage-N/` you want `claimed stage: N`.

- A `stage N+1: fail` line in the output is **expected**. When `stage-N/` claims its stage, the harness runs the next stage's suite against it as an overshoot check, and a folder that also passes it claims nothing. Stage 4 has none.
- `harness run` does **not** report the Exposure score (the 30% criterion). The shipped checks are only part of the judging suite, so a pass is directional.
- The harness builds the working tree of the result repository, not the last commit. Commit first.
- The wrappers need Docker running, the kickoff clone (`KICKOFF`) and its virtual environment (`HARNESS_PYTHON`, default `$KOTA_HOME/.venv/bin/python`). They never write into the result repository or into a stage folder.
- In the judged run only the verifier seat runs the check, with the exact command the dispatch gives it. Seats must not depend on these wrappers.
