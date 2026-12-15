# 11. Submission checklist

## Repository contents (the judged result repository)

```text
README.md      FACTORY.md      mandates/ (one file per seat)      room.json (or room-1..4.json)
usage.json     evidence/ (optional)      stage-1/ ... stage-N/ (only completed stages)
```

## Before pushing

- [ ] Final run done in a fresh room and fresh result repo; memory was empty
- [ ] Nobody touched `stage-N/` by hand; no history rewritten
- [ ] Room downloaded: console, `⋮`, Download, **Download full session**; saved unchanged as `room.json`
- [ ] `python ops/tools/scan-leaks.py <result-repo>` clean; `room.json` read by a human for private values
- [ ] `python -m harness usage <WORKSPACE> --out <result>/usage.json` (or documented why empty)
- [ ] `README.md` and `FACTORY.md` written from real numbers (patch P-B14)
- [ ] `mandates/` equals the frozen files (checksums in `docs/status/freeze.md`)
- [ ] Every seat in the room has a mandate file named after it, with `Harness:` and `Model:` lines
- [ ] `python -m harness check <result> --track exposure` is clean

## Fresh clone (the guide's own list)

- [ ] Push to a public GitHub repository, clone it elsewhere, run `bash ops/run/fresh-clone-check.sh <url>`
- [ ] `python -m harness run --track exposure --repo <clone> --all --mode isolated`: each submitted folder prints `claimed stage: N`, chain unbroken from `stage-1`
- [ ] Follow each stage's `RUN.md` by hand; open the dashboard at phone and desktop width
- [ ] Open `room.json`: two-way `@handle` exchange between two seats is really there
- [ ] Re-read every mandate: could a team building something else use it?
- [ ] Nothing private in the repository; if a credential was ever pushed, rotate it

## Submit

- [ ] Repository URL, presentation, video through the announced channel
- [ ] Keep the receipt (screenshot and message link)
- [ ] Submitted before midday on Mon 21 Dec (deadline 23:00, to be confirmed)
