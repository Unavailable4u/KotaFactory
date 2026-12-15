# 00. Start here (Day 0, Tuesday 15 December 2026)

Everything runs inside **WSL2 (Ubuntu 24.04)**. Both of us do steps 1 to 3. Step 4 is
Member A only. Step 5 is Member B. Steps 6 and 7 are both.

## 1. Install WSL2 and Ubuntu 24.04 (Windows, PowerShell as administrator)

```powershell
wsl --install -d Ubuntu-24.04
wsl --set-default-version 2
wsl --update
```

Reboot if asked, open "Ubuntu 24.04" from the Start menu and create your Linux user.
Check from PowerShell: `wsl -l -v` must show `Ubuntu-24.04` with VERSION 2.

## 2. Base tools inside Ubuntu

```bash
sudo apt update && sudo apt install -y git unzip curl ca-certificates build-essential jq
git config --global user.name  "YOUR REAL NAME"
git config --global user.email "your-github-email@example.com"
git config --global init.defaultBranch main
git config --global core.autocrlf input
git config --global pull.rebase true
```

Use your own name and email. **That identity is what appears as the commit author.** Do
not set an AI tool as author and do not add co-author lines.

Check systemd (needed if you run Docker Engine inside WSL):

```bash
systemctl is-system-running    # "running" or "degraded" is fine
```

## 3. Keep everything in the Linux filesystem

```bash
mkdir -p ~/kota ~/kota-runs ~/kota-secrets
chmod 700 ~/kota-secrets
```

Never work from `/mnt/c` or `/mnt/e`. File I/O there is slow and breaks permissions.
(Your MiniMe `.env` lives on `E:`; step 4 reads it once and copies only the whitelisted
key names into `~/kota-secrets`.)

## 4. Member A: create the repository

```bash
cd ~/kota
unzip /mnt/c/Users/<you>/Downloads/KotaFactory.zip     # adjust the path
cd KotaFactory
git init -b main
git add -A
git commit -m "Initial repository skeleton"
```

Create an empty repository named `KotaFactory` on GitHub (private is fine; it holds no
secrets, but there is no need to publish it). Then:

```bash
git remote add origin git@github.com:<account>/KotaFactory.git     # or the https URL
git push -u origin main
```

Add Member B as a collaborator with write access.

## 5. Member B: clone

```bash
cd ~/kota
git clone <the same URL> KotaFactory
cd KotaFactory
```

## 6. Both: fill `TEAM.md`, then read `docs/01` to `docs/07`

About 45 minutes. `docs/07-PATCH-PROTOCOL.md` is the one you must read closely: it is how we
work for the next six days.

## 7. First patches (tonight)

| Member A | Member B |
|---|---|
| `P-A00` repo guards, then `P-A01` WSL2 environment and topology spike | Post the Discord questions (`docs/10-DISCORD-QUESTIONS.md`), then `P-B01` mandates v1 and lint tool |

Then follow `docs/08-SCHEDULE.md`.

## Docker in WSL2: pick one

- **Docker Desktop for Windows** with "Use the WSL 2 based engine" and your Ubuntu distro
  enabled under Settings, Resources, WSL integration. Easiest.
- **Docker Engine inside Ubuntu** (needs systemd). Follow Docker's official Ubuntu install
  page, then `sudo usermod -aG docker $USER` and restart the distro with `wsl --shutdown`.

Either way, `docker run --rm hello-world` must work **from inside Ubuntu** without sudo.
Patch `P-A01` writes the script that verifies this.
