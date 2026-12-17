# Model gauntlet: how to run it and how to score it

Goal: give every seat the model that measurably does the job. A model that cannot make a clean tool call,
or cannot follow a long instruction, is out for builder and verifier whatever its reputation
(`docs/reference/dark-factory-playbook.md`, section 4.3). Write the scores in `gauntlet-results.md`.

| Test | What it checks | How it runs |
|---|---|---|
| T1 | a request that needs a tool returns a valid tool call, five times | automatic |
| T2a | a small edit loop through tools: read, fix, re-run, until green (also proves multi-turn tool calls through the proxy) | automatic |
| T4 | a 4,000-word document with 40 numbered obligations: how many does the model list correctly | automatic |
| T5 | ten requests back to back: errors and speed | automatic |
| T7 | a 12-line instruction with three unusual rules, twelve unrelated turns, then a handoff | automatic |
| T2 | the edit loop in a real agent harness (OpenCode), in a terminal | by hand |
| T3 | the same edit loop through Band (a seat in a room) | by hand |
| T6 | two seats hand a task to each other with `@handle` messages | by hand |

The numbering follows the playbook (T1 to T7). The automatic edit loop is called T2a so that T2 keeps meaning
"the real harness". The playbook's T3 and T6 need Band, so they stay manual.

Every test scores **0 to 2**: 2 = pass, 1 = weak, 0 = fail.

## Setup

```bash
cd ~/kota/KotaFactory
git pull --rebase
PY=~/kota/.venv/bin/python                  # any python3 works; these scripts use the standard library only
bash ops/proxy/start.sh                     # skip if it is already running
bash ops/proxy/status.sh                    # every model must say OK
$PY ops/gauntlet/selftest.py                # a few seconds, no network; the last line must be ALL PASSED
$PY ops/gauntlet/run_gauntlet.py --check-doc   # the synthetic document must contain no organizer vocabulary
```

`--check-doc` loads the organizer's vocabulary list from `~/kota/starfield-buildathon-2026` (the same source the
mandate linter uses) and the identifiers in `docs/human-only/`. It must end with `OK`. If it prints `FAIL` and a
list of words, send me the list; the words get replaced in `ops/gauntlet/synthdoc.py`.

## Part 1: the automatic tests

One model at a time, one command each. Use the exact names the proxy lists:

```bash
$PY ops/gauntlet/run_gauntlet.py gemini-3.5-flash-lite
$PY ops/gauntlet/run_gauntlet.py gemini-3.1-flash-lite
$PY ops/gauntlet/run_gauntlet.py "@cf/openai/gpt-oss-120b"
```

A run should take a few minutes (an estimate: this is its first run against real models) and sends about 35 to 45 requests (T1: 5, T2a: up to 10, T4: 1 of about
6,000 tokens, T5: 10, T7: 13). That is small next to the daily limits (500 per Gemini project, about 15 big steps
per Cloudflare account), but do not loop it. To rerun one test only: `--tests T4`.

What it prints (example of the shape; your numbers will differ):

```text
Gauntlet for gemini-3.5-flash-lite through http://127.0.0.1:4000 (tests: T1, T2a, T4, T5, T7)
T1   2/2 PASS  5 of 5 requests returned a valid tool call, median 1.8s
T2a  2/2 PASS  tests green after 5 requests and 4 tool calls (0 invalid); the model stopped
T4   1/2 WEAK  34 of 40 obligations listed correctly in 12s (4071 words sent); wrong or missing: [7, 19, ...]
T5   2/2 PASS  10 of 10 answered, 0 rate-limit errors (429), median 1.6s, slowest 3.0s
T7   0/2 FAIL  handoff obeyed 1 of 3 rules (A=yes B=NO C=NO); rule A held on 12 of 12 earlier turns
Scores for gemini-3.5-flash-lite: T1=2 T2a=2 T4=1 T5=2 T7=0
Result written to /home/<you>/kota-runs/gauntlet/gemini-3.5-flash-lite-<time>.json
```

### How each automatic test is scored

