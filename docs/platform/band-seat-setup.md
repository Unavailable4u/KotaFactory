# Band seat setup (P-A05)

How to create the seats in Band Desktop so that each one reaches the proxy, uses its own model, commits under
its own name and never shows a permission card. It assumes topology T2 (`docs/platform/topology-decision.md`):
Band Desktop and the seats both run inside WSL2. After creating the seats, run `ops/platform/seat-smoke.md` once
per seat, in a throwaway repository, never in the judged room.

## 1. What is checked and what is not

| Claim | Status |
|---|---|
| `OPENCODE_CONFIG` selects the seat's config; a project `opencode.json` overrides it; `OPENCODE_CONFIG_CONTENT` overrides both | **Checked** on 17 Dec 2026 with `opencode debug config` on OpenCode 1.19.6 |
| The permission keys (`edit`, `bash`, `webfetch`, `external_directory`, `doom_loop`, `read`, `question`, `"*"`) are accepted; a wrong value is rejected. `enabled_providers: ["kota"]` leaves only the three proxy models in `opencode models` | **Checked**, same way. Docs used: `https://opencode.ai/v1/docs/config` and `https://opencode.ai/v1/docs/permissions`. The pages **without** `v1` describe version 2, which has other key names |
| A seat started through `bin/opencode-<seat>` talks to the proxy address with the seat's model, runs `bash` with no permission card, sees `GIT_*` in its shell and commits as the seat | **Checked** outside Band, against a stand-in server, for `lead` and `critic`. The other three programs differ only in the seat name and model |
| The agent form has a **Command** field, default `opencode`, resolved on the PATH inside WSL | **From your spike** (`topology-decision.md`, Band 0.6.3). Band's public docs list no Command field for OpenCode agents (checked 17 Dec), so trust the spike, not the docs |
| The Command field accepts the absolute path of a program | **Checked** in Band 0.6.3 on 18 Dec 2026 (run on the laptop): all four seats then used their own model (usage log) and committed as `<seat> <seat>@example.invalid`, so the wrapper's `GIT_*` layer reached the seat |
| The agent form also needs **Arguments** = `acp` | **Checked.** Without it the runtime check fails with "ACP protocol handshake did not become ready within 30s": the wrapper passes no arguments to `opencode`, which then starts its terminal screen. `opencode-<seat> acp` answers an ACP `initialize` with `agentInfo` OpenCode 1.19.6 |
| `agent.build.steps` stops a seat after that many model steps | **Checked** in Band with a cap of 3: the lead ran three tool calls and posted "I have reached the maximum number of steps allowed for this agent." and what was left. Not checked: whether the count restarts with each wake-up |
| A seat ends its turn after Band's no-reply tool | **False for `gemini-3.1-flash-lite`**, true so far for `@cf/openai/gpt-oss-120b`; section 8 |
| The agent form's model list | **Does not load** in the spike, so the Model field stays on "Always follow OpenCode's default" and the seat's own config picks the model |
| Seats cannot read the keys | **False today** (same Linux user); see section 6 |
| What a seat does after Band's idle stop (600 seconds without activity, then restarted on the next message; Band docs, under Settings, Runtime, "Stop idle agents after (seconds)") | **Not checked** whether a restarted seat keeps its memory. The spike showed a seat surviving a Band restart |

## 2. How it is built, and why

Every seat is a Band agent whose **Command** is a small program, `~/kota/seats/bin/opencode-<seat>`. It sets
two things and then starts OpenCode with whatever arguments Band gave it:

- `OPENCODE_CONFIG` = `~/kota/seats/config/<seat>.jsonc`: the proxy as the only provider
  (`http://127.0.0.1:4000/v1`, the placeholder key `local-seat-key`), the seat's model, every permission allowed.
- `GIT_AUTHOR_*` and `GIT_COMMITTER_*` = the seat name and `<seat>@example.invalid`. Git uses these before any
  `git config`, so the human's global identity (what the spike's seat used) is not used.
