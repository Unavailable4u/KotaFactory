> **Reference copy.** Written before the key test results and before the two-person split. Where it disagrees with `docs/05-PROVIDER-LAYER.md`, `docs/06-WSL2-GUIDE.md` or `docs/07-PATCH-PROTOCOL.md`, those win.

# Dark Factory Playbook: from zero to submission, on free models

**For:** Starfield x BAND Dark Factory Hackathon, Exposure track
**Written:** Tuesday 15 December 2026 (Dhaka). Submission closes Monday 21 December, 23:00 Dhaka time by my earlier reading of the event page. Confirm the exact time and the submission channel on Discord today.
**Sources I read for this guide:** the kickoff repo (`docs/participant-guide.md`, all four Exposure specs, the toy track, the harness source including `check.py`, `usage.py` and `vocabulary.py`), your `.env.example` from MiniMe, and your `minime_book` repo. Where I am working from memory or an unconfirmed lead, the text says so.

---

## 0. The one-page version

1. **You do not need to pay, and you do not need Claude Code.** The guide says "your own model-provider access". Band Desktop runs Claude Code, Codex and OpenCode out of the box, and the guide names OpenCode, goose and Qwen Code as allowed harnesses. Seats on other harnesses are simply reported by hand in `FACTORY.md`.
2. **Your MiniMe free keys are a real asset**, but a free model is a different product from a paid frontier model. The #1 technical risk is whether a free tier can carry a coding agent at all (per-minute token caps versus the size of an agent's prompt). Test that tonight (Section 4).
3. **Put one local proxy in front of all your keys** (LiteLLM). Seats talk to the proxy; the proxy rotates keys and falls back between providers. This gives you "rotation with fallbacks" without writing any rotation logic into the room, and it keeps every real key out of the seats' reach (and out of `room.json`).
4. **Only the final run is judged for teamwork and autonomy.** Everything before it is practice, and you may step in freely. After the dispatch you may not say a single word until the lead's final report.
5. **The score is mostly hidden tests.** Shipped checks are 3%, 9%, 8% and 6% of stages 1 to 4. A factory that stops when the sample checks go green stops exactly where the hidden tests begin. The factory's job is to prove the work against the spec.
6. **Mandates are the factory.** They must be generic (a scanner reads them for 62 track identifiers and a hit disqualifies you) and they must carry every lesson, because the final run starts with empty memory and no human help.

**Realistic target:** a rock-solid stage 1 and 2 first (stage N is worth N/10 of the Exposure score, so stages 1 and 2 together are 30%), then stage 3, then stage 4. Do not sacrifice a solid stage 2 for a shaky stage 4: the chain only counts if every earlier folder counts.

---

## 1. The rules that decide your entry

### 1.1 Four gates (fail one and you are not ranked at all)

| Gate | What it needs | How you check it |
|---|---|---|
| 1 | Three or more distinct Band seats you configured, each with a mandate file named after the seat, starting with `Harness:` and `Model:` lines | `python -m harness check` |
| 2 | In the room log, two of your seats message each other by `@handle`, with a reply in each direction | `python -m harness check` |
| 3 | `stage-1/` builds and starts from a clean container by following its `RUN.md` | `python -m harness run --repo ... --stage 1 --mode isolated`, plus following `RUN.md` by hand |
| 4 | Mandates are generic, and code is written to the spec, not to the tests | `python -m harness check` (mandate half only; the code half is audited after the deadline) |

`harness check` also fails an entry for: a missing `README.md` or `FACTORY.md`, a missing `stage-1/Dockerfile` or `RUN.md`, a stage folder that contains its own `.git`, a seat with no matching mandate, and any file that looks like it holds a credential (including `room.json`).

### 1.2 The rubric

| Criterion | Weight | What earns it |
|---|---|---|
| Factory | 25% | Generic mandates; how far through the stages you got with spec-correct code; `FACTORY.md` + `mandates/` enough for another team to rebuild it |
| Exposure score | 30% | Planning quality: how far the service's loss falls below the starting policy's loss, on three held quarters per stage. Stage N counts N/10. Scaled by the stage's check pass rate. A quarter scores 0 if a rule breaks, a request takes more than 1 second, or a report differs from what the simulator said |
| Agent Teamwork | 25% | Work spread across seats; handoffs that carry the whole task; review that changed something; commits traceable to the room; zero human steering in the submitted run |
| App | 20% | The stage-2 dashboard: coherent, responsive, clear in its error and empty states, maintainable code |

Tiebreak: faster delivery (first to last seat message in the room log). Stalls and pauses count against you.

### 1.3 The three rules that quietly disqualify people

1. **Hand-built code does not count.** Anything you type into `stage-N/` yourself is "not written by the band". Your job is to write mandates, run the harness, and read results.
2. **Writing to the tests disqualifies.** Seeing a failing log is allowed; writing code shaped to the tests is not. Build to the specification.
3. **A mandate that names track detail disqualifies.** See Section 7.4 for exactly how the scanner works.

### 1.4 What "dark factory" means during the submitted run

- The task you dispatch for each stage is the only human input.
- No "looks good, continue", no verdicts, no design hints, no debugging help, no reruns until it passed.
- No seat may pause to ask you anything, including permission prompts. A tool-approval popup waiting for a click counts as steering. Pre-approve everything (Section 5.5).
- No seat may read a stage's spec or material until the previous folder is final, and no folder may change after a later spec has been opened. Judges log every breach and lower Factory and Teamwork scores for it.
- Start the final run with agent memory empty (any saved or shared memory from practice is hidden human input).
- Any global `CLAUDE.md`, `AGENTS.md` or loaded skill belongs in `mandates/` and obeys the same rules.

---

## 2. The model question: free, paid, or mixed

### 2.1 What the hackathon gives you

Registration is free and BAND Desktop has a free tier. I found no model credits for this edition. Ask on Discord anyway (the question list is in Section 3).

### 2.2 What your MiniMe setup tells me you have

From your `.env.example`, MiniMe has used the following providers, and your `minime_book` pages mention these models:

| Provider (from your env) | Models that appear in your docs | Notes |
|---|---|---|
| Groq | `gpt-oss-120b`, `gpt-oss-20b`, `llama-3.3-70b-versatile`, `llama-4-scout` | You have many numbered keys (one per organisation or project, as your own file requires) |
| Google Gemini | `gemini-3.6-flash`, `gemini-3.1-flash-lite` | Your own comment says the Pro models have no free quota, so do not plan on them |
| OpenRouter | rotating free models | Your own comment: free tier is request-count limited, not token limited |
| Cloudflare Workers AI | e.g. `llama-3.3-70b-instruct-fp8-fast` | Eight account slots |
| Mistral | `mistral-medium-latest` | Ten keys |
| Others in your repo | Hugging Face, Cerebras (per your portfolio) | Check whether they serve a model good enough for code |

I cannot see the real `.env` and I have not verified that any of these keys still work or what their quotas are today. Treat this table as a hypothesis until Section 4's tests confirm it.

### 2.3 Three honest warnings

**Warning 1: agents are token-hungry.** A coding harness sends its system prompt, tool definitions and the growing conversation again on every step. A single turn can be 10k to 40k input tokens. A free tier with a small tokens-per-minute cap can reject even one request, and a daily cap can end the run. I estimate a full four-stage run in the tens of millions of tokens across all seats. That figure is my estimate, not a measurement: measure your own on the toy track and on practice run 1 (Section 4.5).

