# Run scripts

| Script | What it does |
|---|---|
| `new-run.sh <label> [--track exposure\|toy]` | Fresh run folder `~/kota-runs/<label>/` with a new result repository, one commit by you, `checks/`, `run.json`, `marks.log`. Refuses an existing label. Prints the path for the seats and what to reset first |
| `new-toy.sh <label>` | The same with `--track toy`. Does not copy the toy scaffold (see the script) |
| `check-stage.sh <label> <stage> [--mode host\|isolated] [--track exposure\|toy]` | Runs the harness on one stage folder of the run's result repository into a **new** folder `checks/s<stage>-<NN>/` (NN counts up: `s1-01`, `s1-02`), saves the console log beside it, prints a summary, and ends with `highest contiguous stage` and `claimed stage`. The exit code is the harness's |
| `check-all.sh <label> [--track exposure\|toy]` | The same for every stage folder, in isolated mode: `checks/all-<NN>/` with `summary.json`; ends with one line per folder |
| `summarize-report.py <report.json\|summary.json\|folder>` | Per stage pass rate, number of failed checks, and the names of the failing test files. `--selftest` checks it |
| `preflight.sh <label> [--assume-confirmed]` | The go/no-go list before the judged run: PASS, WARN, FAIL or SKIP for 13 checks, ends with `GO` or `NO-GO`, exit code 1 if any FAIL. Reads only; spends a few tiny requests |
| `post-run.sh <label> [--no-build]` | After the run: `check-all.sh`, `harness check`, the leak scan, then the unchecked items of `docs/11-SUBMISSION-CHECKLIST.md` with what it found. Exit code 1 if any step FAILs |
| `usage-report.py <label>` | Tokens, requests, 429s, estimated fallbacks, time window and spend from the proxy's `proxy-usage.jsonl`. Writes `usage-report.md` (with a section to paste into `FACTORY.md`) and `usage-report.json` into the run folder. `--selftest` checks it. See `docs/status/usage-howto.md` |
| `fresh-clone-check.sh <repo-url-or-path> [--skip-run]` | What a judge would get: clones the repository to a new folder and checks the clone (layout, `RUN.md` in every stage, nested `.git`, gitlinks, submodules, symlinks, `harness check`, leak scan, `harness run --all --mode isolated`). Ends `GO` or `NO-GO` with reasons, prints the manual steps. Keeps the clone |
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

## Preflight and post-run (the final-run safety nets)

```bash
bash ops/run/new-run.sh final-01                       # fresh run folder and result repository
bash ops/proxy/stop.sh && RUN_LABEL=final-01 bash ops/proxy/start.sh
bash ops/run/preflight.sh final-01                     # about 3 to 5 minutes; fix every FAIL, run it again
# ... new room, dispatch, hands off, the lead's final report ...
bash ops/run/post-run.sh final-01                      # slow: builds every stage folder in isolated mode
bash ops/run/post-run.sh final-01 --no-build           # steps 2 to 4 again, reusing the newest checks/all-<NN>/
```

`preflight.sh` checks, in this order (`--help` has the detail):

| Check | PASS when |
|---|---|
| doctor | `ops/platform/doctor.sh` has no FAIL row |
| proxy | the proxy runs **for this label** (its `--run-label` equals `<label>`, so the usage log lands in the run folder) and `ops/proxy/status.sh` shows every model answering through its own keys; an answer from a fallback is a FAIL |
| seat files | `ops/platform/render-opencode-config.sh --check` has no FAIL row |
| key re-probe | `ops/keys/test_keys.py --quick` on the groups of the seats' models: each group has live keys, at least half of its keys answer, and a key that answers `daily_limit`, `no_quota`, `auth`, `payment` or `blocked` is named (WARN: drop it from the pool). Its detail goes to `~/kota-secrets/preflight-key-probe.json`, not over the full key report |
| Docker warm | a finished isolated harness run (a `report.json` with mode isolated and state completed under `<KOTA_RUNS>/*/checks/`) is at most 24 hours old. That file is the marker: `check-stage.sh --mode isolated` on the toy scaffold writes one |
| result repository | exactly one commit, by your git identity, no trailer; no `stage-N/` folder; nothing uncommitted |
| mandates | the result's `mandates/` equal the checksums in `run.json` and the kit's `mandates/` (a mandate changed after the run was created is a FAIL: make a new run), the kit's mandates are committed, and `lint-mandates.sh --final` is clean |
| memory files | no `CLAUDE.md`, `AGENTS.md`, `opencode.json`, `skills/`, `.claude/` or `.opencode/` in the result repository, in the run folder, in `KOTA_RUNS` or `~`, and none of the global instruction and skills folders, unless a mandate names the file |
| Band memory, stay awake | you type `yes` after reading what to check (new room, empty memory, working directory, approval policy; Windows sleep, charger, updates). WSL cannot see these. It also fails if a battery is discharging |
| disk, containers, clock | 30 GB free (`KOTA_MIN_FREE_GB`); `docker ps -a` empty; local time within 60 seconds of a web server's `Date` header and not before `run.json` was written |

It only reads. It never writes into the result repository or a stage folder. The two confirmation rows need a
terminal; `--assume-confirmed` turns them into WARN rows and exists only to test the script.

`post-run.sh` never edits a stage folder either (do not touch them before you run it). Its steps:
`check-all.sh`, then `harness check <result> --track <track>`, then `ops/tools/scan-leaks.py` on the result repository
and on any `room*.json` in the run folder (FAIL while the scanner, patch P-A08, is not installed), then the unchecked
items of `docs/11-SUBMISSION-CHECKLIST.md`, annotated with what the steps found. Until `README.md`, `FACTORY.md`
and `room.json` exist, `harness check` lists them; that is expected. `harness usage ... --out <result>/usage.json`
is not run here because it writes into the repository.

## Fresh-clone check (before you submit)

```bash
bash ops/run/fresh-clone-check.sh https://github.com/<you>/<result-repo>.git      # the URL you will submit
bash ops/run/fresh-clone-check.sh ~/kota-runs/final-01/result --skip-run          # quick, from the folder
```

- Give the **URL you submit**: a local path is cloned from its commits (an uncommitted file is missing from the clone, a
  commit you did not push is reported), but only the URL proves the push happened.
- The full run (step 6) builds every stage in Docker and can take a long time; `--skip-run` leaves it out and the end says so.
- The clone is kept under `/tmp/kota-fresh.*` (or `--work DIR`): follow each `RUN.md` there by hand, open the dashboard
  at phone and desktop width. Remove the folder yourself when done.
- A nested `.git` in a stage folder does not survive a clone: it arrives as an empty folder (a "gitlink"). The script reports both
  the `.git` in your working copy (step 1) and the gitlink in the clone (step 3).
- Without a key file in `~/kota-secrets` the leak scan checks credential shapes only and says so.
