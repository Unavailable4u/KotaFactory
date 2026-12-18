# Practice 2 runbook — hands-off dress rehearsal

**Label:** `prac-02` · **Purpose:** prove the factory can complete the final procedure without human help.
**Roles:** A prepares the host, proxy and room. B observes and records only. After dispatch, neither person sends a message, clicks a permission prompt, restarts a seat, edits a file or otherwise intervenes.

Practice 2 must match the final run: fresh room, fresh result repository, empty memory, same machine/proxy/key setup, same seat configuration and the same all-stage dispatch template and instructions. The rendered workspace and result paths necessarily contain the run-specific label. Do not use a toy label or reuse practice 1 state.

## Start-of-run checklist

- [ ] `main` is current and clean; mandates and seat configs are frozen for this rehearsal.
- [ ] `bash ops/platform/render-opencode-config.sh --check` has no FAIL.
- [ ] Proxy and Docker are ready; all seats have the correct working directory and their own identity.
- [ ] New room, new result repository, empty Band memory, empty seat instructions and no inherited skills.
- [ ] Dispatch template and instructions are identical to the final run; only the run-specific workspace and result paths differ.
- [ ] B has copied the observation sheet and fault list outside the repository and started the marks helper.

**Marks helper** (P-A11 `mark.sh` is not on main yet; paste in each terminal):
```bash
mark() { echo "$(date -Is) $*" >> "$HOME/kota-runs/prac-02/marks.log"; }
```

## 1. Create a fresh run (A)

```bash
cd ~/kota/KotaFactory
bash ops/run/new-run.sh prac-02
cp docs/retro/observation-sheet.md ~/kota-runs/prac-02/observation.md
cp docs/retro/fault-list-template.md ~/kota-runs/prac-02/fault-list.md
```
**Expect:** `ok: run 'prac-02' (exposure) created`; fresh result repository with one initial commit.
**If it differs:** stop before creating the room. An existing label is not reusable; inspect it and choose a genuinely unused label only after coordinating the label change in all paths.

Marks live at `~/kota-runs/prac-02/marks.log`; the observation sheet at `~/kota-runs/prac-02/observation.md`; the fault list at `~/kota-runs/prac-02/fault-list.md`. Keep these outside the repository.

## 2. Reset the room and dispatch (A sends; B records)

Set every seat's working directory to the new result path; restart each seat before the room is created. Confirm the folder shown in Band matches. Clear seat instructions and memory; create a new room with the same four seats and configuration used for the final run.

Render the **same all-stage dispatch template and instructions planned for the final run** (only the run-specific paths differ):
```bash
bash ops/prompts/render-dispatch.sh prompts/dispatch-exposure-all-stages.md prac-02
```
**Expect:** rendered dispatch on stdout; word count and “After sending this, touch nothing.” on stderr.
**If it differs:** do not send a modified or partial dispatch. Record the template/run mismatch and treat the rehearsal as invalid.

Paste once. Mark `dispatch sent` and record the start time. From this point, hands off.

## 3. Observe without intervening (B observes; A watches host health)

Record each handoff, reply, commit, check, rejection, error and timestamp. If the run stalls, do nothing: no message, approval, restart, stop, edit or “continue”. Record the last completed event, the seat and turn where progress stopped, and the evidence for why it stalled.

## 4. Close and measure (both, only after final report or stuck state)

```bash
bash ops/run/check-all.sh prac-02
python3 ops/proxy/usage_report.py --label prac-02
```
**Expect:** isolated checks report their summary and output folder; usage report prints attempts and token totals if a log exists.
**If it differs:** preserve logs and paths. A missing usage log is unavailable data, not zero. Do not rerun seats to improve the result.

Then run the offline check:
```bash
cd ~/kota/starfield-buildathon-2026
~/kota/.venv/bin/python -m harness check ~/kota-runs/prac-02/result --track exposure
```
**Expect:** a check summary for the result repository; any gate failure is recorded as a fault.
**If it differs:** retain the full output and classify infrastructure errors separately from product or process failures.

Complete the observation sheet and fault list. Record wall-clock time, number of harness runs (count `~/kota-runs/prac-02/checks/` output folders), and per-seat token input/output and requests where available. P-A09 usage meter, P-A10 preflight/post-run scripts and P-A11 `mark.sh` are not on main; do not assume they exist. The critic blind-spot sweep is practice-1 only.
