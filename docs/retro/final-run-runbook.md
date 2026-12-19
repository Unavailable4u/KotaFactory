# Final run day runbook

Label of the judged run: `final-01`. If it has to be repeated: `final-02` (section 8). Every command below uses
`final-01`; for a repeat, change the label everywhere, and never reuse a label.

On the day nothing is improvised. Both of us can run the day from this page alone. Read the whole page the evening
before, and again at T minus 3 h.

**T** is the minute the dispatch is pasted into the room. Every other time on this page is counted from it.

**Roles.** A is the run host: machine, power, Band Desktop, proxy, Docker, recording. B is the observer: keeps the
timeline (the observation sheet and the marks), and reads the room. After T, A watches the machine only, and B keeps
the clock. **Neither of us touches the room.** The only human input of the whole run is the dispatch.

Paths are the defaults: `KOTA_HOME=~/kota`, `KOTA_RUNS=~/kota-runs`. Commands run in Ubuntu (WSL2) from
`~/kota/KotaFactory` unless a step says otherwise. Each step has an "Expect" line. If the output differs, follow
"If it differs", and write the time and what you saw on the observation sheet before going on.

## Agree these before T minus 3 h (write the answers on the sheet)

| Decision | Our answer |
|---|---|
| Planned start T (from the quota planner in step 1.4) | |
| Is B next to the machine, or remote? A remote B calls the marks aloud and A types them. Typing a mark is not touching the room | |
| "Stuck" means: no new room message and no new commit for this many minutes while the proxy answers (suggested: 60) | |
| Planned length of the run (suggested: 6 hours, which is what the quota plan and the recording disk estimate assume) | |
| Who decides outside failures in section 6 (suggested: B calls it, A confirms; both must agree) | |

## 1. T minus 3 h: machine, quota, proxy (A leads, B reads along)

**1.1 The kit is current and the mandates are final (both).**

```bash
cd ~/kota/KotaFactory && git pull --rebase && git status --short
sha256sum mandates/*.md
ls docs/status/freeze.md 2>/dev/null && git tag --list mandates-frozen
```

Expect: `git status` prints nothing; five checksums. If `docs/status/freeze.md` exists, the checksums match it and the tag
is listed.

If it differs: do not edit a mandate to "fix" it now. After the freeze only a defect that would cost us the entry
justifies a change, and it needs both of us. A changed mandate also means a new run folder (preflight compares the
run's mandates with the kit's).

**1.2 Power, sleep and updates (A).** Do the settings in `docs/platform/recording.md`, section "Keeping the recording
alive": plugged in, never sleep, screen off never, lid does nothing, no sign-in lock, screen saver off, Windows Update
paused for a week. Close everything heavy (browser tabs, builds, local models): a busy host makes the harness's timing
checks fail. Check the disks:

```bash
df -h ~ ~/kota-runs
```

Expect: at least 30 GB free in WSL (preflight demands it) and at least 20 GB free on the Windows drive OBS records to.

**1.3 Providers (A).** Read the providers' status pages (Cloudflare: www.cloudflarestatus.com; the Google AI Studio
status page) and the organizers' Discord announcements. G4 needs "no fresh unknowns": an outage, a changed limit or a
spec clarification. Write what you read and the time on the sheet. A spec clarification goes into the dispatch only if
Discord says that is allowed (`docs/discord/answers.md`).

**1.4 Quota and start time (A).** Neither provider reports what is left, so this is an estimate, and the sheet must say so.

```bash
python3 ops/keys/test_keys.py --quick --groups gemini,cloudflare --out-json ~/kota-secrets/final-day-key-probe.json
python3 ops/proxy/usage_report.py --label dev
```

Expect: live keys in each group (the probe prints key names and results, never values). "Left" per pool is the daily
size minus what the proxy log shows since that provider's day began: Cloudflare 06:00 Dhaka, Gemini 14:00 Dhaka
(`ops/keys/reset-times.md`). Add the logs of every label used today, and keep in mind that use outside the proxy is not
in the log. Then:

```bash
python3 ops/keys/start-planner.py --hours 6 \
    --gemini31-left N --gemini31-need N --gemini35-left N --gemini35-need N \
    --gptoss-left N --gptoss-need N
```

