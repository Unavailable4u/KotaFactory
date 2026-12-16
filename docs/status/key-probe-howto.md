# Key probe: how to run it, read it, and re-run it

The earlier test sent one word per key. This one asks the real question: **can a key carry an agent?**
That means: the largest request it accepts, whether it returns valid tool calls, and how much it can
do per minute and per day. Free-tier tokens are a daily budget, and every probe spends a little.

## Setup (once)

```bash
cd ~/kota/KotaFactory
bash ops/keys/extract-from-minime.sh "/mnt/e/python workplace/code/MiniMe/backend/.env"
```

It prints the names it copied and the names it could not find. It never prints a value. The vault is
`~/kota-secrets/keys.env` (mode 600), outside the repository.

If names are reported missing that you expected, the spelling in the MiniMe file differs:

```bash
bash ops/keys/extract-from-minime.sh "/mnt/e/python workplace/code/MiniMe/backend/.env" --list-names
```

That lists every variable **name** in the file (no values). Send the list to whoever maintains
`ops/keys/whitelist.txt`, then run the extraction again with `--force`.

If you replaced a key since the MiniMe file was written (for example after an exposure), put the new
value into the MiniMe file first, or edit `~/kota-secrets/keys.env` in an editor. Never paste a key into
a chat, a room or a terminal history.

## Run

```bash
python3 ops/keys/test_keys.py --dry-run     # shows the plan and an upper bound of tokens; sends nothing
python3 ops/keys/test_keys.py               # the full probe, about 5 to 10 minutes
python3 ops/keys/test_keys.py --burst 8     # optional: also test whether limits are shared (adds about 70 s per group)
sed -n 1,60p docs/status/key-report.md
```

The self-test needs no network and no keys: `python3 ops/keys/selftest.py`.

## What it does to your daily budget

- Size probes send about 2k, 6k, 12k and 30k tokens, smallest first, and **stop at the first failure**.
  A request refused for being too large costs nothing.
- Only one live key per model gets the size ladder (`--size-keys N` to change). Keys of one organisation
  or project behave alike.
- OpenRouter's free models allow 50 requests a day, so only a ping and a tool call are sent.
- A per-minute limit is waited out (the wait is shown in the report). A daily limit is reported, not retried.

## Reading the report

`docs/status/key-report.md` has the **capacity table** first.

| Column | Meaning |
|---|---|
| Live keys / tested | keys that answered a tiny request, out of all keys tried for that model |
| Independent pools | how many separate limits those keys share. Groq shows it in headers; Cloudflare is one per account; Gemini and OpenRouter are `unknown` unless `--burst` or the console tells you |
| Largest request accepted | the biggest probe that succeeded, in tokens counted by the provider. **Agents send 10k to 40k.** Below that, the model cannot carry an agent |
| Per-minute limit seen | read from headers or from a "too large" error |
| Tokens per day (estimate) | pools times the documented daily allowance. A derived number, marked as an estimate |

Result words: `ok`, `auth` (key rejected), `blocked` (account blocked by the provider), `payment`,
`no_quota` (zero quota for this model), `rate_limit`, `daily_limit`, `too_large`, `model_missing`
(that model id does not exist for the key), `server` and `network` (provider or connection trouble: not a
verdict on the key).

Fill in `ops/keys/limits-override.json` (copy `limits-override.example.json`) with numbers you read in the
consoles, for example the Gemini requests-per-day and the number of separate projects. Run again and the
estimate for those models becomes a number instead of `unknown`.

## Morning of the final run

```bash
python3 ops/keys/test_keys.py --quick
```

One request per key on the first model of each group, plus one tool call each. About 1 to 2 minutes and
very few tokens. It prints a summary and writes only `~/kota-secrets/key-report.json`. A key that was
alive last night and is `daily_limit` or `auth` now should be dropped from the pool before the run.

## Terms of service

Use only accounts we own. Do not create accounts to get around a limit: it can get every account banned
in the middle of the final run, when nothing can be redone.
