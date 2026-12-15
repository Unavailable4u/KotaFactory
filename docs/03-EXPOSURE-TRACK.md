# 03. The Exposure track (short version)

Exposure is a backend that tracks which software an organization's deployments run, which
published advisories that software is exposed to, and which upgrades to make each day with
a limited number of maintenance slots. A simulator plays the world: a feed publishes
releases, advisories and exploit flags; teams deploy; a scanner reports what each deployment
runs; operations asks the service for one patch plan per day. **The service decides the plans.**

| Stage | New in this stage | Graded by |
|---|---|---|
| 1 | Fleet, feed, scans, exposures with fix-by days, daily patch plan | API, concurrency, restarts, state transfer, quarter loss |
| 2 | Packages in four ecosystems (own version formats and ordering), upgrades that share a slot, yanked releases, freezes, an operations dashboard in the browser | API, browser, upgrades, quarter loss, plus stage 1 |
| 3 | Releases that require other packages, top-level packages behind an exposure, reading the past (`as of` a day) | API, upgrades, quarter loss, plus earlier stages |
| 4 | Amended and withdrawn advisories, late scans, accepted risk, upgrades that fail | API, upgrades, quarter loss, plus earlier stages |

## What matters for scoring

- Shipped checks are only **3%, 9%, 8%, 6%** of stages 1 to 4. The rest are hidden.
- **Exposure score** (30%): loss on held quarters, measured between the starting policy (score 0) and zero loss. A quarter scores 0 if the service breaks a rule, answers after 1 second, or misreports. Later stages weigh more (stage N counts N/10).
- **Dashboard** (20% App): required test ids, an error state for a wrong token, no external hosts.

## Where the details live

- The real specs: `~/kota/starfield-buildathon-2026/challenges/exposure/spec/stage-N.md`.
- Our private hot-spot notes: `docs/human-only/exposure-notes.md`. **Never copy anything from it into a mandate, a template a seat reads, or a dispatch.**
- The organizer's simulator per stage: `challenges/exposure/test/world_N.py`. It is stage N's material; seats open it only when stage N starts.

## Rule for AI assistants helping us

You may read the specs to build **tooling** (for example a score estimator). Keep everything
you learn from them out of `mandates/`, `templates/`, `prompts/` (the seat-facing ones) and
anything a seat reads. Track words belong only in the dispatch text and in private notes.