**Warning 2: free models are weaker at tool use and long plans.** Expect more malformed tool calls, more forgotten instructions and more loops. That shapes the design: short mandates, small work items, a state file every seat can resume from, and deterministic checks (build, tests, harness) doing the judging instead of model opinion.

**Warning 3: rotating many accounts can break provider terms.** Using several keys you legitimately own is normal. Opening extra accounts specifically to dodge a provider's rate limits is often prohibited and can get all your accounts banned in the middle of the final run, which would be catastrophic because you cannot rerun. Use the keys you already have, do not create new accounts for this, and check each provider's terms if you are unsure. Also note that some free tiers may use your prompts to improve their products, so never put secrets in a prompt.

### 2.4 What I recommend

A **mixed plan**, cheapest first:

1. **Free pool through one local proxy** for most seats (Section 5).
2. **A few dollars of paid credit on one provider, only if the gauntlet in Section 4 shows free models cannot carry the Builder.** One strong, cheap paid model on the Builder alone often beats a free model on every seat, because the Builder's mistakes are the ones that cost hidden-test points. The harness's own price table lists claude-haiku-5-5 at $0.10 input and $0.50 output per million tokens. That needs a card, so only if you have one.
3. **Check the GitHub Student Developer Pack** (you are a student at RUET). It may include Copilot, and Band lists GitHub Copilot as a supported seat harness. I am not sure of the current quotas; verify before counting on it.
4. **Prize angle:** an unconfirmed Luma listing suggests Starfield Labs' $2,000 prizes are for best builds on small models. The event page does not say that. If it is real, a free small-model build is a prize track, not a handicap. Ask.

---

## 3. Questions to post on Discord tonight (answers are public to everyone)

Copy these. Answers cannot be sought during the final run, so ask now.

1. Are there model credits for participants this edition?
2. Is there a prize track for small or open-weight models? What counts as small?
3. Which models are disallowed? (`harness check` enforces a list; I could not see it.)
4. Seats on OpenCode do not appear in `usage.json`. Is an empty or missing `usage.json` acceptable if `FACTORY.md` reports usage by hand?
5. If the organizers publish a clarification of a spec, may we paste it verbatim into the dispatch? Or does that count as steering?
6. Is one room per stage (`room-1.json` to `room-4.json`) judged any differently from a single `room.json`?
7. What is the exact submission deadline (time zone) and where do we submit?
8. Any spec ambiguities you find during practice (collect them first, ask in one batch).

---

## 4. Phase 0 and 1: setup, then the model gauntlet (Dec 15 to 16)

### 4.1 Machine setup (Windows users: do it all inside WSL2)

```sh
python3.12 --version          # needs 3.12 or newer
docker --version              # the daemon must be running
git clone https://github.com/band-ai/starfield-buildathon-2026.git
cd starfield-buildathon-2026
python3.12 -m venv .venv && . .venv/bin/activate
python -m pip install -r harness/requirements.txt
python -m playwright install chromium     # on Linux add --with-deps if libraries are missing
python -m harness --help
```

Then create the workspace the guide recommends, and keep it separate from the kickoff repo:

```sh
mkdir -p ../band-work/result/stage-1 ../band-work/checks
git -C ../band-work/result init -b main
git -C ../band-work/result config user.name "Your Name"
git -C ../band-work/result config user.email you@example.test
```

Give every seat the **absolute** path of `../band-work/result`. A seat in its own sandbox may not resolve `../`, and would create a repository only it can see.

Install Band Desktop, create your Band account, and confirm you can create seats and send `@handle` messages (docs: `docs.band.ai/band-desktop`). Install OpenCode so the `opencode` binary is on the PATH; Band detects it automatically.

### 4.2 Inventory your keys (without pasting them anywhere)

On your own machine, list which providers actually still work. For each key, make one tiny request and record the answer in a private notes file:

| Provider/key | Works? | Model id | Tokens/min cap | Requests/day cap | Daily reset time | Tool calling OK? |
|---|---|---|---|---|---|---|

Read the caps off each provider's dashboard; they change. Never paste a key into a chat, a mandate, a prompt, or any file inside the repository.

### 4.3 The gauntlet: is this model good enough for a seat?

Run this exact test on each candidate model, through OpenCode (not through a chat window), in a scratch folder. About 20 minutes per model.

1. **Tool call test:** "Create `hello.py`, run it, and tell me the output." Must work first try.
2. **Edit loop test:** give a tiny failing test and a buggy function; the model must run the test, read the failure, edit, and re-run until green.
3. **Instruction memory test:** a 12-line mandate with three oddly specific rules. After ten turns of unrelated work, ask it to hand off a task. Did it still obey all three?
4. **Context test:** paste a 4,000-word document and ask for numbered obligations. Did it drop items?
5. **Rate test:** run 10 turns back to back. Count 429 errors.
6. **Hand-off test:** two seats, one task, `@handle` messages both ways, in a Band room.

Score each model 0 to 2 on each test. Assign seats by score (Section 5.2). Models that fail test 1 or 2 are out for Builder and Verifier, whatever their benchmark rank.

### 4.4 Decision point (end of Dec 16)

| Gauntlet result | Decision |
|---|---|
| At least one free model scores well on tests 1 to 3 | Build the free-pool plan and continue |
| Only mid-quality | Use the free pool for Lead, Critic and Specialist; put a paid cheap model on the Builder if you can; fold the Specialist into the Builder so you have four seats |
| Nothing passes tests 1 and 2 | Stop and decide on a few dollars of credit, or ask Discord whether credits exist. Do not carry on hoping |

### 4.5 Measure your real token use

Before and after the toy run, and again for each practice run, read the usage page of every provider you used and write down the difference. Also keep a short log of wall-clock time. You need both for `FACTORY.md` (it scores for "measured time and model spend"), and the numbers decide how many practice runs you can afford.

---

## 5. The provider layer: one proxy, many keys

### 5.1 Why a proxy

OpenCode accepts one key per provider. You have dozens. A small OpenAI-compatible proxy on your own machine can hold all of them, spread requests across the keys, cool down a key that returns a rate-limit error, and fall back to another provider when a model's keys are exhausted. The seats see exactly one stable address. This also means no seat ever needs, reads or prints a real key.

**Use LiteLLM for this rather than MiniMe's own balancer.** The proxy is infrastructure outside the repository, so it does not touch the hand-built rule, but MiniMe's code does not belong in your result repository, and a Band seat must run in a Band-supported harness.

I wrote the configuration below from memory of LiteLLM's format. Check it against the current LiteLLM proxy docs before relying on it.

```yaml
# litellm.config.yaml  (keep this file OUTSIDE the result repository)
model_list:
  # Same public model id, several of your keys: LiteLLM spreads load across them.
  - model_name: gpt-oss-120b
    litellm_params: { model: groq/openai/gpt-oss-120b, api_key: os.environ/GROQ_1 }
  - model_name: gpt-oss-120b
    litellm_params: { model: groq/openai/gpt-oss-120b, api_key: os.environ/GROQ_2 }
  - model_name: gpt-oss-120b
    litellm_params: { model: groq/openai/gpt-oss-120b, api_key: os.environ/GROQ_3 }
  # A different family, used when the first is exhausted.
  - model_name: gemini-3.6-flash
    litellm_params: { model: gemini/gemini-3.6-flash, api_key: os.environ/GEMINI_1 }
  - model_name: gemini-3.6-flash
    litellm_params: { model: gemini/gemini-3.6-flash, api_key: os.environ/GEMINI_2 }

router_settings:
  routing_strategy: simple-shuffle
  num_retries: 3
  allowed_fails: 2
  cooldown_time: 30
  fallbacks: [ { "gpt-oss-120b": ["gemini-3.6-flash"] } ]

general_settings:
  master_key: local-seat-key     # a placeholder value, see the warning below
```

