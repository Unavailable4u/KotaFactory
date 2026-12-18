# Practice 1 runbook — find faults

**Label:** `prac-01` · **Purpose:** expose failures; humans may steer only to learn why the factory could not recover alone.
**Roles:** A hosts the machine, Band room, proxy and Docker. B observes, marks events, keeps the observation sheet and fault list. Both may discuss; A alone operates the host. Never hand-edit a `stage-N/` folder.

Run in WSL2 Ubuntu from the kit root. Defaults: `KOTA_HOME=~/kota`, `KOTA_RUNS=~/kota-runs`.

## Start-of-run checklist

- [ ] `main` is current; `git status --short` is empty; mandates are committed.
- [ ] `bash ops/platform/render-opencode-config.sh --check` has no FAIL.
- [ ] Proxy, Docker and kickoff clone are ready; all four seats use their intended models and identities.
- [ ] Create a new Band room; each seat has the new result path, empty instructions and empty memory.
- [ ] Copy the observation sheet and fault list outside the repository; initialize the marks helper below.

**Marks helper** (P-A11 `mark.sh` is not on main yet; paste in each terminal):
```bash
mark() { echo "$(date -Is) $*" >> "$HOME/kota-runs/prac-01/marks.log"; }
```

## 1. Create the run (A)

```bash
cd ~/kota/KotaFactory
bash ops/run/new-run.sh prac-01
```
**Expect:** `ok: run 'prac-01' (exposure) created`; output names the result repository, run folder and one initial commit.
**If it differs:** an existing-label error means stop and inspect `~/kota-runs/prac-01`; do not delete evidence. Missing identity means configure your own Git identity, then retry with a fresh label.

## 2. Prepare evidence copies (B)

```bash
cp docs/retro/observation-sheet.md ~/kota-runs/prac-01/observation.md
cp docs/retro/fault-list-template.md ~/kota-runs/prac-01/fault-list.md
mark "run created"
```
**Expect:** both files exist outside the repository; `marks.log` receives a timestamped line.
**If it differs:** check the run folder printed by `new-run.sh` and record the setup fault manually.

The marks live at `~/kota-runs/prac-01/marks.log`; the observation sheet is `~/kota-runs/prac-01/observation.md`; the fault list is `~/kota-runs/prac-01/fault-list.md`. Keep all three outside the result repository.

## 3. Create the room and dispatch (A sends; B records)

Use a fresh room and the exact stage-1 dispatch for practice 1:
```bash
bash ops/prompts/render-dispatch.sh prompts/dispatch-exposure-per-stage.md prac-01 1
```
**Expect:** rendered dispatch on stdout; word count and “After sending this, touch nothing.” on stderr.
**If it differs:** “template does not match run track” means the template or run track is wrong; “unreplaced placeholder” means a template placeholder is unsupported. Do not improvise dispatch text; record the fault.

Paste the rendered text once to the lead. Mark `dispatch sent` and record the start time. Observe handoffs, replies, commits, checks, rejections, errors and stage acceptance.

## 4. Steer only to learn (both; A acts, B records)

Practice 1 permits a human to unstick a stalled seat. Before every intervention, record the timestamp, what stalled, what the factory tried, why it could not solve the problem alone, the exact human action and its result. Mark the timeline seat as `human`. Do not edit stage code.

After a stage is accepted and committed, A may independently compare it:
```bash
bash ops/run/check-stage.sh prac-01 1 --mode isolated
```
Repeat with the accepted stage number. **Expect:** a summary ending with `highest contiguous stage` and `claimed stage`; the claimed stage should match the folder's actual capability.
**If it differs:** preserve the console log and report path under `~/kota-runs/prac-01/checks/`; record the discrepancy, do not repair stage code.

## 5. Close and measure (both)

Ask the critic seat, **practice only**, to list every sentence in all four specs that no shipped check exercises. Preserve the required stage-opening order; sweep each spec only after it is legitimately opened. Save the complete list outside the result repository as `~/kota-runs/prac-01/blind-spots.md`; this is input to the Discord batch, not a mandate. Do not ask for this in practice 2 or the judged run.

Record total wall-clock time, harness runs (count run folders under `checks/`), and per-seat token input/output and requests where available:
```bash
python3 ops/proxy/usage_report.py --label prac-01
```
**Expect:** a proxy usage summary with attempts and token totals when the log exists.
**If it differs:** “no usage log” means no logged proxy request or a mismatched label; record token counts as unavailable, never zero. P-A09's usage meter is not on main yet.

Finish the observation sheet and fault list, including every steer and its reason. P-A08 leak scanning, P-A10 preflight/post-run scripts and P-A11 `mark.sh` are not on main; do not invoke them. The harness check remains the available credential check.
