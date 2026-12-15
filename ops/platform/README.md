# ops/platform

Run from the repository root, inside WSL2 Ubuntu 24.04, as your normal user.

```bash
bash ops/platform/setup-wsl.sh   # install and prepare; safe to run again
bash ops/platform/doctor.sh      # PASS/WARN/FAIL table; exit code 1 on any FAIL
```

| Variable | Default | Holds |
|---|---|---|
| `KOTA_HOME` | `~/kota` | kickoff clone and `.venv` |
| `KOTA_RUNS` | `~/kota-runs` | result repositories |
| `KOTA_SECRETS` | `~/kota-secrets` | keys, mode 700 |

Docker is not installed by these scripts; pick an option in `docs/00-START-HERE.md`.

Use the kickoff venv like this:

```bash
cd ~/kota/starfield-buildathon-2026
~/kota/.venv/bin/python -m harness --help
```

Next: run `docs/platform/topology-spike.md` and record the answer in
`docs/platform/topology-decision.md`. Pitfalls are listed in `docs/platform/wsl-notes.md`.
