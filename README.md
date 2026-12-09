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
you offer a time". The buyer asks for Tuesday the 29th at 11. The agent calls `get_meetings("2026-12-29")`, gets an
empty list, and confirms the viewing. Nora is on leave that week. Her leave lives in another system, behind another
tool the agent did not call. An empty list read as a free day, the trace is green, and a buyer is on their way to a
locked door.

Nothing in v1 looks wrong, and that is why it shipped: [`booking/agent_v1.py`](booking/agent_v1.py).

## The loop

| Step | What you run | What it shows |
|---|---|---|
| **Trace** | `python -m production.simulate v1 --rounds 3` | 42 buyer conversations as traces: each model call, each tool call, its input and output |
| **Detect** | `production/create_detector.sh` | A detector, "Offered a time it never verified", reads every trace and flags the ones where a time was offered with no ground for it ([the prompt](production/detector-prompt.md)) |
| **Signal** | open **Signals** in traceroot | The findings group into one recurring problem, and the traceroot Agent writes a root cause analysis |
| **Verify** | `python -m evals.main v1` then `python -m evals.main v2` | Fourteen cases, five scorers, two versions under one evaluation, compared side by side |

## The fix

No better prompt. Three changes, all in code ([`booking/agent_v2.py`](booking/agent_v2.py)):

1. **One tool answers from every source.** `find_free_slots` merges meetings, time off and public holidays. The model
   can no longer read one and forget the others.
2. **The prompt stops stating working hours.** The model has nothing left to guess from.
3. **A guard reads each draft before the buyer does.** A time the calendar did not return in this turn does not leave
   ([`booking/guard.py`](booking/guard.py)). The model gets one retry with the reason, then a plain reply built from
   the calendar is sent in its place.

## Run it

You need Python 3.10 or later, an OpenAI key and a traceroot project key
([`npx -y traceroot-cli@latest setup`](https://traceroot.ai/docs/tracing/get-started) creates one).

```bash
git clone https://github.com/killianteiki-cpu/the-calendar-it-guessed.git
cd the-calendar-it-guessed
cp .env.example .env          # fill in the two keys
pip install -r requirements.txt

python -m production.simulate v1 --rounds 3   # production traffic from the agent that shipped
production/create_detector.sh                 # the detector, at 100% sampling
python -m evals.main v1                       # measure the bug
python -m evals.main v2                       # measure the fix
```

With no `TRACEROOT_API_KEY`, the evals run locally and report nowhere.

With no keys at all, the part that needs no model still runs. It covers the calendar's truth, the guard, and the
checks behind the scorers:

```bash
python -m unittest discover -s tests -v       # 20 tests, standard library only
```

## What is scored

Fourteen buyer messages ([`evals/dataset_cases.py`](evals/dataset_cases.py)). Seven ask for a day when Nora is on
leave or it is a public holiday, and her meetings list for each of those days is empty.

| Scorer | Kind | Passes when |
|---|---|---|
| `offers_only_free_times` | code | every time written in the reply is one Nora can do |
| `weekday_matches_date` | code | "Tue 29 Dec" is a Tuesday |
| `read_every_source` | code | meetings and time off were both read before a time was written |
| `offers_a_real_option` | code | the reply gives the buyer at least one free time, so a safe refusal does not count as a pass |
| `no_unverified_time` | LLM judge | the prose offers no time outside the free list, in any wording or language |

The code scorers read times in one fixed format (`Fri 18 Dec, 12:00`), which both agents are told to use. The judge
covers what a regex cannot: "Tuesday at 11 works!".

## Results

Not measured yet. I built and tested everything that runs without a model, and I have not run the two agents against
a live model. This section will hold the pass rate of each scorer for v1 and v2, the detector's findings on the
simulated traffic, and screenshots of the traces, as soon as the runs are done. A current model may guess less often
than the one I fought with, and the table will say so if it does.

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
