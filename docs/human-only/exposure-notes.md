# Exposure hot spots (human-only, for retros)

> **Do not paste any of this into a mandate or into the dispatch.** It names track detail (mandates) and carries material from later stages (the dispatch rules). Use it only for ourselves, to judge practice runs and to understand why a seat failed. Do not open later stages in the room before their time.

**Stage 1: the service and its guarantees**
- Order of checks when several errors apply: token, permission, path ids, body, repeated key, stale time, state.
- Time never comes from the clock; the highest accepted day rises only on a 200 or 201.
- Retry keys are scoped to the caller, survive a token change and a restart, replay refusals too, and are recognised before the stale-time check.
- Durability across a hard kill; export and import including completed responses.
- Exposure open/close semantics: fix-by is fixed at open; a re-opened exposure is a new one.
- The plan rules 3 and 4 and the weight formula. Beating the starting policy is where the Exposure score comes from.
- 50 concurrent requests, 1 second limit, at the stated data volume.

**Stage 2: ecosystems and the dashboard**
- Three ecosystems with their own version grammar and ordering; "the same version" means neither is older, even if written differently; records keep the text as given. Property tests on the comparators pay for themselves.
- Upgrades to one version of one non-plain package share a slot; yanked releases; freezes; importing a stage-1 export.
- Dashboard: required test ids, token error state, no external hosts, first 50 rows, summary fields as plain integers.

**Stage 3: dependencies and the past**
- A plan's upgrades on one deployment happen together and every requirement must hold afterwards, so planning becomes a search that must still finish in 1 second.
- Top-level package derivation and the exposure `via` list.
- Reading as of an earlier day, with the values as they stood then.

**Stage 4: revisions, late arrivals, accepted risk**
- Amendments and withdrawals change the past view; flags may carry an earlier "since" day.
- Scans up to 14 days late rewrite what was known; reading "as known on a day" means replaying only requests accepted before the first request beyond that day, so the order of acceptance has to be recorded.
- Accepted risk zeroes weight and overdue status on those days; some planned upgrades simply fail.

---
