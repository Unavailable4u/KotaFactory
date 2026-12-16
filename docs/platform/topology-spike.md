# Topology spike: where do Band seats run?

**Question:** can a seat started by Band Desktop run git, docker and the harness?
**Answer goes in:** `docs/platform/topology-decision.md` (gate G2, Wednesday noon).

A topology **passes** only if all three work **from inside a seat**, not from your terminal:

1. `git status` in the result repository path the seat was given.
2. `docker ps`.
3. `python -m harness --help` using the kickoff venv.

| Topology | Band Desktop | Seats run in | Result repository on |
|---|---|---|---|
| T1 | Windows app | Windows, reaching WSL through `wsl.exe` | Linux filesystem |
| T2 | Linux app inside WSL (WSLg) | WSL | Linux filesystem |
| T3 | Windows app | Windows | Windows drive |

**Order:** T2, then T1, then T3. T2 has the simplest paths. Give each about 90 minutes.
If one passes cleanly you may stop; write "not tested" for the others.

Band's screens may differ slightly from the labels below. Current pages:
`https://docs.band.ai/band-desktop/install`, `/agents`, `/rooms` and `/troubleshooting`
under `https://docs.band.ai/band-desktop`. The hackathon tool is band.ai (formerly "Jam");
an unrelated macOS app is also called Band.

## 0. Before any topology

1. `bash ops/platform/setup-wsl.sh`, then `bash ops/platform/doctor.sh` with no FAIL.
2. A Band account, and one model key you already hold for the seat to think with.
3. A throwaway repository for T1 and T2 (T3 makes its own):

```bash
mkdir -p ~/kota-runs/spike/result
cd ~/kota-runs/spike/result
git init -b main
git commit --allow-empty -m "spike start"
date +%s%N > spike-nonce.txt && cat spike-nonce.txt   # remember the last 4 digits
echo "$HOME"                                          # your Linux home path
```

## 1. Is there a Linux build of Band Desktop?

On 15 Dec 2026 the install page listed Windows 64-bit (`jam-windows-x64-setup.exe`) and
Linux 64-bit x86: `.deb` (two files, `band-amd64.deb` and `jam-amd64.deb`), `.rpm` and an
AppImage. It did **not** mention WSL, so T2 is possible but not documented as supported.
Recheck the install page under "Download Band Desktop" before you start.

## 2. Where `opencode` must be installed

Band looks for each agent's program on the PATH of the machine it runs on.

| Topology | Install `opencode` in |
|---|---|
| T1 and T3 | Windows (Windows PATH). Nothing extra in WSL |
| T2 | WSL only |

Both, if you test T2 and also T1 or T3.

Band's OpenCode documentation names the package `opencode-ai`:

```bash
npm install -g opencode-ai
```

OpenCode's own site now promotes version 2 under another package name, `@opencode/cli`.
Start with the one Band names, keep only one installed, and record `opencode --version`.

Sign in once, on the same side as the install:

```bash
opencode auth login      # pick one provider whose key you hold
```

The key is typed at the prompt and stored by OpenCode outside any repository. **Never paste a
key into a Band room.** A seat could read that stored file, so log out when the spike is
done (`opencode auth logout`). The proxy replaces this later.

Pick a model that accepts large requests. A small free tier can reject the first message;
that is a model limit, not a topology failure, so switch model and retry.

## 3. Steps shared by all topologies

1. **Settings > Integrations:** switch OpenCode on. Check the file path its row shows. If it
   says not found, use **Locate…** or the folder control to enter the full path.
2. **Agents > New agent.** Identity: name `Spike`. Runtime: **OpenCode**, Where:
   **This Device**, choose the model, **Working directory:** the path for this topology.
   Under **Advanced**, Approval policy: **Allow automatically**.
3. Wait for "Runtime check passed". If it fails, write down which line failed.
4. **Rooms > New**, add the agent, **Create room**.
5. Send the message below, typing `@` to mention the agent, with the commands of the
   topology filled in.

```text
Run each command below in your shell, one at a time, from your working directory.
Do not fix, install or change anything. For each one, post the command, its exit code
and its raw output.
<commands of the topology>
```

Check the tool calls Band shows, not only the reply: a model can describe a command it never
ran. Note every **Permission needed** card. In the judged run nobody may click one.

## T2: Band Desktop for Linux inside WSL

Configure:

1. PowerShell: `wsl --update`. In Ubuntu, `echo "$WAYLAND_DISPLAY"` must print something.
2. Download both `.deb` files with your Windows browser, then in Ubuntu:

