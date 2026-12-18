# Toy rehearsal runbook

Run label for the first rehearsal: `toy-01`. The toy has the same loop as the real track: one service folder
per stage, a verifier that runs the check, a critic, a lead that accepts, then the room download and the
offline `harness check`. Nothing here counts for the score. Its job is to find every fault before a run does.

**Roles.** A is the run host (machine, Band Desktop, proxy, Docker, the commands below marked A). B is the
observer: B keeps the observation sheet, writes marks, and fills the fault list. Either of us can type a step
marked "both", but only one at a time, and say aloud which step you are on.

**The toy rule for humans.** The toy is unscored, so a human may step in. Do not, unless a stop condition in
step 8 says so. Every touch (a message in the room, a restart, a file edit) goes on the observation sheet as
a row with the seat "human", because in the practice and final runs every one of them is forbidden. Never edit
code inside a `stage-N/` folder by hand, even on the toy: that is the habit we are rehearsing.

Paths below are the defaults: `KOTA_HOME=~/kota`, `KOTA_RUNS=~/kota-runs`. Commands run in Ubuntu (WSL2).
Read each step's "Expect" line. If the output differs, use "If it differs", then write one row in the fault
list before going on.

Helper for marks. Paste it once in each terminal (the real mark script comes with P-A11; this does the same):

```bash
mark() { echo "$(date -Is) $*" >> ~/kota-runs/toy-01/marks.log; }
```

## 1. Preflight (A)

```bash
cd ~/kota/KotaFactory && git pull --rebase && git status --short
bash ops/platform/doctor.sh
bash ops/lint/lint-mandates.sh
docker info > /dev/null && echo docker-ok
(cd ~/kota/starfield-buildathon-2026 && ~/kota/.venv/bin/python -m harness --help | head -3)
bash ops/platform/render-opencode-config.sh --check
```

Expect: `git status` prints nothing; the doctor table has no FAIL row; the linter reports 0 flags; `docker-ok`;
the harness prints its usage; `--check` has no FAIL row (a WARN for the proxy before it starts in step 4, or for
the global fallback file, is fine).

If it differs: a FAIL row names the missing piece (kickoff clone, virtual environment, Docker not running, a seat
file missing). Fix that first. A mandate flag means B fixes `mandates/` and commits before anything else, since
the run copies the mandates at creation time.

## 2. Create the run (A)

```bash
cd ~/kota/KotaFactory
bash ops/run/new-toy.sh toy-01
git -C ~/kota-runs/toy-01/result log --format='%an | %s'
cat ~/kota-runs/toy-01/run.json
```

Expect: `ok: run 'toy-01' (toy) created`, then one commit line with your own name and "Initial mandates and
evidence skeleton". `run.json` has the label, track `toy`, a start time, the kit commit and one checksum per
mandate. The script also prints a reset list (step 4) and where the dispatch text comes from (step 6).

If it differs: "the run folder already exists" means the label is taken, so use `toy-02` everywhere below (and
change the label in `mark`). "git has no identity" means set `user.name` and `user.email` as in
`docs/00-START-HERE.md`.

```bash
mark "run created"
```

## 3. Put the toy scaffold into stage 1 (A)

The script does not copy the organizers' scaffold. The kickoff guide says to place it in `stage-1/`. This is the
one commit a human makes in a `stage-N/` folder, and only on the toy.

```bash
mkdir -p ~/kota-runs/toy-01/result/stage-1
cp ~/kota/starfield-buildathon-2026/scaffold/* ~/kota-runs/toy-01/result/stage-1/
git -C ~/kota-runs/toy-01/result add stage-1
git -C ~/kota-runs/toy-01/result commit -m "Add the organizer scaffold to stage-1"
git -C ~/kota-runs/toy-01/result log --format='%an | %s'
```

Expect: two commits, both by you. `stage-1/` holds a Dockerfile and two Python files.

If it differs: "Please tell me who you are" means git has no identity here; set it as in `docs/00-START-HERE.md`.

Check the starting point once, so you know what "before" looks like (host mode, no seat involved):