- `agent.build.steps`, a per-seat cap on model steps per wake-up (the table is in the render script). It is a safety
  net for the loop in section 8, not a way to end a turn.

OpenCode reads its configuration in this order, later overriding earlier (version 1 docs, confirmed with
`opencode debug config`): global `~/.config/opencode/opencode.json(c)`, then `OPENCODE_CONFIG`, then the project's
`opencode.json`, then `OPENCODE_CONFIG_CONTENT`. All seats of a run share one working directory (the result
repository) and the models differ by seat (builder and critic must be different families), so neither the global
file nor a project file can choose the model. A per-seat `OPENCODE_CONFIG` can, and it keeps every seat setting
out of the result repository. (The gauntlet's scratch folders could use a project `opencode.json` because each
had one seat.)

**The result repository must never contain an `opencode.json`:** it would override the seat's model and the
checker may flag it. Smoke item 6 looks for one.

| Seat | Model (from `docs/status/gauntlet-results.md`, section 4) |
|---|---|
| lead | `gemini-3.5-flash-lite` |
| builder, specialist | `gemini-3.1-flash-lite` |
| verifier, critic | `@cf/openai/gpt-oss-120b` |

The table lives in `ops/platform/render-opencode-config.sh`. When the assignment changes, edit it there and run
`--check`, which also compares the `Model:` line of each mandate (patch P-B07 fills those in; until then
`--check` warns).

**Decided on 18 Dec 2026:** the lead moved from `gemini-3.1-flash-lite` to `gemini-3.5-flash-lite`, because the first
cannot end a turn in the lead seat (section 8); the builder stays on `gemini-3.1-flash-lite` (the largest pool, loops
bounded by the step cap), and `gpt-oss` does not have the daily budget for more seats. `docs/status/seat-models.md`
and the mandates' `Model:` lines belong to Member B and must change with this; until they do, `--check` reports a
mismatch for the lead. The record is in `patches/status/P-A05.md`.

## 3. Before creating seats (once, in Ubuntu)

```bash
cd ~/kota/KotaFactory && git pull --rebase
bash ops/proxy/start.sh                                  # skip if it is running
bash ops/proxy/status.sh                                 # "3 of 3 models OK"
bash ops/platform/render-opencode-config.sh              # writes ~/kota/seats/{config,bin}; never overwrites
bash ops/platform/render-opencode-config.sh --check      # no FAIL; WARN for placeholder mandates is expected
opencode auth list                                       # then: opencode auth logout   (for each provider listed)
```

You already have `~/.config/opencode/opencode.jsonc` from the spike (it pinned a model). Leave it alone for now:
the seat's `OPENCODE_CONFIG` overrides it, and `enabled_providers` hides every other provider. Only the fallback
in section 7 replaces it (`--global --force` moves it to `*.bak-<time>`, never deletes it).

A throwaway repository for the smoke test (the real result repository comes from `ops/run/new-run.sh`, P-A06):

```bash
mkdir -p ~/kota-runs/smoke-01/result && cd ~/kota-runs/smoke-01/result
git init -b main && git commit --allow-empty -m "smoke start"
pwd                                                       # the Working directory for the seats
```

Start Band with `GDK_BACKEND=x11 band-desktop` and keep that terminal open (see the topology decision).

## 4. Create each seat

Agents, **New agent**, once per seat (lead, builder, verifier, critic; specialist only if used):

1. **Identity.** Name exactly the mandate file name in lower case: `lead`, `builder`, `verifier`, `critic`.
   Band shows the handle under the fields. It must equal the mandate name; if not, use **Change handle**.
2. **Runtime:** OpenCode. **Where:** This Device.
3. **Command:** replace `opencode` with the full path from the script's last lines, for example
   `/home/<you>/kota/seats/bin/opencode-lead`.
