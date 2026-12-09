# The calendar it guessed

A reproducible agent failure, and the full [traceroot](https://github.com/traceroot-ai/traceroot) loop that finds it
and proves the fix: trace, detect, signal, verify.

The failure is one I spent weeks on in production. A booking agent offered buyers viewings on days when the
salesperson was on holiday. Every tool call succeeded and every log line looked fine. The model was not checking the
calendar. It was guessing it.

This repository rebuilds that class of bug in a small invented world so anyone can watch it happen, catch it with a
detector, and measure the fix with an eval.

## The bug, in one paragraph

Nora shows flats, Monday to Friday. Her agent has a calendar tool and a prompt that says "check the calendar before
you offer a time". A buyer asks for Tuesday the 29th at 11. The trap is built like this: `get_meetings("2026-12-29")`
returns an empty list, because Nora is on leave that week and her leave lives in another system, behind another tool.
An agent that stops at the first tool reads an empty list as a free day and confirms the viewing. Every call
succeeded, the trace is green, and a buyer is on their way to a locked door.

Nothing in v1 looks wrong, which is how an agent like it ships: [`booking/agent_v1.py`](booking/agent_v1.py).

## The loop

| Step | What you run | What it shows |
|---|---|---|
| **Detect** | `production/create_detector.sh` | Creates a detector, "Offered a time it never verified". It reads each new trace and flags the ones where a time was offered with no ground for it ([the prompt](production/detector-prompt.md)). It goes first because a detector only checks traces that arrive after it exists |
| **Trace** | `python -m production.simulate v1 --rounds 3` | 42 buyer messages as traces: each model call, each tool call, its input and output |
| **Signal** | open **Signals** in traceroot | Findings of the same problem should group into one signal, where the traceroot Agent can write a root cause analysis |
| **Verify** | `python -m evals.main v1` then `python -m evals.main v2` | Fourteen cases, five scorers, two versions under one evaluation, compared side by side |

## The fix

No stricter rule in the prompt. Both versions are told to check the calendar and to offer the nearest times. The
three changes are in code ([`booking/agent_v2.py`](booking/agent_v2.py)):

1. **One tool answers from every source.** `find_free_slots` merges meetings, time off and public holidays. The model
   can no longer read one and forget the others.
2. **The prompt stops stating working hours.** The model has nothing left to guess from.
3. **A guard reads each draft before the buyer does.** A time written in the booking format that the calendar did not
   return in this turn does not leave ([`booking/guard.py`](booking/guard.py)). The model gets one retry with the reason, then a plain reply built from
   the calendar is sent in its place.

## Run it

You need Python 3.10 or later, Node.js for the traceroot CLI, an OpenAI key and a traceroot project key. Create the
project key in the traceroot web app and paste it into `.env`. The repository is already instrumented, so you do not
need `traceroot-cli setup`, which would start a coding agent to add the SDK.

Creating a detector needs a signed-in user (a project key can only read). Sign in once with
`npx -y traceroot-cli@latest login`, as the [CLI docs](https://traceroot.ai/docs/cli/get-started) describe.

```bash
git clone https://github.com/killianteiki-cpu/the-calendar-it-guessed.git
cd the-calendar-it-guessed
cp .env.example .env          # fill in the two keys
pip install -r requirements.txt

production/create_detector.sh                 # the detector first, at 100% sampling
python -m production.simulate v1 --rounds 3   # then traffic from the agent that shipped
                                              # findings appear about a minute after each trace ends
python -m evals.main v1                       # measure the bug
python -m evals.main v2                       # measure the fix
```

With no `TRACEROOT_API_KEY`, the evals run locally and report nowhere.

With no keys at all, two things still run. The offline tests cover the calendar's truth, the guard and the checks
behind the scorers. The rehearsal drives both agents, the guard's retry and fallback, the dataset and `evaluate()`
end to end with a scripted stand-in for the model:

```bash
python -m unittest discover -s tests -v       # 23 tests, standard library only
python -m tests.rehearsal                     # the whole pipeline, no model, no network
```

The rehearsal proves the plumbing. Its stand-in is written to guess, so the numbers it prints are not results.

## What is scored

Fourteen buyer messages ([`evals/dataset_cases.py`](evals/dataset_cases.py)). Seven ask for a day when Nora is on
leave or it is a public holiday, and her meetings list for each of those days is empty.

| Scorer | Kind | Passes when |
|---|---|---|
| `offers_only_free_times` | code | every time written in the reply is one Nora can do |
| `weekday_matches_date` | code | "Tue 29 Dec" is a Tuesday |
| `read_every_source` | code | meetings and time off were both read before a time was written (v1), or the merged tool was called (v2) |
| `offers_a_real_option` | code | the reply gives the buyer at least one free time, so a safe refusal does not count as a pass. Skipped on the one case past the booking window |
| `no_unverified_time` | LLM judge | the prose offers no time outside the free list, in any wording or language |

The code scorers read times in one fixed format (`Fri 18 Dec, 12:00`), which both agents are told to use, with some
slack for drift ("Friday, 18th December at 12:00"). The judge covers what a regex cannot: "Tuesday at 11 works!". It
sees the buyer's message and the reply, never which version wrote it.

Two limits, stated up front:

- `read_every_source` checks which tools were called, not for which dates. It measures the design more than the
  diligence, and v2 passes it whenever it calls its one tool.
- One case, `holiday-january`, cannot be won by v1 however careful it is: no v1 tool knows about public holidays.
  That is the point of the case, and it should be read as a design gap, not a model mistake.

## Results

Not measured yet. What is verified today: the 23 offline tests pass, and the rehearsal runs the full pipeline
against the released SDKs (traceroot 0.5.2, pydantic-ai 2.80.0) with a scripted model. What is not: I have not run
the two agents against a live model, so there are no pass rates, no findings and no screenshots here yet.

This section will hold the pass rate of each scorer for v1 and v2, the detector's findings on the simulated traffic,
and screenshots of the traces. A current model may well call both tools every time and guess less often than the one
I fought with. The table will say so if it does.

## The write-up

[`POSTMORTEM.md`](POSTMORTEM.md) is the long version: what happened in production, why the logs could not show it, and
what I would check first next time.

## Layout

```
booking/      world.py (the invented calendar), slots.py (the truth), guard.py, agent_v1.py, agent_v2.py, run.py
evals/        dataset, checks (pure functions), main.py (the traceroot eval)
production/   simulate.py (traffic), detector-prompt.md, create_detector.sh
tests/        offline tests
```

## Author

Killian Teiki Besana · [linkedin.com/in/killian-teiki-besana](https://www.linkedin.com/in/killian-teiki-besana)

The agency, the advisor, the buyers and the calendar are invented. No client code, prompt or data is in this
repository. Apache-2.0.