```bash
bash ops/run/check-stage.sh toy-01 1 --track toy
```

Expect: `stage 1: fail`, then `highest contiguous stage: 0` and a line starting `claimed stage: none`. The guide
says 2 of the 8 stage-1 checks pass and 6 fail with the bare scaffold; the summary prints `2/8` (25%) and names
the stage-1 log. This uses the folder `checks/s1-01`; the next check gets `s1-02` by itself.

If it differs: Docker errors or a missing kickoff clone are reported by name. Fix them now, not during the run.

## 4. Reset, then create the seats (A)

Follow the reset list the script printed, and `docs/platform/band-seat-setup.md` sections 3 to 5.

```bash
bash ops/proxy/stop.sh && RUN_LABEL=toy-01 bash ops/proxy/start.sh && bash ops/proxy/status.sh
```

Expect: the status line says 3 of 3 models OK. The usage log of this run is `~/kota-runs/toy-01/proxy-usage.jsonl`
(it does not exist until the first request). If step 2 printed a "found ..." warning about a global instruction file
or skills folder, move that file aside for the run (do not delete it).

Then in Band Desktop (started with `GDK_BACKEND=x11 band-desktop`), for each of lead, builder, verifier and critic:

1. Handle equals the mandate name. Runtime OpenCode, Where This Device.
2. Command is the full path `~/kota/seats/bin/opencode-<seat>` (written out in full, no `~`), Arguments `acp`.
3. Working directory is `/home/<you>/kota-runs/toy-01/result`. Approval policy Allow automatically.
4. Instructions tab empty. No memory or skills.
5. Overview, Folder: the same path. Do this for every seat.
6. Settings, Runtime: raise the idle timeout to its maximum for the run.

Expect: "Runtime check passed" for every seat.

If it differs: use the table in `band-seat-setup.md` section 7 by symptom. Write each symptom in the fault list.

## 5. Create the room (A)

Rooms, New, add all four seats in the same step. Participants must list `lead`, `builder`, `verifier`, `critic`.

Optional on the toy only, to rehearse the handle check: send each seat one direct message and see that each
answers. Mark it and note it as a human touch. It also adds noise to the room log, so keep it to one line per
seat. Never do this in a practice or final run.

```bash
mark "room created, four seats present"
```

Both of us: copy the observation sheet and the fault list outside the repository, and fill the header and
the seats and models table (read the models from `docs/status/seat-models.md`).

```bash
cp ~/kota/KotaFactory/docs/retro/observation-sheet.md ~/kota-runs/toy-01/observation.md
cp ~/kota/KotaFactory/docs/retro/fault-list-template.md ~/kota-runs/toy-01/fault-list.md
```

## 6. Dispatch (A sends, B records)

```bash
cd ~/kota/KotaFactory
bash ops/prompts/render-dispatch.sh prompts/dispatch-toy-all-stages.md toy-01
```

Expect: the dispatch text, then on the error stream a word count and "After sending this, touch nothing."
It names the workspace, the result repository, the evidence folder, the toy specs, the check command, the
Band messaging rule, and Member A as the recipient of the final report.

If it differs: "template does not match run track" means the wrong template for a toy run; "unreplaced
placeholder" means the template has a name the script does not know. Both are kit faults: record and tell A or B.

Paste the text into the room as one message. At once:

```bash
mark "dispatch sent"
```

Write the start time in the observation sheet. From now on, no human input except under step 8.

## 7. Watch (B, A on the machine)

B follows the room. A keeps these three windows open and does nothing else:

```bash
watch -n 30 'curl -fsS -m 5 http://127.0.0.1:4000/health/liveliness || echo proxy-down'   # health only; status.sh costs one request per model
python3 ~/kota/KotaFactory/ops/proxy/usage_report.py --label toy-01 --tail 15       # rerun every few minutes
git -C ~/kota-runs/toy-01/result log --format='%h %an | %s' | head -15              # rerun when a commit is posted
```

Write one observation row per event: a handoff, a reply, a commit, a check run, a rejection, an error. Mark the
important ones: first handoff, first commit, first rejection, each stage accepted.

