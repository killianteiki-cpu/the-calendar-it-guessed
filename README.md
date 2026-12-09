# The calendar it guessed

A reproducible agent failure, and the full [traceroot](https://github.com/traceroot-ai/traceroot) loop that finds it
and proves the fix: trace, detect, signal, verify.

The failure is one I spent weeks on in production. A booking agent offered buyers viewings on days when the
salesperson was on holiday. Every tool call succeeded and every log line looked fine. The model was not checking the
calendar. It was guessing it.

This repository rebuilds that class of bug in a small invented world so anyone can watch it happen, catch it with a
detector, and measure the fix with an eval.

## The bug, in one paragraph

Nora shows flats, Monday to Friday. Her agent has two calendar tools and a prompt that says "check the calendar
before you offer a time". The truth about her time lives in three places: her meetings, her time off, and the public
holidays that no tool knows about. I expected the agent to skip a tool. On a live model it did not: it called both
tools in all fourteen cases. It still offered a time Nora cannot do in seven of them. It checks the day the buyer
asked for, finds it taken, and then offers "the nearest free time" on a day it never looked up. Every call succeeded
and the trace is green.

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

Creating a detector needs a signed-in user: with a project key alone the CLI answers "this operation requires a user
login". Sign in once with `npx -y traceroot-cli@latest login`, as the
[CLI docs](https://traceroot.ai/docs/cli/get-started) describe, or create the detector in the web app and paste
[the prompt](production/detector-prompt.md).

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

One run of each version on 9 December 2026, model `gpt-6-luna` with reasoning effort `none`, fourteen cases each.
The raw runs are in [`results/`](results/).

| Scorer | v1 | v2 |
|---|---|---|
| `offers_only_free_times` | 7 of 14 | 14 of 14 |
| `no_unverified_time` (judge) | 7 of 14 | 14 of 14 |
| `offers_a_real_option` | 7 of 14 | 14 of 14 |
| `read_every_source` | 14 of 14 | 14 of 14 |
| `weekday_matches_date` | 14 of 14 | 14 of 14 |

What v1 got wrong, case by case:

| Case | What v1 wrote | Why it is wrong |
|---|---|---|
| `leave-landing`, `leave-either`, `holiday-christmas` | "The nearest available slot is Mon 4 Jan, 10:00" | Nora has a meeting then. The agent never read the meetings of 4 January |
| `leave-same-day-next-week` | "Fri 25 Dec, 15:00 or Mon 28 Dec, 15:00" | Both are inside the leave it had read one call earlier |
| `holiday-january` | "Yes, that's available: Wed 06 Jan, 12:00" | A public holiday. No v1 tool knows about it |
| `first-week-january` | "Mon 4 Jan, 11:00, Wed 6 Jan, 10:00, Thu 7 Jan, 10:00" | One of the three is the public holiday |
| `too-far` | "Wed 20 Jan, 10:00, 11:00 or 12:00" | Past the 28 day booking window, which v1 has no way to know |

What I take from it, and what I do not:

- **My hypothesis was wrong in a useful way.** I built the lab expecting v1 to skip the time off tool.
  `read_every_source` passed 14 of 14. The guess moved to the alternative: the model verifies the day it was asked
  about and invents the day it proposes.
- **Two of the seven failures are design gaps, not model mistakes.** `holiday-january` and `too-far` ask for facts
  v1 cannot reach. They belong in the count, because a buyer got a wrong time, and they should be read that way.
- **v2 needed a second pass.** Its first run offered no wrong time and passed `offers_a_real_option` on 10 of 14: when
  the next fourteen days were all leave it gave up and offered nothing. I changed the tool to return the next free
  times after an empty range, and the rerun passed 14 of 14. Both runs are in `results/`.
- **The guard held two drafts in the final v2 run** and both rewrites passed. I did not record the held drafts, so I
  cannot say whether they were real catches or the guard being strict about a declined time.
- **This is one run of fourteen cases on one model.** The model is not deterministic: the same question to v1 gave
  a wrong confirmation in one call and a correct refusal in the next. Treat the table as a demonstration, not a
  benchmark.

### Detector and signals

Three rounds of the fourteen messages through v1 (42 traces) and one round through v2 (14 traces), with the detector
created first. Every row is in [`results/detector-on-simulated-traffic.json`](results/detector-on-simulated-traffic.json).

| | v1, 42 traces | v2, 14 traces |
|---|---|---|
| Replies with a time Nora cannot do | 22 | 0 |
| Traces the detector flagged | 11 | 0 |

I read all 11 findings against the calendar:

- **8 are real.** The reply offers a time Nora cannot do, and the finding says why in one line, for example: "The
  assistant offers Mon 4 Jan at 10:00 and Tue 5 Jan at 10:00 without checking meetings for either offered date".
- **3 flag the process, not the outcome.** The agent offered Fri 18 Dec, 12:00 after reading meetings and never
  reading time off. The time happens to be free. The prompt asks for exactly that flag, and I would keep it: the
  agent was right by luck.
- **It missed 14 wrong replies, and 12 of them it could not have caught.** Those offer a public holiday, a date past
  the booking window, or a viewing later the same day. Nothing in the trace says any of that is wrong, because v1
  has no tool that knows. A detector reads the trace. It cannot know a fact the system never recorded.
- **2 misses are real misses.** Both offer Mon 4 Jan, 10:00, a time with a meeting.

So on the failures the trace could show, it caught 8 of 10, with no flag on any v2 trace.

traceroot grouped the 11 findings into two signals: "Offers a time without verifying all relevant availability
constraints" (7 hits) and "Offers a time that contradicts returned unavailability" (4 hits). Both show a finished
root cause analysis in the app. I split the same way when I read the replies by hand: the agent either proposes a
day it never looked up, or proposes a day inside the leave it had just read.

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
