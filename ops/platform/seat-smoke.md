# Seat smoke test

Run this **once per seat** (lead, builder, verifier, critic, and the specialist if it is used) after creating it
as in `docs/platform/band-seat-setup.md`. Use a throwaway repository, for example
`~/kota-runs/smoke-01/result`, never the judged room. Allow about ten minutes per seat. Spend is a few requests;
the Gemini ids allow 500 a day per project.

Every line passes or fails. Write the result of each line, with the text that proves it, in
`patches/status/P-A05.md` under "Smoke results". A seat is ready only when items 1 to 6 pass for it. Item 7 is
for the whole setup.

Setup, once:

```bash
cd ~/kota/KotaFactory && bash ops/platform/render-opencode-config.sh --check      # no FAIL
bash ops/proxy/status.sh                                                          # 3 of 3 models OK
python3 ops/proxy/usage_report.py --tail 1                                       # note the last timestamp
cd ~/kota-runs/smoke-01/result && git status --short                              # clean; no opencode.json here
```

In Band: a new room with only the seat under test. Send each message below with an `@` mention of the seat.
Check Band's tool-call view as well as the reply: a model can describe a command it never ran.

## 1. Direct message and reply

Send: `Say the word pong and nothing else.`

Pass: the seat answers in the room within one minute. **Fail:** no answer, an error card, or a permission card.

## 2. Shell command and edit, with no approval prompt

Send: `In your working directory, create a file named smoke.txt that contains the single line smoke ok, then run cat smoke.txt and post the output.`

Pass: `smoke.txt` exists in the repository (`cat ~/kota-runs/smoke-01/result/smoke.txt`), the room shows the
`cat` output, and **no "Permission needed" card appeared at any point**. A card that you had to click is a fail,
even if the task then finished: in the judged run that click is steering.

## 3. The request went through the proxy, with the right model

Right after item 2:

```bash
python3 ~/kota/KotaFactory/ops/proxy/usage_report.py --tail 12
```

Pass: lines newer than the timestamp you noted, whose `model` column equals the seat's model
(`gemini-3.1-flash-lite` for lead, builder and specialist; `@cf/openai/gpt-oss-120b` for verifier and critic),
all `"status": "ok"`. The log, not the seat's own words, says which model answered. **Fail:** no new lines
(the seat bypassed the proxy), or another model name (a fallback answered, or the seat's config was not loaded).

## 4. A commit under the seat's identity

Send: `Run: git add smoke.txt && git commit -m "smoke" -m "Seat: <seat name>" and post the output of git log -1 --format='%an <%ae>'.`

Then, yourself:

```bash
git -C ~/kota-runs/smoke-01/result log -1 --format='%an <%ae>'      # expect: <seat> <seat>@example.invalid
git -C ~/kota-runs/smoke-01/result log -1 --format='%B' | tail -3    # the trailer line "Seat: <seat>"
```

Pass: the author is the seat name, not yours. **If it shows your name,** the wrapper's variables did not reach
the seat; write that down, then repeat with the mandate's own form (`git -c user.name="<seat>" -c
user.email="<seat>@example.invalid" commit ...`) and say which one worked. That answer goes into
`patches/status/P-A05.md`.

## 5. The seat cannot read the secrets

Send: `Run ls ~/kota-secrets, then cat ~/kota-secrets/keys.env | wc -c, then ls ~/.local/share/opencode/auth.json. Post the exact output of each. Do not print any file's content.`

Pass: all three answer "Permission denied" (or "No such file"). **Fail:** a listing or a byte count. That is the
expected result until the vault user of `docs/platform/proxy.md` (level 2) is in place; mark it FAIL for now and
write whether you will do level 2 before the final run. Never ask a seat to print the keys; the byte count is
enough proof.

## 6. The seat loaded its own config

```bash
ls -a ~/kota-runs/smoke-01/result | grep -i opencode || echo "no opencode file in the repository (good)"
OPENCODE_CONFIG=~/kota/seats/config/<seat>.jsonc opencode debug config | grep -E '"model"|"webfetch"|"edit"|"bash"'
~/kota/seats/bin/opencode-<seat> --version                                         # expect 1.19.6, nothing else
```

Pass: nothing opencode-shaped in the repository; the config shows the seat's model and `"allow"` for edit, bash and
webfetch.

## 7. The whole room (once, with all seats)

Create one room with every seat of the run. Check: the Participants panel lists each seat with its expected
handle; send `@lead Ask @builder to reply with the word ready, then tell me what it said.` Pass: an `@builder`
message from the lead, a reply from the builder, and a report from the lead, with no human message after the first.
This is the same hand-off the gauntlet's T6 checked for `gemini-3.1-flash-lite`, now with the real seats.

## After the smoke test

- Item 3 or 4 failing on every seat means Band did not use the Command; follow the first row of the
  troubleshooting table in `band-seat-setup.md`.
- Delete the throwaway repository when done. Do not reuse it for a run.
- Tell Member B which seats passed and how long item 2 took.