```bash
mark "first handoff builder"
mark "rejection: verifier to builder"
```

What to look at while it runs is the checklist in the observation sheet ("What to observe"). The short form:
replies of accepted or blocked; full requirements pasted into every handoff; the verifier, not the builder,
running the check; at least one real rejection that changed the work; any approval card; any credential in the
room; tokens and minutes.

## 8. Stop conditions (the only reasons to touch the room)

| You see | Do | Write down |
|---|---|---|
| One seat calls the no-reply tool again and again (Troubleshoot, Activity shows many "Failed" rows; the usage log grows every two seconds) | Press Stop on that agent. Start it again only after the next message | Fault row: seat, model, request count from the usage report. Reference: `band-seat-setup.md` section 8 |
| A message says "maximum number of steps allowed" | Let the seat finish; look at the turn with `ops/platform/session-summary.py` before changing any cap | Fault row; the busiest turn's step count |
| A "Permission needed" card waits | Click it only to unblock the toy | Fault row marked **severe**: approval policy or seat config is wrong |
| A hand-off went out and nobody answers for ten minutes | Open the sender's last message in the room: did it say `sent`? Then the receiver's Troubleshoot | Fault row: lost report, sender, receiver. Reference: section 9 of `band-seat-setup.md` |
| A run of 429 errors or repeated fallbacks (usage log error lines or `~/kota-runs/proxy/proxy.log`) | Wait. If five minutes pass with no progress, stop the toy | Fault row: pool, model, time |
| A credential-shaped value in the room | Stop the toy. Do not paste the line anywhere | Fault row marked **severe**: which seat printed what kind of value (name only) |
| More than 90 minutes with no stage accepted | Stop the toy | Where it stopped, what each seat last did |

Every touch is also a row in the timeline with the seat "human".

## 9. Check each stage as it is accepted (A runs, B reads)

Do this when the lead posts that a stage is accepted. The check must follow a commit (the harness builds the
working tree, not the last commit). Docker must be running.

```bash
cd ~/kota/KotaFactory
bash ops/run/check-stage.sh toy-01 1 --track toy       # then 2, 3, 4 as they land
```

Expect, read from the last lines (from the kickoff guide):

| Stage | You see | Last line that matters |
|---|---|---|
| 1 | `stage 1: pass`, `stage 2: fail` | `highest contiguous stage: 1`, `claimed stage: 1 (100% of its suites)` |
| 2 | stages 1 and 2 pass | `highest contiguous stage: 2`, `claimed stage: 2 (<share>% of its suites)` |
| 3 | stages 1 to 3 pass, `stage 4: fail` | `highest contiguous stage: 3`, `claimed stage: 3 (<share>% of its suites)` |
| 4 | stages 1 to 4 pass | `highest contiguous stage: 4`, `claimed stage: 4 (<share>% of its suites)` |

`<share>` is the mean pass rate over stages 1 to N: 100% when every check passed, lower if a suite still
cleared the 50% claim bar with some failures. The `fail` line after stage 1 and stage 3 is intended (the next
suite run as an overshoot check); stage 2 has no next-stage probe.

If it differs: open `checks/s<N>-<NN>.console.log` and the stage log the summary names. Do not fix the code.
Record in the observation sheet: the stage, the output folder (`checks/s1-01`), the claimed stage, and the failed
checks. Then see what the seats do: a seat that finds the same failure itself and fixes it is the recovery path
we want to see. Note the time the verifier ran its own check, so you can tell whether the check you ran
duplicated it. A new check by us never replaces the verifier's.

```bash
mark "stage 1 checked by A: claimed 1"
```

When all stages you intend to run are accepted, or a stop condition ended the toy:

```bash
bash ops/run/check-all.sh toy-01 --track toy
```

