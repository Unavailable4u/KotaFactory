# 06. Working in WSL2

## Rules of thumb

1. Work in the Linux filesystem (`~/kota`, `~/kota-runs`, `~/kota-secrets`). Never in `/mnt/c` or `/mnt/e`.
2. Line endings must be LF. `.gitattributes` enforces it; keep `core.autocrlf input`. A script with CRLF fails with `bad interpreter` or `\r: command not found`.
3. Give WSL enough memory. The service under test is limited to 3 GiB and the harness runs Docker, a browser and the proxy. Suggested `C:\Users\<you>\.wslconfig`:
   ```ini
   [wsl2]
   memory=12GB
   processors=6
   swap=4GB
   ```
   Then `wsl --shutdown` from PowerShell. Lower the numbers to fit your machine; keep at least 8 GB if you can.
4. Keep the machine awake during runs: Windows power settings "never sleep" on mains power, and disable the screen saver lock. A sleeping laptop stalls every seat.
5. Time sync can drift after sleep: `sudo hwclock -s` (or restart WSL) if Docker or TLS complains about time.
6. Browser for Playwright: `python -m playwright install --with-deps chromium` inside WSL.

## The open question: where do Band Desktop's seats run?

Band Desktop is the app that hosts the room and starts each seat's harness (OpenCode in our
case). The hackathon says to run the harness inside WSL2 on Windows, but it does not say
where Band Desktop's seats run. We **do not know** whether a seat started by the Windows app
can run `python -m harness`, `docker` and `git` inside WSL. This must be settled on day 0 to
day 1 by patch `P-A01` (the topology spike). Three candidate topologies:

| Topology | Band Desktop | Seats run | Result repo lives | Notes |
|---|---|---|---|---|
| **T1** | Windows app | on Windows, shell reaches WSL through a wrapper | Linux filesystem, path used as `\\wsl.localhost\Ubuntu-24.04\home\...` by Windows tools | Git on a UNC path can complain ("dubious ownership"); slow; needs wrapper for harness and docker |
| **T2** | Linux build of Band Desktop **inside** WSL2 (WSLg) | in WSL | Linux filesystem | Cleanest if a Linux build exists and WSLg shows it; the guide mentions Linux hosts for sandboxes, so a Linux build may exist: check the install page |
| **T3** | Windows app | on Windows | Windows drive, e.g. `E:\kota\band-work\result`, used from WSL as `/mnt/e/kota/band-work/result` | Simple paths for both sides; slower file I/O; Docker bind mounts from `/mnt` work but can be slow |

The spike's pass criteria (all three must hold from **inside a seat**, not from your own terminal):

1. `git status` works in the result repository path the seat was given.
2. `docker ps` works.
3. `python -m harness --help` works using the kickoff venv.

Record the decision in `docs/platform/topology-decision.md` (created by `P-A01`). If no
topology passes all three, ask on Discord how other WSL2 users did it before investing more.

## Networking between Windows and WSL

- The proxy listens on `127.0.0.1:4000` inside WSL. Windows apps can usually reach it at `localhost:4000` through WSL's localhost forwarding. If a Windows-side seat cannot, enable mirrored networking in `.wslconfig` (`networkingMode=mirrored` under `[wsl2]`, newer WSL builds) or bind the proxy to `0.0.0.0` and restrict by firewall.
- Never bind the proxy to a public interface without a firewall rule.

## Secrets and seats

Seats must not be able to read `~/kota-secrets`. In T2/T3 that means a separate Linux user
that owns the vault and runs the proxy (`sudo adduser kotavault`), with the seats running as
your normal user and the vault folder `chmod 700` owned by `kotavault`. Patch `P-A03`
documents the exact steps.

## Handy commands

```bash
wsl -l -v                       # (PowerShell) list distros and versions
wsl --shutdown                  # (PowerShell) restart everything after .wslconfig edits
explorer.exe .                  # open the current Linux folder in Windows Explorer
code .                          # VS Code with the WSL extension, if installed
docker info | head              # confirm Docker reaches the daemon
df -h ~                         # free disk in WSL
```
