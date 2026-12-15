# 08. Schedule (Dhaka time, today is Tuesday 15 December 2026)

Deadline per my earlier reading of the event page: **Monday 21 December, 23:00**. Confirm it
on Discord. Plan to submit by **midday on the 21st**.

Free-tier models are slow, so we plan **few, long runs**. If we must choose between a second
practice run and a safer final run, we spend the time on the final run.

## Sync points and gates

| Point | When | What we decide together |
|---|---|---|
| S0 | Tue evening | Repo works for both, Discord questions posted, WSL2 doctor passes for both |
| **G2** | Wed noon | Which Band Desktop topology works (T1, T2 or T3) |
| **G1** | Wed night | Can the free pool carry agents? Free / free plus a little paid / smaller scope |
| S3 | Thu night | Practice 1 retro, mandates v2 |
| **G3** | Fri night | Practice 2 result, freeze mandates |
| **G4** | Sat morning | Preflight passes: go or no-go for the final run |
| **G5** | Sun | Was the final run valid? Rerun, or package |

## Day by day

### Tue 15 Dec (today): foundations

| A | B |
|---|---|
| Install WSL2 and Ubuntu, create the repo from the zip, push (docs/00) | Install WSL2 and Ubuntu, clone |
| `P-A00` guards, `P-A01` setup and doctor | Post the Discord questions (`docs/10`) |
| Start the topology spike (install Band Desktop, create one seat) | `P-B01` mandates v1 and linter |
| Run the MiniMe key whitelist extraction (first part of `P-A02`) | Read docs 01 to 07; fill `TEAM.md` |

### Wed 16 Dec: provider layer and toy

| A | B |
|---|---|
| `P-A02` probe results; `P-A03` proxy; `P-A04` gauntlet | `P-B02` dispatch templates, `P-B03` evidence templates |
| `P-A05` seats and OpenCode config; **G2** topology decision | After the gauntlet: `P-B07` apply models to mandates |
| `P-A06` run scripts, `P-A07` check wrappers (needs B01 and B03) | `P-B04` toy runbook; run the **toy** together in the evening |
| **G1** with B in the evening | Fault list from the toy |

### Thu 17 Dec: practice run 1 (steering allowed)

| A | B |
|---|---|
| `P-A08` leak scanner, `P-A09` usage meter | `P-B05` practice runbooks, `P-B06` retro process |
| Run practice 1 on the run host (label `prac-01`), at least stages 1 and 2 | Observer: timeline sheet, marks, record why each steer was needed |
| Measure tokens and time per stage | Retro together, then `P-B08` mandates v2 |

### Fri 18 Dec: dress rehearsal, then freeze

| A | B |
|---|---|
| `P-A10` preflight, `P-A11` marks, `P-A13` quota planner | `P-B09` score estimation, `P-B11` final runbook, `P-B12` templates |
| **Practice 2** (`prac-02`): fresh room, fresh repo, empty memory, hands off completely | Observer, hands off completely |
| Fresh-clone check of the practice 2 result | Decide **G3**; `P-B10` freeze, `git tag mandates-frozen` |

### Sat 19 Dec: final run

- Start **just after the main pool resets** (see `P-A13`); run `preflight.sh`; record the screen.
- A runs the machine, B keeps the timeline. **Neither of us touches the room.**
- B starts `P-B13` (video kit) while it runs.

### Sun 20 Dec: contingency and packaging

- If the final run produced no valid stage 1: rerun in a fresh room (label `final-02`).
- Otherwise: download the room, leak scan, `usage.json` (or hand report), `P-A12` fresh-clone check, `P-B14` FACTORY.md and README, cut the video, build the deck.

### Mon 21 Dec: submit

Fresh-clone checks, non-code fixes only, submit by midday, keep the receipt.

## If we fall behind

Drop in this order: `P-A13`, `P-A11`, `P-B13` polish, `P-B09`, `P-A09` per-seat attribution. Never drop: `P-A00`, `P-A08`, `P-A10`, `P-B01`, `P-B10`, `P-B11`, `P-A12`.