```bash
cp /mnt/c/Users/<you>/Downloads/{band,jam}-amd64.deb ~/
sudo apt install ~/band-amd64.deb ~/jam-amd64.deb
band-desktop
```

3. Sign in. If no browser opens, try `export BROWSER=wslview` and start Band again.
   Start it with `GDK_BACKEND=x11 band-desktop`. If the window stays blank, run
   `wsl --shutdown` in PowerShell and start again (the WebKit variables did not help us).
4. In a second terminal: `band doctor`.
5. Install and sign in OpenCode **in Ubuntu** (section 2):
   `npm install -g opencode-ai`. If that fails with EBADPLATFORM, use the workaround in
   `wsl-notes.md` (`opencode-linux-x64` plus a link in `~/.local/bin`).
6. Keep that terminal open. WSL can stop the distribution when nothing holds it.

Working directory: `/home/<you>/kota-runs/spike/result`

Commands:

```bash
cat spike-nonce.txt && uname -r
git status
docker ps
cd ~/kota/starfield-buildathon-2026 && ~/kota/.venv/bin/python -m harness --help
test -r ~/kota-secrets && echo "secrets folder readable" || echo "secrets folder blocked"
```

## T1: Windows app, shell reaches WSL

Configure:

1. Install Band Desktop for Windows. Install Node.js for Windows, then OpenCode in PowerShell
   and sign in there (section 2).
2. Working directory: `\\wsl.localhost\Ubuntu-24.04\home\<you>\kota-runs\spike\result`
3. If the runtime check rejects that path, record it, then map it to a drive letter in
   PowerShell, `net use W: \\wsl.localhost\Ubuntu-24.04`, and use
   `W:\home\<you>\kota-runs\spike\result`.

The wrapper is `wsl.exe`. Commands:

```text
wsl.exe -d Ubuntu-24.04 -- bash -lc "cd ~/kota-runs/spike/result && cat spike-nonce.txt && git status"
wsl.exe -d Ubuntu-24.04 -- bash -lc "docker ps"
wsl.exe -d Ubuntu-24.04 -- bash -lc "cd ~/kota/starfield-buildathon-2026 && ~/kota/.venv/bin/python -m harness --help"
wsl.exe -d Ubuntu-24.04 -- bash -lc "test -r ~/kota-secrets && echo readable || echo blocked"
git status
```

The last line is Windows git on the network path. It is for information. If it reports
"dubious ownership", run on Windows the `safe.directory` command that git prints.

## T3: Windows app, repository on a Windows drive

The examples use `E:`. Replace it with a drive you have. Doctor flags `/mnt/` paths by
design; this topology breaks that rule on purpose.

Configure:

1. Windows Band Desktop and Windows OpenCode as in T1. Git for Windows installed.
2. In Ubuntu:

```bash
mkdir -p /mnt/e/kota/band-work/result
cd /mnt/e/kota/band-work/result
git init -b main
git config core.autocrlf input
git config core.filemode false
git commit --allow-empty -m "spike start"
date +%s%N > spike-nonce.txt && cat spike-nonce.txt
```

3. Working directory: `E:\kota\band-work\result`

Commands:

```text
type spike-nonce.txt
git status
docker ps
wsl.exe -d Ubuntu-24.04 -- bash -lc "cd ~/kota/starfield-buildathon-2026 && ~/kota/.venv/bin/python -m harness --help"
wsl.exe -d Ubuntu-24.04 -- bash -lc "cd /mnt/e/kota/band-work/result && git status"
wsl.exe -d Ubuntu-24.04 -- bash -lc "test -r ~/kota-secrets && echo readable || echo blocked"
```

## 4. Record

| | T2 | T1 | T3 |
|---|---|---|---|
| Runtime check passed | | | |
| Nonce matches (right folder) | | | |
| 1. `git status` | | | |
| 2. `docker ps` | | | |
| 3. `python -m harness --help` | | | |
| Permission cards seen | | | |
| Secrets folder readable by seat | | | |
| `opencode` version | | | |
| Time spent | | | |
| Problems | | | |

"Secrets folder readable" does not fail the spike. It is expected for now and is fixed
with a separate user when the proxy is set up.

## If nothing passes

Ask in the BAND Discord how other WSL2 teams run seats **before** spending more time. Send
the failing command, its output and the `band doctor` result. Read them first: no keys.
