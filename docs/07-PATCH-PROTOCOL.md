# 07. Patch protocol: how we work with AI assistants

## 1. The idea

Every unit of work is a **patch spec** in `patches/P-xxx.md`. You give any AI assistant the
repository plus the patch id. The AI returns a **unified diff**, the **commands** to apply and
verify it, and **what to do next**. You apply it, test it, and commit **as yourself**.
The repository's history shows two people. No AI appears as author, co-author or contributor.

## 2. Steps for the person applying a patch

```bash
cd ~/kota/KotaFactory
git pull --rebase                                  # always start from the latest main
git status                                         # must be clean
# 1. Give the AI the repo and say: "Make patch P-A03. Follow prompts/ai-patch-request.md."
# 2. Save the diff it gives you as patches/out/P-A03.patch   (patches/out/ is git-ignored)
git apply --check patches/out/P-A03.patch          # dry run; must print nothing
git apply patches/out/P-A03.patch
# 3. Run the verification commands the AI (and the patch spec) gave you
# 4. Look at what changed, read it once like a reviewer
git status && git diff --stat
git add -A
git commit -m "P-A03: LiteLLM proxy config generator and start scripts"
git push
```

Rules for the commit:

- Use **your own** git identity (`git config user.name` / `user.email`). Never `--author` an AI. Never add `Co-authored-by`, `Generated with`, or similar lines.
- Message format: `P-XXX: short imperative summary`. Nothing else is required.
- If an agentic CLI tool offers to commit for you, **turn off** its co-author or signature option, or skip it and commit yourself. Patch `P-A00` installs a hook that rejects such lines.

## 3. What the AI must output (the contract)

The AI must produce, in this order:

1. **Summary** in 3 to 6 lines: what the patch does, which files it adds or changes.
2. **The patch**: *one* unified diff in `git diff` format (paths relative to the repo root with `a/` and `b/` prefixes, new files as `new file mode 100644`, executable scripts as `new file mode 100755`). **Not** `git format-patch`, **not** mbox, **no** `From:`/`Subject:`/author headers. LF line endings. If a file is small, prefer adding it as a whole new file over a fragile edit hunk.
3. **Apply commands** (`git apply --check`, `git apply`).
4. **Verification commands** with the expected output of each.
5. **Commit command** exactly in the format above, using no author override.
6. **Status file**: the diff itself must add `patches/status/<ID>.md` (applied date placeholder, notes, open items).
7. **Next steps**: which patches this unblocks, what to tell the teammate.
8. **Assumptions and unverified items**: anything it could not check (versions, flags, provider behaviour).

The AI must **not**: touch files outside the patch's "Allowed paths"; include real secrets
or credential-shaped strings; write product code for stage folders; use track-specific
identifiers in seat-facing files; add AI attributions anywhere; leave placeholders such as
"TODO implement" in deliverables that the acceptance criteria require.

If information needed is not in the repo, the AI must **ask first** in one short list instead of guessing.

## 4. If the patch does not apply

```bash
git apply --check patches/out/P-A03.patch                 # read the error: which file and hunk
git apply --recount --ignore-whitespace patches/out/P-A03.patch    # sometimes enough
```

Still failing? Tell the AI: "The patch failed on <file>. Here is the current content of
that file and the error. Regenerate the whole patch against it, using whole-file additions
where possible." Do not edit the patch by hand unless the fix is a one-liner.

## 5. If you are using a chat AI that cannot see the repo

Paste, in this order: `README.md`, `docs/01-CONTEXT.md`, this file (sections 3 only is enough),
the patch spec, and every file its "Read first" lists. Then paste `prompts/ai-patch-request.md`.
(Patch `P-A00` adds a small script that prints this bundle for you.)

## 6. Two people, no conflicts

- Each path has one owner (`TEAM.md`). Edit only your own paths.
- Always `git pull --rebase` before applying a patch and before pushing.
- Shared documents change only after a message to the other person. If you must change a shared file, ask the AI for a **J-patch** and let your teammate read the diff first.
- Status is tracked **one file per patch** in `patches/status/` so we never edit the same file.
- A patch's "Depends on" must be applied first. Do not skip.

## 7. When a patch needs a human decision

Some patches end with a **decision** (for example topology T1, T2 or T3 in `P-A01`). The AI
writes the procedure and a decision form; **you** run it, fill the form, and commit it.

## 8. Quality bar for every patch

- Scripts: Bash with `set -euo pipefail`, or Python 3.12 standard library only (unless the patch pins a package). `--help` works. Exit code 0 on success, non-zero with a clear message on failure.
- Idempotent where it makes sense; safe to rerun.
- No script ever prints a key value. Use key **names** in output.
- Paths are configurable by environment variables with sensible defaults (`KOTA_HOME=~/kota`, `KOTA_RUNS=~/kota-runs`, `KOTA_SECRETS=~/kota-secrets`).
- Each tool has a short section in `docs/` or a header comment explaining usage.