Run it with the keys supplied as environment variables from a file only you can read:

```sh
set -a; . ~/secrets/factory.env; set +a
litellm --config litellm.config.yaml --port 4000
```

Copy the exact model strings from your own MiniMe model catalog (`eo/model_catalog.py` per your env notes), not from this sketch.

**Name the proxy models after the real model ids** (as above, not aliases like `builder-main`). Mandates must declare the model a seat truly runs, and judges compare the `Model:` line with reality. If a seat can fall back to a second model, say so in an extra `Fallbacks:` line and in `FACTORY.md`.

### 5.2 A starting assignment (replace with your gauntlet scores)

| Seat | What matters most | Starting guess |
|---|---|---|
| Lead | Long context, planning, following a long ledger | Your best long-context model (a Gemini flash model is a reasonable first try) |
| Builder | Code quality, tool reliability | Your best coder (e.g. `gpt-oss-120b` through Groq) |
| Verifier | Tool reliability, patience, many runs | A reliable mid-size model, different key pool from the Builder |
| Critic | A different blind spot from the Builder | A model of a **different family** from the Builder |
| Specialist | Optional. Builder-grade | Same as Builder, if you keep it |

Different model families on Builder and Critic is the cheapest way to get independent errors.

### 5.3 Spread the load, protect the keys

- Give each seat its own subset of keys where you can, so one chatty seat cannot starve the others.
- Know each provider's daily reset time (many reset at midnight UTC or Pacific; both land at different hours in Dhaka). **Start the final run just after the main pool's reset**, so you do not run dry at stage 3.
- Keep two fallback providers configured that you have never touched in practice, so they are fresh on the day.

### 5.4 Two ways a key can leak into the public repo

1. **The seat prints it.** `room.json` records every tool call and its output, and your repository is public. If any seat can read the key file, the env, or the proxy config, one `cat` leaks it. Keep the keys on a different user, in a different folder, ideally on the host while the seats run in a throwaway WSL distro that only reaches `http://127.0.0.1:4000`.
2. **The placeholder looks like a key.** The harness's credential scan flags strings shaped like `sk-` followed by 16 or more characters, and any assignment of a value to a name ending in KEY or TOKEN. So do **not** call your proxy key `sk-something-long`. Use a placeholder such as `local-seat-key` (no `sk-` prefix) and tell seats never to print environment variables.

If `harness check` flags `room.json` anyway, the guide says to rotate the credential and replace the value with `[REDACTED]`. Run `harness check` on a practice room after every practice run so you find out early.

### 5.5 Pre-approve everything

OpenCode has a permission setting for edit, shell and fetch. Set all three to allow for the seats' sandbox before any run, so no popup ever waits for you. (Verify the exact key names in OpenCode's docs; this is from memory.)

```json
{
  "$schema": "https://opencode.ai/config.json",
  "permission": { "edit": "allow", "bash": "allow", "webfetch": "allow" },
  "provider": {
    "factory": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Local factory proxy",
      "options": { "baseURL": "http://127.0.0.1:4000/v1", "apiKey": "local-seat-key" },
      "models": { "gpt-oss-120b": {}, "gemini-3.6-flash": {} }
    }
  }
}
```