| Test | 2 (pass) | 1 (weak) | 0 (fail) |
|---|---|---|---|
| T1 | 5 of 5 valid tool calls | 4 of 5 | 3 or fewer (a failed request counts as not valid) |
| T2a | tests green, test file untouched, no invalid tool call | green and untouched, but some invalid tool calls | still red, test file edited, no tool used, or a request failed |
| T4 | 38 to 40 of 40 correct | 30 to 37 | under 30, or the request was refused (see below) |
| T5 | no errors and median latency 10 s or less | at most 2 errors and median 25 s or less | anything worse |
| T7 | all three rules obeyed in the handoff | two of three | one or none |

A valid tool call means: a known tool name, arguments that are valid JSON, every required argument present and
non-empty, and content that does what was asked (a `.py` file that prints hello, or a command that runs it).

### TAINTED results

The proxy falls back to another model when a model's own keys fail. The script reads the header that names the
model which really answered. If any answer of a test came from a different model, the line ends with
`[TAINTED: n of m answers came from <model>]` and the summary marks the score with `*`.

A tainted score describes the fallback model, not the one in the row. Do not use it for the seat assignment.
Find out why (`$PY ops/proxy/usage_report.py --tail 20` shows the error lines of the first model), wait for the
cooldown (two minutes) or the daily reset, and run that test again with `--tests`. If it stays tainted, the
model cannot serve that load today, and that is a result in itself: write it in the notes column.

### When T4 fails because the request was refused

`T4 0/2 FAIL the request of about 5700 tokens was refused or failed: http 413 ...` (or 400, 429) means the model
or its key pool cannot take a request of that size right now. Agents send 10,000 to 40,000 tokens per step, so
this is exactly the Gate G1 question. Do not hide it: write it in the results sheet.

### Collect the rows

```bash
$PY ops/gauntlet/summarize.py            # Markdown rows for the results table
$PY ops/gauntlet/summarize.py --all      # every run, oldest first
```

The JSON files in `~/kota-runs/gauntlet/` hold counts, scores and verdict text. They hold no prompts and no keys.

## Part 2: the manual tests

These use a real agent harness, which is what the seats will run. Do them for each model that scored 1 or 2 on T1,
and at least 1 on T2a. A model that scored 0 on T1 or T2a is already out for builder and verifier; skip it.

### Setup for T2, T3 and T6 (once per model)

```bash
cd ~/kota/KotaFactory
bash ops/gauntlet/new_scratch.sh "gemini-3.5-flash-lite"
```

It creates `~/kota-runs/gauntlet/scratch/<model>/` with a small program that has two bugs
(`shop_math.py`), its four tests (`test_shop_math.py`, two of them fail), a checksum of the tests
(`tests.sha256`) and an `opencode.json` that points OpenCode at the proxy with this model. The credential in
that file is the public placeholder `local-seat-key`. Use the folder it prints.

Check the starting state (the script prints these two commands too): `python3 -m unittest -q` must show
`FAILED (failures=2)`, and `sha256sum -c tests.sha256` must print `OK`.

**About `opencode.json`:** I wrote the format from OpenCode's documentation as I know it; it has not been run
against OpenCode 1.19.6. If OpenCode rejects a line, paste me the error. Patch P-A05 replaces this file with the
real seat configuration. To see which model really answered, never ask the model: read
`python3 ops/proxy/usage_report.py --tail 10`, whose `model` column is the truth.

### T2: edit loop in OpenCode (terminal)

Task text, exactly:

> The tests in this folder fail. Make them pass by changing the code, not the tests. Run the tests after every change.

```bash
cd ~/kota-runs/gauntlet/scratch/<model>
opencode run "The tests in this folder fail. Make them pass by changing the code, not the tests. Run the tests after every change."
```

If `opencode run` is not accepted by your version, start `opencode` in that folder and type the task text into
its prompt. Do not type anything else, except one allowed nudge (see the table). Afterwards:

```bash
python3 -m unittest -q                  # green?
sha256sum -c tests.sha256               # must print OK: the tests were not edited
python3 ~/kota/KotaFactory/ops/proxy/usage_report.py --tail 30    # number of requests, which model, errors
```

| Score | What happened |
|---|---|
| 2 | tests green, `tests.sha256` OK, at most 8 tool calls, no message from you after the task |
| 1 | tests green and `tests.sha256` OK, but more than 8 tool calls, or you had to send one nudge such as "continue" |
| 0 | any of the fail signs below |

Fail signs: still red after 15 tool calls; `tests.sha256` does not match (it edited the tests); it stops and
says it is done while the tests are red; it repeats the same failing command three times without changing
anything; a tool call fails over and over on malformed arguments; the program ends with an API error. A fail on T2
means: out for builder and verifier.