4. **Arguments:** `acp`. Leave it empty and the runtime check fails after 30 seconds (section 7).
5. **Model:** leave "Always follow OpenCode's default" (the model list does not load; the seat's config decides).
6. **Working directory:** the absolute Linux path of the result repository, `/home/<you>/kota-runs/<label>/result`.
   Never `/mnt/...` and never a Windows path. **Do not leave it blank:** Band then silently uses a managed folder
   under `~/Jam/<id>/`, where `git` says "not a git repository" and files land outside the result repository.
7. **Advanced:** Approval policy **Allow automatically** (the documented starting value for OpenCode agents).
   Leave the Environment allowlist at `PATH`, as in the spike.
8. Wait for "Runtime check passed", then create the agent. If the check fails after you changed the Command, write
   down the failing line and go to section 7.
9. **Check the folder.** Open the agent's Overview: its **Folder** must be the result repository. If it is not, set
   it under the Runtime tab, **Working directory**, and restart the agent. Do this for every seat; the form
   does not warn.

An agent you stopped shows **Start** instead of Stop; the room logs "Resumed <seat>". Restart alone does not bring a
stopped agent back.

## 5. Put every seat in the room before the first handoff

Rooms, **New**, add all seats of the run in the same step, create the room. The Participants panel must list
every seat with the handle you expect (`lead`, `builder`, ...). Only then send the first message. A seat added
later, or a handle that differs from the mandate name, breaks the `@handle` hand-offs, and in the judged run
nobody may repair that by hand.

## 6. Git identity and secrets

**Identity.** Three layers, strongest first. (1) The program's `GIT_*` variables, which beat the human's global
identity. (2) The `git -c user.name=... -c user.email=... commit` line that every mandate already carries, which
needs nothing from Band. (3) The `Seat:` trailer in every commit message. Smoke item 4 prints `%an` and `%ae` of a
seat's commit; if it shows the human's name, layer 1 did not reach the seat and layer 2 carries it. Write down
which one worked.

**Secrets.** Today a seat runs as your Linux user, so it **can** read `~/kota-secrets`, the proxy's
`/proc/<pid>/environ` and OpenCode's `~/.local/share/opencode/auth.json`. Smoke item 5 expects all of that to be
blocked, and only the separate vault user (level 2 in `docs/platform/proxy.md`, needs `sudo`) achieves it. Do it
deliberately, before the final run and not in the middle of one, then check that `sudo -n true` is refused. Also
run `opencode auth logout` for every provider. If you stay on level 1, write it in `patches/status/P-A05.md`; item
5 then stays open and the only protection is the mandates' rule.

## 7. If something does not work

| Symptom | Cause and fix |
|---|---|
| Band rejects the Command path, or ignores it (smoke item 3 shows another model, item 4 the human's name) | Fallback: `bash ops/platform/render-opencode-config.sh --global --force`. This pins the builder's model in the global file, as the spike did, so **every seat runs `gemini-3.1-flash-lite`** and builder and critic share a family. Tell Member B, because the `Model:` lines and the "different family" rule change. Layer 2 of the identity (the mandate's `git -c`) then carries commits |
| Band appends arguments the program mishandles | The program passes every argument straight to `opencode`. Run `~/kota/seats/bin/opencode-lead --version` by hand: it must print `1.19.6`. Nothing may be printed before the exec, because Band talks to the program over its standard streams |
| A seat shows a "Permission needed" card | Approval policy is not "Allow automatically", or the seat is not using its config. Run `OPENCODE_CONFIG=~/kota/seats/config/lead.jsonc opencode debug config` and read the `permission` block |
| Wrong model in the usage log | The seat did not load its config (Command not used), or an `opencode.json` sits in the working directory |
| `--check` says the proxy does not list a model | `bash ops/proxy/status.sh`; the name must match exactly, including `@cf/` |
| Seat silent after a quiet spell | Band stops an owned OpenCode agent after 600 seconds without activity and restarts it on the next message. Raise the idle timeout under Settings, Runtime for a run, and check item 1 of the smoke test again after a ten minute pause |
| Blank Band window, model list fails | See "Workarounds to remember on run day" in `topology-decision.md` |
| Runtime check: "ACP protocol handshake did not become ready within 30s" | **Arguments** is empty. Set it to `acp` (section 4, step 4) |
| A seat's git commands say "not a git repository", or its files are missing from the result repository | Its Working directory was blank or wrong and Band used `~/Jam/<id>/`. Fix it under the Runtime tab and restart (section 4, step 9) |
| A seat keeps calling `jam-runtime_jam_no_reply` ("Failed: jam-runtime_jam_no_reply ×14" in Troubleshoot, Activity), one model request every two seconds | Section 8. Press Stop on the agent; the step cap would end it, but at a cost |
| The room shows "I have reached the maximum number of steps allowed for this agent." | The seat hit its step cap (render script, `seat_steps`): a loop, or honest work that needs more. Look at the turn with `ops/platform/session-summary.py` before raising the number |

## 8. Seats that cannot end a turn (the no-reply loop)

**What happens.** Band gives every seat a tool for messages that need no answer; OpenCode lists it as
`jam-runtime_jam_no_reply`. Its result is `"Band will not post a reply. End the turn without a final answer."`, so
the seat is meant to finish with an empty reply. `gemini-3.1-flash-lite` does not: it calls the tool again, with
reasons such as "Acknowledged." or "Already answered.", one model request about every two seconds, until something
else stops it. Band marks those calls "Failed" in the agent's Troubleshoot, Activity view.

**Observed on 18 Dec 2026** (Band 0.6.3, OpenCode 1.19.6, run on the laptop; counts from `usage_report.py` and
`opencode export`):

| What | Result |
|---|---|
| lead on `gemini-3.1-flash-lite`, one room hand-off, no cap | about 170 requests in six minutes, 165 no-reply calls, about 7.5M prompt tokens (90% of that day's use of the model). A 429 that sent one request to `gpt-oss` ended it |
| the same lead, a second hand-off, with an instruction to end the turn after asking | 59 requests, 37 no-reply calls, stopped by hand. **The instruction did not help**; do not put it in the mandates |
| builder on `gemini-3.1-flash-lite`, one toy exchange (about five wake-ups) | 44 requests, 38 no-reply calls, ended on its own |
| lead on `@cf/openai/gpt-oss-120b`, builder still on Gemini | lead 8 requests, no loop, about a minute |
| lead and builder both on `@cf/openai/gpt-oss-120b` | 10 requests for the whole hand-off, no loop, the Gemini count did not move |
| lead on `gemini-3.5-flash-lite`, builder on `gpt-oss` | 7 requests for the lead, about a minute, no loop, no stop message, the report reached the person who asked |
| lead on `gemini-3.5-flash-lite`, builder on `gemini-3.1-flash-lite` (the T6 task) | lead 5 requests, builder 12 requests, no loop; the delivery problem of section 9 appeared instead |
| verifier and critic on `@cf/openai/gpt-oss-120b` | 6 to 9 requests for the whole smoke task, no loop |
| `agent.build.steps` of 3 on the lead | three tool calls, then the stop message (posted to the room) |

**What it means.**

- The step cap stays in every seat's config as a safety net: values in `seat_steps` of the render script (lead 25,
  builder and specialist 60, verifier and critic 40). They are first guesses. A cap that stops honest work breaks a
  hand-off, and in the judged run nobody may repair it by hand, so after the toy run check the turns with
  `ops/platform/session-summary.py` and keep a margin above the busiest turn.
- The cap does not fix the loop: every wake-up that needs no reply on a Gemini seat can cost up to the cap in
  requests (25 to 60 at 25,000 to 45,000 prompt tokens each). Budget, from `ops/proxy/policy.json`: 500 requests per
  project per day for each Gemini id (6 projects), and for `gpt-oss` about 15 steps of 20,000 tokens per account per
  day (12 accounts, about 180 steps, about 3.6M tokens). The day's `gpt-oss` use before the toy run ended was
  108 requests and 1.1M prompt tokens. So all five seats on `gpt-oss` cannot work for a real run, and Gemini seats
  that loop on every wake-up spend the Gemini budget. Which seat gets which model is therefore open
  (`patches/status/P-A05.md`).
- Not known: why `gemini-3.1-flash-lite` cannot end the turn; whether a model setting would fix it; whether the
  step cap counts per wake-up or per session; how many wake-ups a real run produces. `gemini-3.5-flash-lite` ended
  its turns in both lead tests (one sample each); it is not allowed for the builder (T2 = 0). The builder stays on
  `gemini-3.1-flash-lite` and still calls the no-reply tool after it has finished (38 calls in 44 requests over five
  wake-ups on 18 Dec), bounded by its step cap.
- Addressing: with the lead on `gpt-oss`, its last message after the builder's answer was addressed to `@builder`
  (the seat that woke it), not to the person who had asked. The dispatch prompts and mandates must name who gets
  the report.

**Looking at a seat's turns.** Seats share one OpenCode database, and `session list` shows only the sessions of
the folder you run it from:

```bash
cd ~/kota-runs/<label>/result
~/kota/seats/bin/opencode-<seat> db "select id, model, tokens_input, datetime(time_updated/1000,'unixepoch','+6 hours') as local from session order by time_updated desc limit 6"
~/kota/seats/bin/opencode-<seat> export ses_XXXX > ~/<seat>-session.json     # the id whose model is the seat's
python3 ~/kota/KotaFactory/ops/platform/session-summary.py ~/<seat>-session.json
```

It prints steps and tool calls per turn, the most repeated tool and what it returned. The usage log has no seat
name, so to count one seat's requests, take `usage_report.py` before and after with only that seat busy.

## 9. Delivering messages between seats (the lost report)

**What happened (18 Dec 2026, T6 with the real seats, lead `gemini-3.5-flash-lite`, builder `gemini-3.1-flash-lite`).**
The lead sent the task to `@builder` with `band send` (Band answered `sent`). The builder wrote both files, ran the
tests, wrote `@<lead> I have created ...` as its **answer text**, and then called Band's no-reply tool on the lead's
message with the reason "Work completed and reported to @lead". That tells Band to post no reply, so the text never
reached the room and the lead was never woken. Ten minutes later the files and green tests were there and nothing
else. The same seat had delivered earlier replies when it did not call the no-reply tool after them.

**The fix that worked.** Both Instructions tabs got a rule: send every message to another seat with the `band send`
command through the bash tool, check that the output says `sent`, and never tell Band that a message you answered
needs no reply. On the retest (11:57) the hand-off went lead, builder, lead, person in about a minute, the files
and 2 tests were right, and nobody typed anything after the first message. Seen with it: the lead sent the same
`@builder` message three times, the builder reported twice, the lead reported twice (noise, no harm).

**Plain wording for the mandates and dispatch prompts** (no tool names, so the mandate linter has nothing to flag):

> Send every message to another seat with the band send command through bash. Check that the output says sent.
> Do not report only in your answer text. Once you have answered or sent something about a message, never tell
> Band that the message needs no reply.

The mandates and prompts on main do not say this yet (checked 18 Dec). It is Member B's file to change. Until it is
there, a real run can lose a report the same way, and nobody may repair a hand-off by hand in the judged run.

**Also seen the same day.** Band stops an idle owned agent after 600 seconds (log: "reaper stopped owned runtime ...
reason=idle"). The next message starts a new session: "Your previous session in this room could not be restored. You
are continuing it in a new session. You do not remember the earlier conversation", with a short summary only. For a
run, raise the idle timeout (Settings, Runtime) to its maximum so that no seat forgets its work in the middle.