Replace each N with your estimate; take the "need" figures from the usage report of the toy or seat-test runs, and write
down how you got them. Expect: `BEST START: ...` in Dhaka time with the spare left in each pool. T is that time or
later. If it exits 1 (a pool short), read the "least bad" start it prints: a short pool means the proxy's fallbacks will
carry load, not that the run stops.

**1.5 Proxy test (A).**

```bash
bash ops/proxy/status.sh
```

Expect: every model OK (one tiny request each).

If it differs: a FAIL names the model. A fallback answering instead of the model itself counts as a FAIL for the run.
Fix it now, outside any room: key problems in `docs/platform/proxy.md`.

**1.6 Docker is warm (A).** Preflight wants an isolated harness run from the last 24 hours. If the last one is older:

```bash
bash ops/run/check-stage.sh toy-01 1 --track toy --mode isolated
```

Expect: it finishes (the first isolated run installs the runner's dependencies and browser and is slow) and ends with
`highest contiguous stage` and `claimed stage` lines. If `toy-01` has no `stage-1/`, put the scaffold in as in step 3 of
`docs/retro/toy-runbook.md`. That is allowed on a toy label only, never on a `final-` or `prac-` label.

## 2. T minus 1 h: run folder, seats, preflight, recording test (A does, B watches)

**2.1 Create the run.**

```bash
bash ops/run/new-run.sh final-01
git -C ~/kota-runs/final-01/result log --format='%an | %s'
cp docs/retro/observation-sheet.md ~/kota-runs/final-01/observation.md
cp docs/retro/fault-list-template.md ~/kota-runs/final-01/fault-list.md
```

Expect: `ok: run 'final-01' (exposure) created`; one commit, by your own name, "Initial mandates and evidence skeleton".
The script prints the reset list: follow it.

If it differs: "run folder already exists" means the label was used. Do not reuse it; use `final-02` and tell B.

B: fill the header of `observation.md` (label, host, observer, models from `docs/status/seat-models.md`).

**2.2 Proxy for this label, seats, config.**

```bash
bash ops/proxy/stop.sh && RUN_LABEL=final-01 bash ops/proxy/start.sh
bash ops/platform/render-opencode-config.sh --check
```

Expect: `OK: proxy listening on http://127.0.0.1:4000`, usage log `~/kota-runs/final-01/proxy-usage.jsonl`; `--check` has no
FAIL row. Start Band Desktop (`GDK_BACKEND=x11 band-desktop`). For lead, builder, verifier and critic:

1. Working directory is `/home/<you>/kota-runs/final-01/result` (full Linux path, never `/mnt/...`). Restart the seat.
2. Overview, Folder shows the same path.
3. Approval policy Allow automatically; Instructions tab empty; no memory, no skills.
4. Settings, Runtime: idle timeout at its maximum (Band stops an idle seat after 600 s otherwise).

Details: `docs/platform/band-seat-setup.md`, sections 4 and 5.

**2.3 Preflight.**

```bash
bash ops/run/preflight.sh final-01
```

Expect: about 3 to 5 minutes, then `GO`. It asks you to type `yes` twice (Band memory, stay awake); read what it asks
before answering. It reads only; it spends a few tiny requests per run, so fix every FAIL and rerun it, but do not loop it.

If it differs: each FAIL row names the fix. A FAIL on mandates after a change means a new run folder. A FAIL on the proxy
label means restart it with `RUN_LABEL=final-01`. `NO-GO` means do not start, and no check is skipped to
get a `GO`. G4 is: preflight `GO` and no fresh unknowns. If it is not `GO` by T minus 15 min, move T later and say so
to each other; never start with a FAIL.

**2.4 Recording test (A).** Follow the checklist in `docs/platform/recording.md`: OBS audio off, 1080p, 30 FPS, mkv,
file splitting every 30 minutes; the clock terminal in a corner; Do Not Disturb on; no key, token or secret file on
screen. Record 10 seconds, play it back: the picture is not black and the terminal text is readable.

```bash
bash ops/tools/mark.sh final-01 "preflight GO"
```

B: open one terminal only for marks. A remote B calls the marks and A types them.

## 3. T minus 10 min: fresh room, empty memory, seats added (A does, B checks)

1. In Band Desktop create a **new** room (Rooms, New). Never reuse a smoke, toy or practice room. Add lead, builder,
   verifier and critic **in the same step**, then create it.
2. Participants must list `lead`, `builder`, `verifier` and `critic` with exactly those handles. A seat added later or a
   different handle breaks the `@handle` hand-offs, and nobody may repair that after T.
3. Memory is empty: each seat's Instructions tab is empty, no memory entries, no skills, no earlier room is open.
   Overview, Folder is the result repository for each seat. B reads these off the screen aloud and A answers each.
4. Render the dispatch and keep a copy outside the result repository:

```bash
bash ops/prompts/render-dispatch.sh prompts/dispatch-exposure-all-stages.md final-01 | tee ~/kota-runs/final-01/dispatch.txt
sha256sum ~/kota-runs/final-01/dispatch.txt
```

Expect: the dispatch text, then on the error stream a word count and "After sending this, touch nothing." B reads it
against the template: the workspace and result paths contain `final-01`, the check command is the isolated one, it
carries the Band messaging rule, and it names Member A as the recipient of the final report. Nothing else is added or
removed. Nobody edits this text.

If it differs: "template does not match run track" or "unreplaced placeholder" is a kit fault. Do not send a modified
dispatch. Record it and fix the kit first (move T).

5. Start OBS recording and the corner clock. A last look: charger in, no sleep, nothing heavy running. Both say **GO** aloud
   (G4). If either says no, do not send.

## 4. T 0: dispatch (A sends, B records)

```bash
bash ops/tools/mark.sh final-01 "REC START part1"      # at once after pressing Start Recording
```

Paste the dispatch into the room **once**, as one message, exactly as rendered. At once:

```bash
bash ops/tools/mark.sh final-01 "dispatch sent"
```

B writes the start time on the sheet. From this moment the hands-off protocol applies. It ends only at section 7.

## 5. Hands-off protocol (from T to the end of the run)

The run ends when the lead posts the final report to Member A, or when it is stuck (the "stuck" rule above), or when
section 6 says it is abandoned.

| | A (machine only) | B (timeline) |
|---|---|---|
| May | Watch power, charger, disk, Docker, the proxy's health. Keep OBS recording and start a new part if it splits or stops. Read the usage report. Type marks B calls out | Read the room. Fill the observation sheet: handoffs, replies, commits, checks, rejections, errors, with times. Read the result repository with `git log` only. Mark key moments |
| May not | Type in the room. Click an approval card or any button in Band. Restart, stop or edit a seat. Restart the proxy. Run `status.sh`, `preflight.sh`, `check-stage.sh` or any harness command (only the verifier runs the check, and a busy host breaks timing checks). Open, edit or build anything in a `stage-N/` folder. Run `git status`, `git add` or any command that writes in the result repository | The same list. B also does not suggest, hint, or say "continue" to anyone or anything that reaches a seat |

Read-only commands for the whole run:

```bash
watch -n 30 'curl -fsS -m 5 http://127.0.0.1:4000/health/liveliness || echo proxy-down'      # the proxy's health, no model request
python3 ops/proxy/usage_report.py --label final-01 --tail 15                               # a few minutes apart
git -C ~/kota-runs/final-01/result log --format='%h %an | %s' | head -15                   # when a commit is posted
bash ops/tools/mark.sh final-01 "first handoff: lead to builder"                           # marks
```

Rules for the duration:

- **A factory failure is ours to record, not to fix.** A seat that loops, a stalled lead, a wrong answer, a rejection that
  goes nowhere, a "Permission needed" card waiting for a click: touch nothing. A card waiting for a click is steering if
  anyone clicks it, so nobody does. Write the time, the seat and what you see.
- **An outside failure** (power, network, a provider ban, a dead proxy, a crashed Band) is section 6. Do not repair it
  and carry on in the same room.
- Mark each stage the lead announces as accepted, each rejection, each 429 storm, each seat stopped. Plain text, no secrets.
- If a credential-shaped value appears in the room: touch nothing during the run, write the time and the seat (name
  only, never paste the value anywhere). The key is rotated afterwards (section 7, action 5).
- Talk to each other only about the machine and the clock. Phones and chat windows stay out of the recording.

## 6. Failures outside the factory

Write the time first, take a screenshot, and mark it: `bash ops/tools/mark.sh final-01 "outside failure: <what>"`. Do not
type in the room. You have **five minutes** to decide between the two honest options (playbook section 10.3):

1. **Let the run end where it is.** Do nothing to that room. If the factory can still act, it records the blocker or
   finishes by itself; if it cannot, the log simply stops. What was accepted before that point stands.
2. **Abandon and restart from scratch** in a fresh room and a fresh result repository (`final-02`). Only the room we
   submit is judged, so an abandoned attempt costs time and quota, not points. Note it, with the reason, for `FACTORY.md`.

What you must not do is patch the cause and carry on in the same room: the log would show a human intervention and a
rerun inside the judged run.

| What happened | First look (read only) | Usual choice |
|---|---|---|
| Power cut, sleep, or Windows or WSL restart | Is `127.0.0.1:4000` answering? Did Band's runtime restart ("could not be restored, new session" in the room)? | A restarted runtime starts a new session from a short summary only (`band-seat-setup.md`, section 9). If no stage was accepted: option 2. If stage 1 was accepted by verifier and critic: option 1, and do not wake the seats |
| Network down | Health URL above; can the machine reach any site? | Wait inside the five minutes. If seats cannot reach providers for the whole time and no stage is accepted: option 2 once the network is back. If a stage is accepted: option 1 |
| A provider bans keys, or one pool is out | Proxy log (`usage_report.py --tail`): errors by code; the fallbacks carry load by design | The factory handles it: option 1. Abandon only if every model is failing and no stage is accepted |
| Proxy process dead | `curl` above prints `proxy-down` | No stage accepted: option 2 (restart the proxy for `final-02`, never the same room). Stage 1 accepted: option 1 |
| Band Desktop or one seat's runtime crashed | Seat card in Band, read only | Same as a restarted runtime above |
| Disk full, out of memory, Docker daemon died | `df -h ~`, `docker ps` | These stall the verifier's checks. The factory records the blocker: option 1, unless nothing is accepted and nothing can run: option 2 |
| OBS stopped or the recording is black | OBS window | Not a run failure. Start a new recording part, mark `REC START part2 after <cause>`, and say so in `FACTORY.md` and the video notes. The run is still valid |

The rule behind the "usual choice" column, if the situation does not fit a row:

- Stage 1 already accepted by both the verifier and the critic: the run has something worth keeping, and a repeat would
  spend another day of quota on a result that may be worse. Choose option 1.
- Nothing accepted yet, and a fresh run is possible before the deadline (check with `start-planner.py` and the reset
  times in `ops/keys/reset-times.md`): choose option 2, after the cause is fixed **outside** any room.
- Anyone touched the room during the run (a message, a click, a restart): the run is not a valid autonomous run. Choose
  option 2 and write down what happened.
- Cannot decide in five minutes: option 1 for that room (do nothing), and decide at the end.

To abandon: `bash ops/tools/mark.sh final-01 "run abandoned: <reason>"`, stop that recording part, leave the old room and
`~/kota-runs/final-01` untouched, then follow section 8.

## 7. After the run: the first ten actions

The run is over when the lead's final report reaches Member A, or the stuck rule ends it. Mark it:
`bash ops/tools/mark.sh final-01 "run ended: <final report | stuck | outside failure>"`.

Do not touch `stage-N/` by hand, ever: not an editor, not a formatter, not `git add -A`, not a build inside the folder. If
something is broken, the factory has to fix it in a rerun.

1. **Stop recording.** `mark.sh final-01 "REC STOP"`, then Stop Recording. Copy the video files to a second drive.
2. **Download the room before anything else.** Band Desktop, the room's `⋮`, Open in Band; in the console, the room's `⋮`,
   Download, **Download full session** (not "Download filtered"). Find it and save it unchanged in the run folder (outside
   the result repository, so it is not committed yet):

   ```bash
   ls -t /mnt/c/Users/*/Downloads/*.json | head -3
   cp "/mnt/c/Users/<you>/Downloads/<room name>.json" ~/kota-runs/final-01/room.json
   python3 -c "import json;d=json.load(open('/home/<you>/kota-runs/final-01/room.json'));print(d['scope'], len(d['messages']))"
   ```

   Expect: `full` and a message count that matches what B saw. Do not edit the file, not even whitespace.
3. **Stop the seats and the proxy, then copy the run folder.** Press Stop on each seat in Band (after the download, so the
   room log is not changed by it). Then:

   ```bash
   bash ops/proxy/stop.sh
   cp -a ~/kota-runs/final-01 /mnt/c/Users/<you>/Documents/final-01-backup
   ```

   Expect: "Proxy stopped." and a backup folder on the Windows drive.
4. **Leak scan.** This reads the result repository with its history and the room log in the run folder:

   ```bash
   bash ops/tools/scan-leaks.sh final-01
   grep -n -i -E 'printenv|kota-secrets|auth\.json|api[_-]?key|token|secret|password|bearer|environ' ~/kota-runs/final-01/room.json | cut -c1-160 | head -60
   ```

   Expect: exit 0 from the scanner; key **names** in the grep are fine, a value is not. Read each hit in context.
5. **If a real value was found:** treat the key as exposed. Rotate it, take it out of `keys.env` and the pool, and replace the
   value with `[REDACTED]` only in the copy we commit (the guide allows that one change). Never paste the line anywhere.
6. **Usage numbers.**

   ```bash
   python3 ops/run/usage-report.py final-01
   ```

   Expect: `usage-report.md` and `usage-report.json` written in the run folder, with a section to paste into `FACTORY.md`.
   Write the provider dashboards' day totals on the sheet (the before-run totals were written at T minus 3 h).
7. **Check every stage folder, then the offline check** (slow: it builds each stage in isolated mode):

   ```bash
   bash ops/run/post-run.sh final-01
   ```

   Expect: each stage folder prints its claim; the leak scan row uses the real scanner; `harness check` lists `README.md`,
   `FACTORY.md` and `room.json` as missing until the submission files exist, and that is expected. It never edits a stage
   folder. `--no-build` repeats steps 2 to 4 of it quickly.
8. **Read the result honestly.**

   ```bash
   python3 ops/run/summarize-report.py ~/kota-runs/final-01/checks/all-01      # the newest all-NN folder
   ```

   Per stage: the pass rate, the failed checks, `claimed stage: N`. Do not fix anything. The chain counts: a stage counts
   only if every earlier one does.
9. **Finish the sheet and the fault list** (both): end time, wall-clock minutes from the first to the last seat message,
   the time each stage was accepted, the number of harness runs (count the folders in `~/kota-runs/final-01/checks/`),
   rejections that changed the work, every human touch (there should be none), and every fault with its seat and time.
10. **G5, together:** the run is valid if `stage-1/` builds in isolated mode **and** the room shows two-way `@handle`
    hand-offs. Valid: packaging (`docs/11-SUBMISSION-CHECKLIST.md`, patch P-B14); nothing is pushed before the leak scan
    and a human read of `room.json`. Not valid: section 8.

## 8. If the run must be repeated (`final-02`)

A repeat is a new run, never a continuation: new label, new run folder, new proxy label, new room, new result repository,
empty memory.

1. Do actions 2 to 4 of section 7 for the old run first (download its room, stop its seats, back up the folder, scan it),
   so the attempt is on record. Leave `~/kota-runs/final-01` as it is.
2. Plan the start: the pools were partly spent by the first attempt, so redo step 1.4 with the new "left" numbers. The next
   resets are Cloudflare 06:00 and Gemini 14:00 Dhaka (`ops/keys/reset-times.md`). The deadline is midday on Mon 21 Dec.
3. Repeat sections 1 (only what changed: 1.3 to 1.5), 2, 3 and 4 with `final-02`. The mandates must be unchanged (preflight
   compares them with the kit). A change needs both of us and is only for a defect that would cost us the entry.
4. Keep a note of the abandoned attempt and its reason for `FACTORY.md`.

## Done when

- [ ] Both of us can run the day from this page without asking each other what a step meant (write down each question we
      did ask: each one is a hole in this page).
- [ ] Nobody touched the room between T and the end of the run, and the sheet shows no "human" row after T.
