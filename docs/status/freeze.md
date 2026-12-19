# Mandates freeze

- **Frozen on:** YYYY-MM-DD HH:MM (Asia/Dhaka, UTC+06:00). Fill in when you tag.
- **Kit commit:** fill in with `git rev-parse --short HEAD` after the commit that adds this file.
- **Agreed by:** A ____ and B ____ (both must agree before the tag).

## What the freeze rests on

Gate G3 in `docs/09-DECISIONS-AND-RISKS.md` asks for a practice 2 result. Practice runs 1 and 2 did not take place, so there
is none. The mandates were shaped by the toy and seat tests of 17 and 18 Dec 2026 (label `smoke-01`), the model
assignment (P-B07) and the v2 changes of P-B08 (`docs/retro/mandate-changelog.md`). Freezing without a hands-off
rehearsal is a decision of both of us, not a result. Write it into `FACTORY.md` as it is.

## Checksums

SHA-256 of each mandate after P-B08. Check them with `sha256sum mandates/*.md`; the output must match line for line.

```text
9f069b6495787349bbfcf057b33f498e156939c59e0135839dcdb51c5db34280  mandates/builder.md
f4412564357b1db20432e673219190d19bb19c53a7a73ff2a42d55c3583b58cf  mandates/critic.md
65795a44de6c9be9ca0d10702e2f313171f42f6075106a3211aff936ee28b3b5  mandates/lead.md
3803babe5c101dc64cdb0534150167b8e27bb811c74168b249fcdb906c794830  mandates/specialist.md
cbddb2e5e0ac75a6e39f20f41010500b144a7e6f3c0a2b1753b88d5d47c941d1  mandates/verifier.md
```

If they differ, a mandate changed after P-B08. Do not tag. Find out which line changed and why (`git log -p mandates/`).

## Model lines

| Seat | Model | Fallbacks, in order |
|---|---|---|
| lead | `gemini-3.5-flash-lite` | `gemini-3.1-flash-lite`, `@cf/openai/gpt-oss-120b` |
| builder | `gemini-3.1-flash-lite` | `@cf/openai/gpt-oss-120b`, `gemini-3.5-flash-lite` |
| verifier | `@cf/openai/gpt-oss-120b` | `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite` |
| critic | `@cf/openai/gpt-oss-120b` | `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite` |
| specialist (optional, not part of the four-seat run) | `gemini-3.1-flash-lite` | `@cf/openai/gpt-oss-120b`, `gemini-3.5-flash-lite` |

## Lint result

```bash
bash ops/lint/lint-mandates.sh --final
```

Result on the run host, with the organizer's kickoff repository present (paste the last line; the expected line is
`PASS: 0 flags across 5 mandate file(s)`):

```text

```

## Tag

After the commit that adds this file is on `main`:

```bash
git tag mandates-frozen
git push origin mandates-frozen
```

A run copies `mandates/` when `new-run.sh` creates it, so create the run **after** the tag. Preflight fails a run whose
mandates differ from the kit's.

## Policy after the freeze

- Only a defect that would otherwise cost us the entry justifies a change to a mandate, and it needs both of us.
- A change means a new checksum list in this file, a new tag (`mandates-frozen-2`; never move the old one), a row in
  `docs/retro/mandate-changelog.md`, and a new run folder.
- A seat's behaviour that is only annoying, or that a mandate line cannot fix, is recorded as a fault and left alone.
