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
| The Command field accepts the absolute path of a program and starts it with Band's own arguments | **Not checked.** Needs Band on the run host. Smoke items 3 and 4 decide |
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
| lead, builder, specialist | `gemini-3.1-flash-lite` |
| verifier, critic | `@cf/openai/gpt-oss-120b` |

The table lives in `ops/platform/render-opencode-config.sh`. When the assignment changes, edit it there and run
`--check`, which also compares the `Model:` line of each mandate (patch P-B07 fills those in; until then
`--check` warns).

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
4. **Model:** leave "Always follow OpenCode's default" (the model list does not load; the seat's config decides).
5. **Working directory:** the absolute Linux path of the result repository, `/home/<you>/kota-runs/<label>/result`.
   Never `/mnt/...` and never a Windows path.
6. **Advanced:** Approval policy **Allow automatically** (the documented starting value for OpenCode agents).
   Leave the Environment allowlist at `PATH`, as in the spike.
7. Wait for "Runtime check passed", then create the agent. If the check fails after you changed the Command, write
   down the failing line and go to section 7.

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
