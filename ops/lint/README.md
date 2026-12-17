# Mandate linter

Run from any directory in the repository:

```bash
bash ops/lint/lint-mandates.sh
bash ops/lint/lint-mandates.sh --final
```

The normal check loads the exposure vocabulary from the organizer's kickoff clone and
checks every Markdown mandate in `mandates/`. It rejects leading and relative slash paths,
snake_case and kebab_case tokens, and exact vocabulary matches. Common prose pairs such as
`and/or` are exempt from the relative-path rule. It reports the file, line, rule kind, and
matched term. A clean run prints `PASS: 0 flags`. Any finding exits with status 1.

Evidence templates are checked for generic wording with the same rules:

```bash
bash ops/lint/lint-mandates.sh --dir templates/evidence
```

That folder is not a seat mandate, so the mandate header fields and the 250 to 520 word
limit do not apply there. Slash paths, snake_case and kebab_case tokens, and vocabulary
matches are still rejected.

The final check also rejects every remaining angle bracket placeholder. It is expected
to fail until the model and provider settings have been assigned. Missing kickoff files,
an empty mandate folder, or an unreadable vocabulary module are configuration errors and
exit with status 2.

The wrapper uses `KOTA_HOME` when set and otherwise uses `~/kota`. Set `KICKOFF` to
override the kickoff clone location. The Python tool uses only the standard library.
