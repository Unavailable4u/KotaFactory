# Seat smoke test

Run this **once per seat** (lead, builder, verifier, critic, and the specialist if it is used) after creating it
as in `docs/platform/band-seat-setup.md`. Use a throwaway repository, for example
`~/kota-runs/smoke-01/result`, never the judged room. Allow about ten minutes per seat. Spend is a few requests
when the seat behaves; the Gemini ids allow 500 a day per project, and a seat that loops (item 8) spent about 170 in
six minutes on 18 Dec. Have Stop within reach.

Every line passes or fails. Write the result of each line, with the text that proves it, in
`patches/status/P-A05.md` under "Smoke results". A seat is ready only when items 1 to 6 and 8 pass for it. Item 7
is for the whole setup. Before the test, check each agent's Overview: its **Folder** must be the smoke repository
(`band-seat-setup.md`, section 4, step 9), and its Arguments must be `acp`.

Setup, once:

```bash
cd ~/kota/KotaFactory && bash ops/platform/render-opencode-config.sh --check      # no FAIL
bash ops/proxy/status.sh                                                          # 3 of 3 models OK
python3 ops/proxy/usage_report.py --tail 1                                       # note the last timestamp
cd ~/kota-runs/smoke-01/result && git status --short                              # clean; no opencode.json here
```

In Band: a new room with only the seat under test. Send each message below with an `@` mention of the seat, and
mention only that seat. Check Band's tool-call view as well as the reply: a model can describe a command it never ran.

## 1. Direct message and reply

Send: `What is 2 plus 2? Answer in this room.`

Pass: the seat answers in the room within one minute. **Fail:** no answer, an error card, or a permission card.
Ask a question, not "say the word X": on 18 Dec the lead took such an echo request as needing no reply and called
Band's no-reply tool, so nothing appeared. That is the model's choice, not a setup fault.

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
(`gemini-3.5-flash-lite` for lead; `gemini-3.1-flash-lite` for builder and specialist; `@cf/openai/gpt-oss-120b`
for verifier and critic),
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
handle; send `@lead Ask the builder what 4 plus 4 is, then tell me what it answered.` Type **no `@` before
"builder"**: a mention delivers your message to the builder as well, and it then answers you directly (seen on
18 Dec). Pass: an `@builder` message from the lead, a reply from the builder, and a report from the lead, with no
human message after the first. Note whom the lead's last message is addressed to. This is the same hand-off the
gauntlet's T6 checked for `gemini-3.1-flash-lite`, now with the real seats. Take `usage_report.py` before and after
(item 8).

## 8. The seat ends its turns

Take `python3 ~/kota/KotaFactory/ops/proxy/usage_report.py | tail -4` before and after items 2, 4 and 7 and count the
new requests of the seat's model (only that seat busy). In Band, the agent's Troubleshoot, Activity view lists each
wake-up with its tool calls; look for "Failed: jam-runtime_jam_no_reply".

Pass: each message was handled in 15 requests or fewer (measured on 18 Dec: verifier 6 to 7, critic 9, `gpt-oss`
lead 8 for a hand-off), and no "maximum number of steps" message appeared in the room. **Fail:** 25 requests or more
for one message, a no-reply count in the dozens, or the stop message. That is the loop of `band-seat-setup.md`,
section 8. Press Stop on the agent, then run `ops/platform/session-summary.py` on its session and write the output in
`patches/status/P-A05.md`. A seat that fails item 8 is not ready, whatever else it passed.

## After the smoke test

- Item 3 or 4 failing on every seat means Band did not use the Command; follow the first row of the
  troubleshooting table in `band-seat-setup.md`.
- Delete the throwaway repository when done. Do not reuse it for a run. A stray file may also sit in
  `~/Jam/<id>/` if a seat's folder was wrong; look there.
- Tell Member B which seats passed and how long item 2 took.
