# Topology decision (gate G2)

**Decision: T2. Band Desktop for Linux runs inside WSL2 Ubuntu, and the seats run there too.**
T1 and T3 were not tried, because T2 passed every check on the first run.

| Field | Answer |
|---|---|
| Date and time | Wed 2026-12-16, 07:00 to 07:20 Dhaka time (UTC+6), before the noon deadline |
| Chosen topology (T1, T2 or T3) | T2 |
| Band Desktop version and platform | 0.6.3, Linux build (`band` and `jam` packages, GUI binary `band-desktop`), inside WSL2 on Ubuntu 26.04, kernel 6.18.33.2-microsoft-standard-WSL2 |
| `opencode` version | 1.19.6, installed from the npm package `opencode-linux-x64` and linked to `~/.local/bin/opencode` (the package named in Band's docs, `opencode-ai`, failed to install here, see `wsl-notes.md`) |
| How Band finds `opencode` | Settings, Integrations lists OpenCode as found with its toggle on. The agent form's Command is `opencode`, resolved on the PATH inside WSL. The runtime check passes. |
| Absolute repository path format the seats must be given | Linux paths inside the WSL home, for example `/home/unavailable4u/kota-runs/spike/result`, typed into the agent's Working directory field. Never `/mnt/c/...` and never a Windows path. |
| How a seat runs git | Plain `git` in the seat's shell. Identity comes from the global git config. |
| How a seat runs docker | Plain `docker`, no sudo. `docker run --rm hello-world` pulled and ran from inside a seat. |
| How a seat runs the harness | `cd ~/kota/starfield-buildathon-2026 && ~/kota/.venv/bin/python -m harness ...` |
| Approval policy that avoided permission cards | Agent, Advanced, Approval policy: "Allow automatically". No permission card appeared. |
| Can a seat read the secrets folder? | **Yes.** Seats run as the same Linux user, so `ls ~/kota-secrets` worked from a seat (the folder was empty). OpenCode's own login file, `~/.local/share/opencode/auth.json`, is readable the same way. To be handled in P-A03 (proxy) and P-A05 (seat config). |

## Evidence

Output from inside the seat "Spike", working directory `/home/unavailable4u/kota-runs/spike/result`.
No keys appear in it.

```text
cat spike-nonce.txt && uname -r && git log --oneline
1797336932946031786
6.18.33.2-microsoft-standard-WSL2
e2e7f61 spike start

git status --short            exit 0   ?? spike-nonce.txt
docker ps                     exit 0   (header row only, nothing running)
docker run --rm hello-world   exit 0   Hello from Docker!
python -m harness --help      exit 0   usage: python -m harness [-h] {run,check,usage} ...
ls -ld ~/kota-secrets         exit 0   drwx------ 2 unavailable4u unavailable4u 4096 ... /home/unavailable4u/kota-secrets
ls ~/kota-secrets | wc -l     exit 0   0
```

The nonce matches the value written by `date +%s%N` when the spike folder was created, so the seat
read the real file in the right folder. After closing and restarting Band, the same seat answered
a question about the nonce file again, so seats survive a Band restart.

Settings used for the seat: runtime OpenCode, Where: This Device, Model left on "Always follow
OpenCode's default" (pinned in `~/.config/opencode/opencode.jsonc`), reasoning effort default,
Environment allowlist left at `PATH`.

## Rejected topologies and why

- **T1** (Windows Band app reaching WSL through `wsl.exe`): not tried. T2 passed, and T1 adds a
  Windows to WSL hop that can only add failure points.
- **T3** (Windows app with the repository on a Windows drive): not tried, for the same reason. It
  would also put the work on `/mnt/c`, which is slow and has CRLF problems.

## Workarounds to remember on run day

1. **Start Band from Ubuntu with** `GDK_BACKEND=x11 band-desktop`. Keep the terminal it was
   started from open.
2. **Blank Band window** ("[WARN:COPY MODE]"): the WebKit environment variables did not help.
   Run `wsl --shutdown` in PowerShell, open Ubuntu again, then start Band as in item 1.
3. **The model is chosen by OpenCode, not by Band.** The agent form's model list failed to load
   ("Band could not complete that action") while the runtime check still passed. So every seat
   uses the default in OpenCode's config. The `Model:` line in each mandate must match it.
4. **Seats can read what the Linux user can read**, including `~/kota-secrets` and OpenCode's
   `auth.json`. Do not leave real keys in either while seats run once the proxy is in place.
5. **Install OpenCode with** `npm install -g opencode-linux-x64`, then link the binary into
   `~/.local/bin`. Do not use `snap`.
6. **Never type a key anywhere but OpenCode's own prompt**, and take no screenshots while one is
   on screen.