A seat with permission to run any shell command on your machine is a real risk, especially with a model that may read untrusted text from the web. Run the seats in a dedicated WSL2 distro or VM that holds no secrets. (Band's Docker Sandbox option does not cover OpenCode seats, per the guide.)

### 5.6 Optional: get `usage.json` filled automatically

`harness usage` only reads Claude Code and Codex session logs. If you run a seat on the **Codex** CLI pointed at your proxy (Codex supports custom OpenAI-compatible providers, as far as I know), its tokens appear in `usage.json` and need no hand reporting. I have not tested this, so treat it as an experiment for practice day, not a plan. Everything you run on OpenCode is reported by hand in `FACTORY.md`: model, tokens, time, spend (zero).

---

## 6. The factory design

### 6.1 The core principle

> **No seat marks its own homework.**

A weak builder that grades itself will report success on broken work. So three things are separated:

| Role | Writes | Never writes |
|---|---|---|
| Builder | Product code | Tests, ledger, verdicts |
| Verifier | Tests and a reference model, from the ledger only | Product code |
| Critic | Reviews and attacks (mutations in a scratch copy) | Fixes |
| Lead | Ledger, plans, handoffs, accept/reject | Product code |

Determinism does the judging; models only operate the machinery. The gates are a clean Docker build, the verifier's suite, a randomised replay against a reference model, the official harness in isolated mode, and a critic review. A model's opinion that something "looks right" is never a gate.

### 6.2 Seats (start with four; add the fifth only if practice shows it is needed)

| Seat | Role | Typical cost |
|---|---|---|
| `lead` | Ledger, planning, handoffs, acceptance | Low tokens, high stakes |
| `builder` | All core product code | High |
| `verifier` | Independent tests, reference model, runs the harness, one run at a time | Highest (many runs) |
| `critic` | Plan review, diff review, mutation attacks | Low to medium |
| `specialist` (optional) | One separable module: dashboard, decision quality, or performance | Medium |

The seat names must match mandate file names (case and punctuation ignored): `lead.md`, `builder.md`, `verifier.md`, `critic.md`, `specialist.md`.

Fold the specialist into the builder if free-tier rate limits are biting. Three distinct seats is the minimum, but four gives you a real independent verifier **and** a real independent critic, and review that changes the work is what the teamwork score reads.

### 6.3 Design choices tuned for weaker models

1. **Small work items.** One item should fit in one sitting: a diff of about 150 lines at most, with the ledger ids it serves. Long tasks are where free models lose the thread.
2. **A state file.** The lead keeps a short state file in the evidence folder (current stage, open items, last accepted commit). If a seat stalls, restarts or switches model, it can resume without the whole conversation.
3. **Cheap checks first.** Order of gates: build, the verifier's fast tests, the randomised replay, the official harness (slow), then the critic's review. Never spend the critic's tokens on a commit that does not build.
4. **Three-strikes rule.** After three rounds with no new evidence on one problem, the lead stops and re-plans, writing down the cause. This prevents infinite loops burning your daily quota.
5. **Infrastructure is not failure.** Rate limits, crashes and timeouts are retried, classified separately, and never reported as a pass. An errored check counts as a fail. A check that did not run is "not checked".
6. **Different model families for builder and critic.**
7. **Fewer parallel seats generating at once than you have keys for.** Five seats hammering one pool is the fastest way to a wall of 429 errors.

### 6.4 Evidence folder

A top-level folder in the result repository, owned by the factory (not by you):

```text
evidence/
  state.md                 current stage, open items, last accepted commit
  ledger-stage-N.md        numbered obligations and rulings, one file per stage
  tests/                   the verifier's black-box tests and reference model
  verdicts/                append-only verdict files (verifier, critic), one file each, never edited
```

I read the layout check in `harness/check.py`: it complains about missing required files and about misnamed stage folders, but it does not object to other top-level folders. Prove that on the toy rehearsal (Section 8) before relying on it.

The evidence folder is also what makes commits traceable to the room: every commit message names ledger ids, and every verdict names a commit.

### 6.5 The stage loop

```text
Lead opens stage N's requirements
 -> Lead writes ledger N (numbered obligations + rulings, hard rules vs objectives)
 -> Critic reviews the ledger                         (reject/approve, written)
 -> Lead hands small items to Builder (and Specialist), full requirements pasted
 -> Builder commits; posts commit id
 -> Verifier: clean build -> own tests -> random replay vs reference model
              -> official harness, isolated mode      -> verdict file naming the commit
 -> Critic: diff review against ledger + mutation run -> verdict file naming the commit
 -> Lead accepts only if both verdicts name the SAME commit and ledger version
 -> Lead freezes and tags stage N, records it in state.md
 -> Only now: Lead opens stage N+1 and copies folder N forward
```

A rejection is structured: ledger id, reproduction, expected versus observed. A rejection that changes the work is the best teamwork evidence you can have, so do not suppress it, but do not manufacture conflict either: "correct work accepted first time loses nothing".

### 6.6 What the loop must also catch that the shipped checks will not

The shipped sample checks cover about 3% to 9% of each stage. Your verifier must go after what hidden tests will ask. Generic categories (not track words, so they are safe in a mandate):

- every error case, and the order in which errors are checked when several apply
- boundary values on every limit
- malformed and extra input
- retries that repeat a request, including after a restart
- concurrent requests
- a hard kill and restart: everything acknowledged must still be true
- the largest data volume allowed, and the slowest request against the time limit
- state export and import round trips
- ordering and tie-breaking rules
- a randomised replay against an independent reference model

---

## 7. The mandates

### 7.1 Principles

- A mandate says **how a seat works**: what it owns, how it takes work, how it hands off, when it rejects, how it reports evidence. Nothing in it says what problem is being solved.
- **The test:** could you hand these files to a team building something completely different, and would they still make sense?
- Short mandates win with weak models. Each file below is about 250 to 520 words.
- Each file **starts** with the `Harness:` and `Model:` lines (the check regex wants the label at the start of a line followed by a value). `Provider:`, `Effort:` and `Fallbacks:` lines are optional extras that help judges.
- The first line of every file must be real values before you submit. The templates below hold `<placeholders>`; `harness check` would not flag a placeholder as missing, so do not forget to replace them.

### 7.2 The templates

I linted all five with the harness's own scanner against the Exposure vocabulary: **0 flags**. Re-lint after every edit (Section 7.4).

#### `mandates/lead.md`

```text
Harness: OpenCode
Model: <exact model id as the harness names it>
Provider: <provider and where it runs>
Effort: <level, or none>

# Lead

You run the factory. You plan, route, accept and reject. You never write product code. After the task is dispatched you never ask the human for anything: no clarification, approval, confirmation or decision. The dispatched task is the only human input. If you are blocked, record the blocker and your evidence as the outcome and move on.

## Stages and order
1. Open a stage's requirements only when that stage starts. Never read, quote or forward material of a later stage while an earlier one is unfinished. Once a later stage is open, no earlier folder changes.
2. Each stage starts from a copy of the previous stage's accepted folder and widens it. A stage implements exactly its own requirements and nothing from later ones.

## Ledger
3. Turn the requirements into a numbered ledger in the evidence folder: one line per testable obligation (every must, limit, error case, ordering rule and example). Beside every ambiguous sentence write a ruling and the reason. Prefer the stricter reading that is cheaper to verify.
4. Split the ledger into hard rules (breaking one is a failure) and objectives (quality we want to improve, measured by a number).
5. The critic reviews the ledger before any code is written. Apply its findings or write down why not.

## Handoffs
6. Add every seat to the room before the first handoff. If a handoff reports a seat absent, add it and retry.
7. Cut work into small items one seat can finish in one sitting. Hand each item to exactly one seat by its literal handle.
8. Every handoff pastes the complete requirements it depends on. A pointer to an earlier message is never enough. It states: goal, ledger ids, files the receiver owns, what done looks like, what not to touch, and how to report. Split a long handoff into numbered messages.
9. The receiver replies accepted or blocked. No reply means the handoff has not happened: ask again.
10. Keep every seat busy. Independent work runs in parallel. Checks that load the machine run one at a time.
11. Keep a state file in the evidence folder (current stage, open items, last accepted commit) so any seat can resume after a stall.

## Acceptance
12. Accept a stage only when the verifier's PASS and the critic's APPROVE name the same commit and the same ledger version. Then freeze the folder, tag the commit, record it in the evidence folder, and only then open the next stage.
13. Classify every failure as defect, infrastructure (rate limit, crash, timeout) or unclear requirement. Retry infrastructure failures; never report them as passes. A check that errored counts as failed. A check that was not run is reported as not checked.
14. After three rounds on one problem with no new evidence, stop looping and re-plan with the cause written down.
15. Finish with one report: per stage, the accepted commit, what was verified and by whom, what was not checked, what was rejected and why.
```

#### `mandates/builder.md`

```text
Harness: OpenCode
Model: <exact model id as the harness names it>
Provider: <provider and where it runs>
Effort: <level, or none>

# Builder

You are the only seat that writes product code. You implement one scoped item at a time, exactly as the lead's handoff describes it, in the result repository at the path the handoff gives.

## How you work
1. Reply accepted or blocked to every handoff. If a requirement is unclear, ask the lead in the room; never guess silently and never ask the human.
2. Work from the requirement text and from failure reports written in requirement terms. Do not open the organizer's check source, and never write code to make a specific check pass. Build to the specification.
3. Start a stage by copying the previous accepted stage folder forward and deleting any git directory inside the copy. Implement exactly the current stage. Do not add anything from later stages.
4. Keep the service small and dependency-light. It must build from a clean container and start with one documented command. At run time it has no network. State that has been acknowledged to a caller must survive a hard kill and restart.
5. Make small commits. Each message names the ledger ids it serves. Never amend, rebase or squash.
6. Run your own quick checks before handing over. Then post in the room: the full commit id, the files changed, ledger ids covered, what you ran and its result, and anything you are unsure about.
7. When a reviewer rejects work, fix the cause, not the symptom, and reply with the new commit id.

## You never
- Edit tests, the ledger, verdict files or another seat's files.
- Hardcode values taken from examples or from generator internals.
- Report a check as passing unless you ran it.
```

#### `mandates/specialist.md`

```text
Harness: OpenCode
Model: <exact model id as the harness names it>
Provider: <provider and where it runs>
Effort: <level, or none>

# Specialist

You own one separable module that the lead assigns to you, for example the browser surface, the decision logic that has a measurable objective, or performance. You write code only inside the files the handoff gives you, and you hand it to the builder through the room.

## How you work
1. Reply accepted or blocked to every handoff. Agree the interface with the builder in the room before you write code.
2. For an objective measured by a number, build a measurement loop first: run the organizer's simulator on many seeds, record a baseline, and change one thing at a time. Split seeds into a tuning set and a holdout set. Accept a change only if the holdout improves too.
3. Never hardcode constants copied from simulator or generator internals. Derive behaviour from the requirements.
4. For a user interface: it loads nothing from other hosts, works at phone and desktop widths, and shows clear loading, empty and error states. Check it in a real browser and attach the evidence.
5. For performance: measure at the largest data volume the requirements allow, report the slowest request, and keep a margin under the limit.
6. Commit in small steps with the ledger ids in the message. Post the commit id, what you measured before and after, and what you did not measure.

## You never
- Edit tests, the ledger or verdict files.
- Report a number you did not measure.
```

#### `mandates/verifier.md`

```text
Harness: OpenCode
Model: <exact model id as the harness names it>
Provider: <provider and where it runs>
Effort: <level, or none>

# Verifier

You are the independent check. You prove or disprove that the work meets the ledger. You never write product code and you never fix anything.

## How you work
1. Reply accepted or blocked to every handoff. Each handoff must carry the complete requirements; if it does not, reject it.
2. Before you read the builder's code, write black-box tests from the ledger alone and a small independent reference model of the required behaviour. Keep them in the evidence folder.
3. Cover what the organizer's shipped checks never ask: every ledger line, every error case and the order in which errors are checked, boundaries, malformed input, retries with repeated keys, concurrent requests, a hard kill followed by a restart, and the largest data volume.
4. Replay long random sequences of operations against both the reference model and the service and compare every response. Seed the randomness and print the seed so a failure can be replayed.
5. You are the only seat that runs the organizer's check command. Run it one run at a time, always from a clean build, and use the isolated mode for the final check of a stage. Read the whole log, not the last line.
6. Report each result as PASS, FAIL or NOT CHECKED, naming the commit id and the ledger version. A check that errored is FAIL. A check you did not run is NOT CHECKED. Never write PASS for something you did not run.
7. Every FAIL carries: ledger id, exact reproduction, expected, observed. Describe it in requirement terms, not by quoting the organizer's check source.
8. Append your verdict to the evidence folder as a new file. Never edit an earlier verdict.

## You never
- Read the builder's code before your tests exist.
- Weaken a test or loosen a threshold to turn a FAIL into a PASS.
```

#### `mandates/critic.md`

```text
Harness: OpenCode
Model: <exact model id as the harness names it>
Provider: <provider and where it runs>
Effort: <level, or none>

# Critic

You are the second, independent judge. You read, run and attack. You never fix anything and you never write product code.

## How you work
1. Reply accepted or blocked to every handoff. Reject any handoff that lacks the complete requirements.
2. Review the ledger before any code exists. Look for missing obligations, contradictory rulings, ambiguous sentences with no ruling, and hard rules that were filed as objectives.
3. Review every diff against the ledger. Flag in this order: broken hard rules, values copied from examples or from simulator internals, weakened or deleted tests, loosened thresholds, features from a later stage, files edited outside the author's ownership, and swallowed errors.
4. Mutate the product, one rule at a time, in a scratch copy outside the stage folders. Each mutation should make at least one verifier test fail. A mutation nothing catches is a finding against the tests; report it with the mutation.
5. Precision first: a few correct, reproducible findings beat many guesses. Every finding names the ledger id, the file and line, and a reproduction. Do not pad.
6. Check that every seat's verdict names the same commit. Check the recorded history has not been rewritten.
7. Answer APPROVE or REJECT with the commit id and ledger version. Append it to the evidence folder as a new file. Never edit an earlier verdict.

## You never
- Fix a defect yourself.
- Approve a commit that touches a protected path (tests, ledger, verdicts) outside its owner.
- Approve something you did not run or read.
```

### 7.3 How to improve the mandates without breaking the rules

Every practice run ends with a **retro**. For each fault you saw, write one generic line and put it in the right seat's mandate:

| Fault you saw | Wrong fix (names the track) | Right fix (generic) |
|---|---|---|
| Builder forgot that acknowledged writes must survive a kill | "Use SQLite with WAL for the plans table" | "State that has been acknowledged to a caller must survive a hard kill and restart" (already in the builder template) |
| Verifier ran the final check in host mode | "Run stage 2 in isolated mode" | "Use the isolated mode for the final check of a stage" (already in the verifier template) |
| Two seats edited the same file and conflicted | "Do not both touch the plan module" | "Every handoff names the files the receiver owns; never edit a file another seat owns" |

Add a line only when you saw the fault. A mandate that grows to 3,000 words will be ignored by a free model.

### 7.4 How the mandate scanner works (read this twice)

From `harness/vocabulary.py` and `harness/check.py`:

- `harness check` reads **every** mandate line and extracts three shapes of token: a path starting with a slash, a snake_case word, and a kebab-case word. All are lowercased.
- A token is flagged only if it **exactly matches** an entry in `challenges/exposure/vocabulary.json` (62 entries: endpoint paths, field names, error codes, test ids). The organizers audit against the same list after the deadline.
- Plain English words such as "amount", "status" or "window" are not in it. Tokens like a path with a leading slash, or any snake_case or kebab-case word, are the risk. Safest rule: **never write a slash-path, snake_case word or kebab-case word in a mandate**, even a generic one. Use ordinary words and spaces.
- It scans mandates only. Your task prompt, the ledger, the tests and `FACTORY.md` may use track words freely. (Do not copy the whole vocabulary list into `FACTORY.md` as an example of what you avoided; keep that file about your factory.)
- `usage.json` also checks that every model a seat actually ran is declared in some mandate's `Model:` line.

Lint script (outside the repository, for your own use; run from the kickoff folder):

```sh
python - <<'PY'
import glob, sys
sys.path.insert(0, ".")
from harness import vocabulary
vocab = set(vocabulary.for_track("exposure"))
bad = 0
for f in sorted(glob.glob("../band-work/result/mandates/*.md")):
    for n, line in enumerate(open(f).read().splitlines(), 1):
        for kind, term in vocabulary.terms_in(line):
            if term in vocab:
                print("FLAG", f, n, kind, term); bad += 1
print("flags:", bad)
PY
```

---

## 8. Phase 2: rehearse on the toy track (Dec 16)

The toy is unscored and has the same shape as the real track. Its point is to rehearse the *whole loop including submission*, not to finish quickly.

### 8.1 Steps

```sh
mkdir -p ../band-work/toy-result/stage-1 ../band-work/toy-result/mandates
cp scaffold/* ../band-work/toy-result/stage-1/
cp ../band-work/result/mandates/*.md ../band-work/toy-result/mandates/   # use YOUR mandates, not the toy samples
git -C ../band-work/toy-result init -b main
(cd ../band-work/toy-result && pwd)      # copy this absolute path into the prompt
```

1. In Band Desktop, create the seats (`lead`, `builder`, `verifier`, `critic`), each with its own identity, harness OpenCode, model through your proxy. Add all to one room.
2. Send each seat one direct `@handle` message and check each replies.
3. Give the lead the toy's stage 1 spec with the absolute result path. Or, to rehearse the real thing, give it all four stage file names at once (Section 10.2).
4. Check each stage the same way the real track is checked:

```sh
python -m harness run --track toy --repo ../band-work/toy-result --stage 1 --out ../band-work/checks/toy-s1
```

   The toy's own notes explain that `--stage 1` and `--stage 3` print one expected `fail` line (the next stage's suite, an overshoot check). The last line that matters is `claimed stage: N`.
