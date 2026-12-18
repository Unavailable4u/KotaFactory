# Run scripts

| Script | What it does |
|---|---|
| `new-run.sh <label> [--track exposure\|toy]` | Fresh run folder `~/kota-runs/<label>/` with a new result repository, one commit by you, `checks/`, `run.json`, `marks.log`. Refuses an existing label. Prints the path for the seats and what to reset first |
| `new-toy.sh <label>` | The same with `--track toy`. Does not copy the toy scaffold (see the script) |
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
`run.json` and takes the paths from it. The stage check wrappers are P-A07 and are not here yet.