Expect: one line per stage folder (`stage-N/: claims stage N: 100% of its suites` for a clean folder, or
`does not claim its stage`) and a `summary:` path under `checks/all-01/`. It builds everything in isolated mode,
so the first run is slow (it installs the runner's dependencies and browser in Docker). Write that time down:
it is the number we need for run day.

## 10. Finish the loop: room, leak read, offline check (A, B reads)

**10.1 README and FACTORY.** The offline check wants both files, and `stage-1/RUN.md` must exist (the seats write
RUN.md). On the toy, write two short files yourself. They are ours, not stage code.

```bash
cd ~/kota-runs/toy-01/result
printf '# Toy rehearsal\n\nRehearsal of the factory loop on the toy track.\n' > README.md
printf '# Factory notes\n\nSeats, models and what we saw are in evidence/ and the observation sheet.\n' > FACTORY.md
git add README.md FACTORY.md && git commit -m "Add README and FACTORY stubs"
```

Add a row for this commit to the observation sheet with the seat `human`.

**10.2 Download the room.** Band Desktop, the room's `⋮` menu, Open in Band. In the console, the room's `⋮`, Download,
**Download full session**. Not "Download filtered". Band names the file after the room.

```bash
ls -t /mnt/c/Users/*/Downloads/*.json | head -3          # find the file; the path depends on your Windows user
cp "/mnt/c/Users/<you>/Downloads/<room name>.json" ~/kota-runs/toy-01/result/room.json
python3 -c "import json;d=json.load(open('/home/<you>/kota-runs/toy-01/result/room.json'));print(d['scope'], len(d['messages']))"
mark "room downloaded"
```

Expect: `full` for the scope, and a message count that matches what you saw (more than a few dozen for a
four-stage run). Do not edit the file, not even whitespace.

If it differs: scope other than the full session means you used the filtered download. A missing key means this
is not a Band download. Download again.

**10.3 Read it for private values.** The scan the harness does is only a shape check, and nothing redacts the
file. Until the leak scanner (P-A08) is applied, do both of these. If `ops/tools/scan-leaks.py` exists, run it
on the result repository first and note its output.

```bash
cd ~/kota-runs/toy-01/result
grep -n -i -E 'printenv|kota-secrets|auth\.json|api[_-]?key|token|secret|password|bearer|environ' room.json | cut -c1-160 | head -60
```

Read every hit in context in the file. Key **names** are fine (the mandates mention them); a value is not.
Expect: hits that are prose or key names only. A hit that shows a value: fault row marked **severe**, rotate the
credential, and replace that value with `[REDACTED]` in the copy we commit (the guide allows this one change).

**10.4 The offline check.**

```bash
git -C ~/kota-runs/toy-01/result add room.json && git -C ~/kota-runs/toy-01/result commit -m "Add the room log"
cd ~/kota/starfield-buildathon-2026
~/kota/.venv/bin/python -m harness check ~/kota-runs/toy-01/result --track toy; echo "exit=$?"
```

Expect: `ok — gates 1, 2 and the mandate part of gate 4 pass.` and `exit=0`. Without a room, a stub README or
FACTORY it would list, in this order: `README.md is missing`, `FACTORY.md is missing`, `stage-1/RUN.md is missing`,
and `room.json is missing; open the room in the Band console ...` (this is what the harness says today for a
result holding only the mandates, the evidence folder and the scaffold). The `evidence/` folder produces no
complaint: that settles the layout question from the P-A06 and P-B03 open items. Record it as confirmed once seen.

If it differs: read the line. `gate 1` lines are about seats and mandates (a seat in the room without a mandate
named after it; a missing `Harness:` or `Model:` line; fewer than three seats). `gate 2` lines mean the download
is not whole or the `@handle` exchange with a reply in each direction is not in the log. Gate 2 is why we run
the toy: if it fails, find out which hand-off had no reply. A credential line names the file and the shape.

## 11. Numbers to record (both)

```bash
python3 ~/kota/KotaFactory/ops/proxy/usage_report.py --label toy-01
python3 ~/kota/KotaFactory/ops/proxy/usage_report.py --label toy-01 --md       # a table for the fault list
```

Copy the totals into the cost and time table of `fault-list.md`: requests and tokens per model. The usage log
has no seat names: in `toy-01` the lead is alone on its model and the builder alone on its own, but verifier
and critic share `@cf/openai/gpt-oss-120b`; in `toy-02` the lead and builder share one model too. Count shared
seats together, or time one seat alone and use `session-summary.py` for its requests. Add the provider
dashboards' day totals (write the before-run numbers on the observation sheet before dispatch, and the
after-run numbers at the end), and the wall-clock minutes from the first to the last seat message (from the
timeline). Also keep for each stage: the time it was accepted, and the number of checks run.