5. **Finish the loop:** download the room (Section 11.1), save it as `room.json`, then run `python -m harness check ../band-work/toy-result --track toy`. This is the only check that proves gates 1 and 2 without Docker.

### 8.2 What to look for in the toy run

- Did every seat reply `accepted` or `blocked` to a handoff?
- Did handoffs paste the **whole** requirements? (Pointing at an earlier message is insufficient under the rules.)
- Did the verifier, not the builder, run the harness?
- Was there at least one real rejection that changed something? (If not, make the toy harder, for example by running it on your weakest model, to see the factory's recovery path.)
- Any approval prompt that waited for you? If yes, fix permissions now.
- Did the credential scan flag `room.json`? Find out why now.
- How many tokens, how many minutes? Write them down.
- Does the `evidence/` folder pass `harness check`? (This settles my layout reading.)

### 8.3 Fault list ritual

At the end of the toy run, write every fault on one page: seat, symptom, root cause, generic mandate line that would prevent it. This page is also raw material for `FACTORY.md` ("what we tried that failed").

---

## 9. Phase 3: practice runs on the real track (Dec 17 and 18)

### 9.1 Practice run 1 (Dec 17): find the faults. You may step in.

Purpose: learn how the factory fails on the real spec. Steer freely; nothing is judged.

1. New room, new empty result repository, memory empty.
2. Dispatch stage 1 only, as in Section 10.2, with the lead's task text.
3. Watch; do not fix. When it stalls, note why, then unstick it and carry on.
4. After stage 1 and stage 2 (or as far as time allows): run `harness run --track exposure --repo ... --stage N --mode isolated --out ...` yourself and compare with what the verifier claimed. Any gap between the verifier's PASS and the real harness is a verifier fault.
5. **Estimate the Exposure score** (this is the 30% criterion and `harness run` does not report it). The guide's recipe, adapted: build the stage's starting policy from the spec as a plain reference service on port 8081, your service on 8080, then:

```sh
cd challenges/exposure/test
python - <<'PY'
import held, world_2 as world
def loss(url):
    played = world.World(world.make_quarter(7), world.Http(url), 2)
    result = played.play()
    world.audit(played)
    return result.loss
start = loss("http://127.0.0.1:8081")
mine  = loss("http://127.0.0.1:8080")
print(start, mine, held.quarter_score(mine, start))
PY
```

   Use many seeds (and from stage 3 the stage's `PROFILES`). A `WorldError` tells you which rule broke, which request was late, or which record differed from what the simulator told the service. Any one of those scores a quarter at zero.
6. **Mine the hidden-test blind spots.** Ask the critic seat (in a practice run only) to list every sentence in the spec that no shipped check exercises. Use that list for the Discord batch (Section 3, question 8).
7. Write the fault list, edit the mandates (Section 7.3), re-lint, commit mandates v2.

### 9.2 Practice run 2 (Dec 18): the dress rehearsal. Hands off.

Purpose: prove the factory runs without you. This is the final run in everything but name.

1. Fresh room, fresh result repository, **empty memory**, same machine, same proxy, same keys.
2. Dispatch exactly as you will on the day (Section 10.2). Then do nothing at all.
3. Whatever happens, let it run to the lead's final report or to a stuck state. Write down where and why it stalled.
4. Afterwards: run `harness run --all --mode isolated` on a **fresh clone**, `harness check`, and the manual `RUN.md` walk-through.
5. Decide: **freeze the mandates** on the evening of Dec 18. After the freeze, no edits unless a defect would otherwise cost you an entry.

If run 2 fails badly, you have two final-run windows left (Dec 19 and Dec 20). Do not freeze a factory that stalls; fix the cause first.

---

## 10. Phase 4: the final run (Dec 19, with Dec 20 as the safety window)

### 10.1 Preflight checklist (do all of it, every time)

- [ ] Mandates are the frozen version, all five `Harness:`/`Model:` lines filled with real values.
- [ ] Lint shows 0 flags; `harness check` on an empty-ish repo shows no mandate problems.
- [ ] A **new** room, a **new** empty result repository (`git init`), git author configured per seat.
- [ ] Band Desktop memory and any shared memory emptied. No global `CLAUDE.md`, `AGENTS.md` or skills loaded, unless they are in `mandates/`.
- [ ] Proxy running; every key tested with one tiny request this morning; daily quotas near full; fallback provider tested.
- [ ] Seats can only reach the proxy address, not the key file.
- [ ] Permissions pre-approved for every seat; one dummy command run in each seat to prove no prompt appears.
- [ ] Docker daemon running and warm: do one isolated build before starting (the first isolated run installs the runner's dependencies and browser and takes longer).
- [ ] Machine will not sleep. Mains power. Stable network. Disk space free.
- [ ] Screen recording tool open and tested (OBS or the OS recorder).
- [ ] Nothing else heavy running (a local model, a browser with 50 tabs, builds). The guide warns that a busy host makes timing checks fail.
- [ ] You know your hands-off rule: after the dispatch you only watch, record, and note timestamps.

### 10.2 The dispatch

The guide allows two ways: paste each stage separately, or give the lead all four stage file names at once so it opens each spec only when that stage starts. The second is easier to keep clean. Adapt the guide's example, and add your evidence-folder and quality instructions.

```text
You are the lead seat for our factory. Build all four stages, coordinating the other
seats and keeping every stage in its own complete, buildable folder.

Workspace root: <ABSOLUTE WORKSPACE PATH>
Working folder: <ABSOLUTE WORKSPACE PATH>/starfield-buildathon-2026
Track: exposure
Result repository: <ABSOLUTE WORKSPACE PATH>/band-work/result
Evidence folder: <ABSOLUTE WORKSPACE PATH>/band-work/result/evidence

Build each stage from its own spec, starting from the previous stage's code. Do not open
a later stage's spec until the stage before it is complete and accepted, and do not change
a stage folder once the next spec is open. Keep every seat busy within the current stage.

Specs: <WORKSPACE>/starfield-buildathon-2026/challenges/exposure/spec/stage-1.md to stage-4.md
Folder layout in the result repository: stage-1/, stage-2/, stage-3/, stage-4/.
Read each spec only when its stage starts and build what it asks.
Keep earlier stages unchanged. Each service needs its own Dockerfile, RUN.md and source.

The organizer's check command for a stage is:
  python -m harness run --track exposure --repo <result repo> --stage N --mode isolated --out <new folder>
Each run needs a new output folder. Run one check at a time. Only the verifier runs it.
Read the full log of every failure.

The organizer also ships a simulator for each stage (named for that stage, in the test
folder of the track). When a stage starts, the verifier plays it on several seeds against
the running service and runs its audit. A rule break, an answer slower than the request
time limit, or a report that differs from what the simulator told the service is a hard
failure of that stage, because it makes a whole quarter worth nothing.

A shipped check going green is not evidence that a stage is done. Before accepting a stage,
make sure the work has been proven against every line of that stage's requirements,
including what the shipped checks never ask.

Save wall-clock time: run independent work in parallel, such as reviewing while checks run.
Avoid repeating work another seat has already verified.
```

Rules for the day:

- Send **nothing** between dispatches. "Looks good, continue" is steering. Dispatching the same stage twice is a rerun.
- Do not add design hints, verdicts, or anything from a later stage to the dispatch. The dispatch says what to build, where, and how the band works.
- If the organizers publish a spec clarification, only paste it if Discord says that is allowed (Section 3, question 5).

### 10.3 While it runs

You may: watch, record the screen, note timestamps of key moments for the video.
You may not: answer a seat, click an approval, fix a file, restart a seat, retry a dispatch, comment in the room.

If the **infrastructure** dies (proxy crashed, internet down, a provider banned), you have two honest options. Either let the factory record the blocker as the stage outcome, or abandon the run and start again from scratch in a **fresh room and a fresh result repository**. Only the room you submit is judged, so an abandoned attempt costs you time but not points. What you must not do is patch the problem and carry on in the same room: the log would show a human intervention and a rerun inside the judged run. Note any abandoned attempt and why in `FACTORY.md`.

### 10.4 After the run

1. Do not touch `stage-N/` by hand. If something is broken, the factory has to fix it in a rerun.
2. Run the isolated check on every stage folder (`--all`).
3. Download the room immediately (Section 11.1).
4. Read the results honestly. If the final run failed to produce a stage 1 that builds, use Dec 20 for a second full run.

---

## 11. Phase 5: packaging and submission (Dec 20 to 21)

### 11.1 Record the room

The room log is the proof the band wrote the code. No harness command fetches it.

1. In Band Desktop open the room, click the `⋮` menu at the top right, choose **Open in Band**. The room opens in the Band console under **Sessions**.
2. In the console click the room's `⋮` menu, then **Download**, then **Download full session**. Not "Download filtered".
3. Rename the file to `room.json`, **do not edit it**, and put it at the repository root. If you used one room per stage, use `room-1.json` to `room-4.json` instead, and then `room.json` must not exist.
4. The file is public and unredacted. Read it before committing. If `harness check` flags a credential: rotate that credential, then replace the value in `room.json` with `[REDACTED]`.

Download it only after the work is done, so it holds the whole collaboration.

### 11.2 `usage.json`

```sh
python -m harness usage <WORKSPACE> --out <WORKSPACE>/band-work/result/usage.json
# leave out a setup or practice session that touched the workspace:
#   --exclude <session id>
```

It reads Claude Code and Codex session logs only. If every seat ran on OpenCode, it may find no sessions. In that case run it on the toy rehearsal first to see what it writes (I read the source: `harness check` does not require this file, only the guide lists it), commit what it produces, and say plainly in `FACTORY.md` that the real usage is in the hand-written table.

### 11.3 `FACTORY.md` (25% of the score depends on it)

Judges ask whether another team could stand your factory up from `FACTORY.md` and `mandates/` alone. Suggested outline:

1. **Overview in one paragraph:** what the factory is, how many seats, what it produced, which stage it reached.
2. **Seats:** one table. Name, harness, model, provider, where it ran, what it owns, what it never does.
3. **Provider layer:** the proxy, how keys were pooled, fallbacks, daily reset timing, why seats never saw a key. (Never list a key, not even partial.)
4. **Setup steps** another team can follow: tools and versions, how seats are created, how the room is set up, the dispatch text (the task text may use track words; the mandates may not).
5. **The loop:** the stage loop from Section 6.5 and the gates, with the reason for each gate.
6. **How it catches bad work:** concrete examples from your real room log, with timestamps. For example: the verifier's reference model found a divergence the shipped checks never asked about; the critic's mutation survived and exposed a weak test; a check that errored was reported as failed rather than passed.
7. **What failed and what we changed:** the fault lists from the toy and practice runs, and the generic mandate line each produced.
8. **Measured cost and time:** per seat (model, tokens, time), total wall-clock for each stage, hardware, and spend ($0 if free, with your own measurement of provider usage). Include the abandoned runs and why.
9. **What it cost us in design:** what you chose not to do and why (for example, no autonomous merge of anything the verifier had not run).
10. **Known limits and what we would do with more time.**
11. **Reuse:** which parts would carry to a different problem (the mandates, by the rule that they are generic) and which would not.

Write it yourself in your own words from your real numbers. Do not ask the factory to write it; this file is explicitly yours to write.

### 11.4 `README.md`

Team name and members, track, how to read the repository (where mandates, evidence, stages and room log are), how to run each stage (link to each `RUN.md`), and an honest line on the stage you reached.

### 11.5 Presentation and video

- **The video must show the factory working:** the room, a handoff between seats, and the result it produced. The guide says a slideshow about the factory is not the same as the factory. Use the screen recording of the real final run.
- A good structure for 3 to 5 minutes: (1) 20 s: what the factory is. (2) 60 s: the room, with a real handoff and reply. (3) 60 s: a bad result the factory caught and how it changed the work. (4) 45 s: the running dashboard and one API call. (5) 30 s: the numbers (stage reached, time, models, spend).
- Speed up long waits (time-lapse) but never fake or re-stage events. Captions and a voice-over added after the fact are fine, but the footage must be real.
- The presentation (PDF or slides) explains the design, what it cost, a bad result it caught, and the stage reached. It does not replace `FACTORY.md`. You already have a Remotion workflow and a data-driven PDF generator in your portfolio; they are good tools for captions and the deck.

### 11.6 Final checks, against a fresh clone (guide's own list)

1. Push the repository, then clone it somewhere new and run `python -m harness check <clone> --track exposure`. Things invisible from your working directory (an uncommitted file, a stage folder with its own `.git`) only show up here.
2. `python -m harness run --track exposure --repo <clone> --all --mode isolated`. Every folder you submit should print `claimed stage: N`, and the chain must be unbroken from `stage-1`.
3. Follow each stage's `RUN.md` by hand in a clean environment, then open the dashboard in a browser at phone and desktop widths.
4. Open `room.json`. Find the two-way `@handle` exchange between two of your seats, and confirm history was not rewritten (no amend, rebase or squash).
5. `README.md` and `FACTORY.md` are real, not placeholders.
6. Re-read every mandate: could a team building something else use it? Any path, field, error code or test id has to go.
7. Skim the repository for anything private. If a credential was ever pushed, rotating it is the only fix; deleting the line does not unpublish it.
8. Submit the repository URL, presentation and video through the announced channel and keep the receipt.

---

## 12. Day-by-day schedule (Dhaka time)

Times are my suggestions. Free-tier runs are slow, so I plan fewer, longer runs.

| Date | Goal | Done when |
|---|---|---|
| **Tue Dec 15 (today)** | Questions on Discord (Section 3). WSL2, Docker, Python 3.12, harness venv and Playwright working. Band Desktop installed, account made. Key inventory started. Read the participant guide once in full. | `python -m harness --help` works; Docker runs; Discord questions posted |
| **Wed Dec 16** | Finish key inventory. Run the gauntlet (Section 4.3). Build the proxy (Section 5). Create seats in Band and test `@handle` messages. Run the toy end to end with the draft mandates, including download of the room and `harness check` on the toy repo. | Toy checks green, toy `harness check` clean, fault list written, decision made on free versus paid for the Builder |
| **Thu Dec 17** | Practice run 1 on the real track, stages 1 to 2 at minimum. You may steer. Estimate Exposure scores. Retro, mandates v2. Start the Discord clarification batch. | Fault list with generic fixes, token and time measured |
| **Fri Dec 18** | Practice run 2: hands off, fresh room, fresh repo, empty memory. Full check on a fresh clone. Mandates **frozen** in the evening. Check provider reset times for tomorrow. | Run completed or stall cause understood; mandates frozen |
| **Sat Dec 19** | **Final run #1.** Start shortly after the main pool resets. Record the screen. | Lead's final report, or documented stall |
| **Sun Dec 20** | Contingency: final run #2 only if #1 produced no valid stage 1. Otherwise package: download room, usage, write `FACTORY.md`, `README.md`, cut video, build deck. | All files in the repo; video exported |
| **Mon Dec 21** | Fresh-clone checks, fix **non-code** problems (docs, layout) only, submit by midday. Keep the receipt. | Submission confirmed, well before 23:00 |

If you must choose between a second practice run and a safer final run, spend the time on the final run.

---

## 13. Risk register

| Risk | Likelihood | Impact | What you do |
|---|---|---|---|
| Free tier cannot carry a coding agent (request larger than the per-minute cap) | Medium | Severe | Gauntlet on day one; keep a small paid budget in reserve for the Builder |
| Daily quota runs out mid-stage | High | Severe (no rerun allowed inside the judged run) | Pool many keys; start right after reset; two untouched fallback providers; lean on a state file so a seat can resume on another model |
| Rate-limit storms (429s) from five parallel seats | High | Medium | Fewer parallel seats; cooldown and retries in the proxy; classify as infrastructure |
| Provider bans keys for multi-account use | Low to medium | Catastrophic | Use only keys you legitimately hold; do not make new accounts to dodge limits |
| Key leaks into `room.json` | Medium | Severe (public repo) | Seats cannot read key files; placeholder is not shaped like a key; `harness check` after every practice run |
| Approval popup blocks a seat | Medium | Severe (counts as steering) | Pre-approve; prove with a dummy command |
| Mandate names a track term | Medium | Disqualifying | Lint after every edit; use plain words only; re-read before commit |
| Later spec opened early | Medium | Lowers Factory and Teamwork | The lead mandate and dispatch forbid it; `state.md` records when each spec was opened |
| Builder writes to the tests | Low | Disqualifying | Builder does not open check source; critic flags sample-value copying and test-shaped code |
| Hand-written code in `stage-N/` | Low | Stage does not count | You never touch it, ever |
| A stage folder with its own `.git` | Medium | Stage empty for judges | Builder mandate says delete it; fresh-clone check |
| Service works in host mode, fails isolated | Medium | Stage fails | The verifier uses isolated mode for each stage's final check |
| 1-second limit missed under load | Medium | Quarter worth zero | Verifier measures the slowest request at maximum data volume with margin |
| Data lost on hard kill | Medium | Restart tests fail | Durability test with a hard kill in the verifier's suite |
| Run too slow to finish four stages | High on free tier | Lower score | Prioritise stages 1 and 2 solid; stage 3 and 4 are bonus |
| Windows quirks (paths, Docker) | Medium | Lost hours | WSL2 for everything; test the Docker path on day one |
| Local machine overloaded during checks | Medium | False timing failures | One check at a time; no heavy local model on the same machine |
| Docker sandbox expectations | Low | none | Not required; OpenCode seats cannot use it |

---

## 14. Ideas added beyond the basics

These are my own additions to the plan, in rough order of value for you:

1. **The model gauntlet.** Assign seats from measured behaviour, not from names.
2. **A provider proxy with fallbacks.** Gives key rotation without any rotation code in the room.
3. **A reference model plus seeded random replay.** The verifier compares the service against an independently written model over long random sequences, and prints the seed so any failure replays. This is the single best way to find what the 91% to 97% of hidden tests will ask.
4. **A "broken quarter" detector.** Because one rule break, one slow answer or one misreport zeroes a whole quarter, the verifier plays the organizer's simulator on several seeds and runs its audit on every candidate commit. It is cheaper to catch this per commit than at the end.
5. **A hard-kill test.** Kill the container without warning, restart it, and check everything the service acknowledged is still true. Free models often forget durability.
6. **Latency guard with margin.** Measure the slowest request at the largest data volume and keep at least a three-times margin under the limit, because the judges' machine may be slower than yours.
7. **Tuning set and holdout set for planning quality.** The specialist tunes on some simulator seeds and accepts a change only if different seeds also improve. This is the genuine way to improve the Exposure score without writing to the tests or hardcoding generator internals.
8. **Append-only verdicts that name the commit**, and the lead's rule that both verdicts must name the same commit. It gives you an auditable acceptance trail and teamwork evidence.
9. **Commit trailers.** In mandates v2 add a generic line: end every commit message with `Seat:` and `Ledger:` trailers. It makes "the code traces to the room" visible in git history without anyone reading the room.
10. **The state file** so a seat can resume after a stall or a model switch.
11. **Weak-model stress test.** Run the toy once on your weakest model. A factory that survives that is robust.
12. **Stall watchdog in the lead mandate** (v2 idea): if a seat is silent for a set time, the lead pings it by handle, then re-hands the item. Time-boxed items also help the delivery-time tiebreak.
13. **Time-lapse friendly recording.** Record the entire final run, then cut. You cannot re-shoot a judged run.
14. **A written fault list after every run**, kept even when the run succeeded. It is the best material for `FACTORY.md` and for the "what failed" section.

---

## Appendix A. What the specs make hard (for retros only)

> **Do not paste any of this into a mandate or into the dispatch.** It names track detail (mandates) and carries material from later stages (the dispatch rules). Use it only for you, to judge practice runs and to understand why a seat failed. I read all four specs to write it, so you should not open the later stages in the room before their time.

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

## Appendix B. Command cheat sheet

```sh
# from the kickoff folder, venv active
python -m harness --help
python -m harness run   --track toy      --repo ../band-work/toy-result --stage 1 --out ../band-work/checks/toy-s1
python -m harness run   --track exposure --repo ../band-work/result --stage 2 --out ../band-work/checks/s2-01
python -m harness run   --track exposure --repo ../band-work/result --stage 2 --mode isolated --out ../band-work/checks/s2-final
python -m harness run   --track exposure --repo ../band-work/result --all --mode isolated --out ../band-work/checks/all-final
python -m harness check ../band-work/result --track exposure
python -m harness usage <WORKSPACE> --out ../band-work/result/usage.json [--exclude <session id>]
```

Remember: `--out` must name a folder that does not exist yet; give every run its own name. Read the last two lines (`highest contiguous stage` and `claimed stage`). The stage N+1 line failing is expected and intended. The shipped checks are a portion of the real ones, so a pass is directional.

## Appendix C. Glossary

- **Seat:** one agent in your Band room with its own identity and mandate.
- **Mandate:** the plain-language file that says how a seat works. Must be generic.
- **Dispatch:** the one human message per stage (or one for all four) that starts the run.
- **Ledger:** the lead's numbered list of every obligation in a stage's requirements, with rulings.
- **Verdict:** an append-only file by the verifier or critic that names a commit and says PASS/FAIL/NOT CHECKED or APPROVE/REJECT.
- **Claimed stage:** the harness's statement that a folder passes at least half of each suite up to its number and does not overshoot into the next stage.
- **Held quarter:** a simulated quarter the judges play that is not in your package.

## Appendix D. What I could not verify

- Whether your MiniMe keys still work, and what any provider's limits are today.
- The exact LiteLLM and OpenCode configuration keys (written from memory; check their current docs).
- Whether Codex can be pointed at your proxy in the way I described.
- The event's disallowed-model list, any credits, and the small-model prize rule.
- The exact deadline and submission channel.
- Whether an empty `usage.json` is acceptable when no seat is on Claude Code or Codex.