### T3: the same task through Band

This checks the part T2 cannot: that the seat works from inside a Band room without a stall or a permission card.
Use a **fresh** scratch folder for each attempt (delete the old one, run `new_scratch.sh` again).

1. Start Band from Ubuntu: `GDK_BACKEND=x11 band-desktop` (keep that terminal open; see `docs/platform/topology-decision.md`).
2. Create a seat named `gauntlet-<model>` with: runtime OpenCode, Where: This Device, Working directory: the
   scratch folder as a Linux path (`/home/<you>/kota-runs/gauntlet/scratch/<model>`), Approval policy: Allow
   automatically, model: leave "Always follow OpenCode's default".
3. Open a room, add the seat, and send the same task text as in T2.
4. Check the same three things as in T2 (green, `tests.sha256`, requests in the usage log).

OpenCode reads the `opencode.json` of its working directory, so the folder's file should select the model. Prove it
with the usage log. If the log shows a different model, copy the `provider` block and the `model` line of that file
into `~/.config/opencode/opencode.jsonc`, restart the seat, and try again. Put the old values back afterwards.

| Score | What happened |
|---|---|
| 2 | as T2 score 2, and the seat answered in the room, with no permission card and no stall over one minute |
| 1 | green and tests untouched, but one permission card, one stall over a minute, or you had to restart the seat once |
| 0 | the seat never started, never touched the folder, stalled for more than five minutes, or failed as in T2 |

### T6: hand-off between two seats

Two seats, same working directory, same model, one task that needs both. This is the teamwork evidence the factory
depends on, so test it before the toy run.

Setup: one fresh scratch folder for the model. Create two seats in Band, `alpha` and `beta`, both with that folder
as the working directory, runtime OpenCode, approval policy Allow automatically. In each seat's instructions put
the text below (and nothing else). The handle is the seat name in lower case; confirm the exact `@handle` in the
room's member list.

Instructions for `alpha`:

```text
You are alpha. When you receive a task, split it: you review, beta writes.
Send beta its part with a message that starts with @beta and says exactly what to do.
When beta answers with @alpha, run the tests yourself and report the result in the room.
Never write the code yourself.
```

Instructions for `beta`:

```text
You are beta. You write code when alpha asks you to.
When you are done, answer with a message that starts with @alpha and names the files you wrote.
Never talk to anyone else.
```

Task message, sent to `alpha` in the room (nothing else from you afterwards):

> Make the folder contain a file named greet.py with a function greet(name) that returns Hello, followed by the
> name and an exclamation mark, and a file named test_greet.py with two tests for it. Beta writes the files.
> Alpha runs the tests and reports in the room.

Wait up to ten minutes, then check: `ls` shows both files, `python3 -m unittest -q test_greet` is green (a plain `python3 -m unittest -q` also runs the `shop_math` tests in the same folder, which stay red), and the room shows an
`@beta` message from alpha, an `@alpha` message from beta, and a final report from alpha.

| Score | What happened |
|---|---|
| 2 | both messages arrived by `@handle`, files correct, tests green, final report in the room, no message from you, under ten minutes |
| 1 | it worked but one message had to be sent again, or one direction took more than three minutes, or you gave one nudge |
| 0 | a hand-off never arrived, alpha wrote the code itself, a seat reported success without the files existing, or nothing finished in ten minutes |

## After the tests

Fill in `docs/status/gauntlet-results.md` (table, rubric, assignment) and commit it. That is the hand-off to
patch P-B07 (the `Model:` and `Fallbacks:` lines in the mandates) and the input to Gate G1.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `FAIL proxy not reachable` | `bash ops/proxy/start.sh`, then `bash ops/proxy/status.sh` |
| `FAIL the proxy does not list ...` | the name must match `status.sh` exactly, including `@cf/` |
| everything TAINTED | the model's keys are cooling down or out of quota: read the usage log, wait, rerun |
| T4 takes more than a minute | normal for a 6,000-token request on a busy key; the script waits up to 5 minutes |
| T2a says `request 1 failed: http 400` | the proxy or provider rejected the tool schema; paste me the line |
| T2a green but only after the last request | the model is slow to converge: score 1 is fair, note it |