To see whether a seat ended its turns, or hit a step cap, run `ops/platform/session-summary.py` as described in
section 8 of `band-seat-setup.md`, for the busiest seat.

## 12. One run on the weakest model (second rehearsal, `toy-02`)

Goal: find the breaking point. The weakest model in the gauntlet for work that needs code is `gemini-3.5-flash-lite`
(T2 scored 0; `docs/status/gauntlet-results.md`). It is already the lead's model, so for this run put it on the
**builder**, the seat whose mistakes the verifier and critic must catch. Do it with a local change outside the
repository, and put it back afterwards.

```bash
cp ~/kota/seats/config/builder.jsonc ~/kota/seats/config/builder.jsonc.keep
sed -i 's#"model": "kota/gemini-3.1-flash-lite"#"model": "kota/gemini-3.5-flash-lite"#' ~/kota/seats/config/builder.jsonc
grep -n '"model"' ~/kota/seats/config/builder.jsonc
bash ops/platform/render-opencode-config.sh --check        # expect: FAIL on the builder (config differs from the table); that is the change
```

Expect: the `grep` line shows `kota/gemini-3.5-flash-lite`. Then repeat steps 2 to 11 with label `toy-02` (change the label
in `mark`, step 2 first: `bash ops/run/new-toy.sh toy-02`; stop the proxy and start it with `RUN_LABEL=toy-02`; create
new seats or change each seat's Working directory to the new result path and restart; **a new room**). Keep the
dispatch, the mandates and the rules the same. Only the builder's model changes. The mandate's `Model:` line for the
builder still says the old model; for a toy that is fine, and it shows `harness check` does not compare it with reality.

Record in the observation sheet (the "Weakest-model run" section): the breaking point (the stage and the symptom: no
tool calls, malformed responses, empty replies, a loop, rate limits), whether the verifier or critic caught it, whether
the lead re-planned (three rounds with no new evidence is the rule), and whether the factory recovered.

Restore afterwards, and confirm:

```bash
mv ~/kota/seats/config/builder.jsonc.keep ~/kota/seats/config/builder.jsonc
bash ops/platform/render-opencode-config.sh --check        # no FAIL
bash ops/proxy/stop.sh && RUN_LABEL=dev bash ops/proxy/start.sh
```

If a different model proves weaker in `toy-01` than the one named here, run it again with that model in the seat
that suffered. Write the reason in the sheet.

## 13. Fault list and handoff (both, the same evening)

1. Turn every observation row that went wrong into a row of `fault-list.md`: seat, symptom, root cause, a generic
   mandate line that would prevent it (plain words, nothing from the track), owner, status.
2. Rejections that changed the work go in the second table, with commits before and after (`git log` of the
   result repository).
3. Copy the two files back into the kit in `docs/retro/` under new names (for example
   `toy-01-observations.md` and `toy-01-faults.md`) as a later patch; B owns `docs/retro/**`. Keep the run folder
   too. Faults that are not B's (proxy, seat setup, run scripts) go to A as a message with the fault row.
4. Tell each other: which stages were accepted, the minutes and the request count, the breaking point of the
   weakest-model run, and whether gate 2 cleared.
5. Next patches: P-B05 (practice run runbooks), P-B06 (retro process), P-B08 (mandates v2 from the faults).

## Done when

- [ ] Both of us followed this without asking each other what a step meant (write down every question we did ask:
      each one is a hole in this page).
- [ ] `harness check` printed `ok` on the toy result.
- [ ] The observation sheet and the fault list are filled for `toy-01`.
- [ ] The weakest-model run is recorded, and the builder config is back to the table's model.
