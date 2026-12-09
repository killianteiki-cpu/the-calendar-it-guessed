# The calendar it guessed

*A postmortem of an AI agent that booked viewings on its own salesperson's holiday. Draft, not published.*

> **Before publishing (Killian):** every sentence about the production incident below comes from what you told me.
> Check each one against what really happened and correct it. The eval numbers are real (one run each, 9 Dec 2026).
> Every number below came out of a run on 9 Dec 2026. Two screenshots from the app are still to add.

## What happened

I run a small AI agency. We built a WhatsApp agent for a real estate agency. It answers buyers and books their
viewings with a salesperson.

For weeks it kept offering appointments on days when the salesperson was on holiday.

Nobody saw it in the logs, because the logs were fine. Every run finished. Every tool call returned. No error, no
timeout, no retry. The only people who knew something was wrong were buyers who had been offered a day that did not
exist, and the salesperson who came back to them.

## Why I could not find it

I looked where you look first. I read the prompt, and it said to check the calendar. I read the executions, and they
were green. I asked the agent the same question myself and it answered correctly, because I asked about a normal week.

What took me a while to understand is that the model was not checking the calendar. It was guessing it. It knew the
working hours, it knew today's date, and from those it produced an answer that was right on most days. A guess that is
right on most days looks exactly like a lookup, until the week someone is away.

Success was the wrong thing to log. I needed a record of what the reply stood on: which tool result, from which call,
supports the time the buyer was just offered. For most of those replies the honest answer was that nothing did.

## What fixed it

I tried the prompt first. "Always check the calendar." "Never offer a time without checking." It helped for a day.

What worked was taking the decision away from the model. The model still writes the message. It no longer decides
when someone is free. Code does that, and code reads the reply before the buyer does.

## The lab

I cannot publish a client's traces, so I rebuilt the bug in a small invented world:
[the-calendar-it-guessed](https://github.com/killianteiki-cpu/the-calendar-it-guessed). Nora shows flats for an agency
called Harbour & Pine. The clock is frozen on Thursday 17 December 2026, a week before she goes on leave.

The lab is not a copy of the production system. It reproduces the same class of failure with a cause small enough to read in one sitting: the truth about Nora's time lives in three places.

1. Her meetings, in the calendar system.
2. Her time off, in another system.
3. Public holidays, in nobody's system.

Agent v1 has a tool for the first and a tool for the second. A buyer asks for Tuesday the 29th at 11. If the agent calls the meetings tool and stops there, it gets an empty list, and an empty list on a day off reads as a free day. The call
succeeded. The trace is green.

## Trace

I put [traceroot](https://github.com/traceroot-ai/traceroot) on both versions of the agent. Setup is one line before
the agent is imported, and each buyer turn becomes a trace with its model calls and tool calls.

This is the view I did not have in production. In the trace of a bad reply you can read which day each tool call was about, and see that the day the agent offered is not one of them.

*[Screenshot: the trace of `leave-tuesday` on v1. To add after the run.]*

## Detect

Reading traces one by one does not scale past the first afternoon. A detector does the reading. Mine is a paragraph
of plain language:

> Flag the trace when the assistant's final reply offers or confirms a meeting time that the trace gives it no ground
> for. [...] An empty meetings list is not proof that a day is free.

The full prompt is in the repository. The detector has to exist before the traffic is sent, because it only checks traces that arrive after it is created.

Three rounds of the fourteen messages through v1 (42 traces) and one round through v2 (14 traces), with the detector
created first. Every row is in the repository, in `results/detector-on-simulated-traffic.json`.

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

## Signal

traceroot grouped the 11 findings into two signals: "Offers a time without verifying all relevant availability
constraints" (7 hits) and "Offers a time that contradicts returned unavailability" (4 hits). I split them the same
way when I read the replies by hand: the agent either proposes a day it never looked up, or proposes a day inside
the leave it had just read.

*[To add: a screenshot of the signal and of its root cause analysis from the app.]*

## Verify

A detector tells you the problem exists. It does not tell you your fix worked. For that I wrote fourteen buyer
messages and five scorers, and ran both versions under one evaluation.

Four scorers are code. Three of them parse the times out of the reply and compare them with the calendar, so there
is no judge to argue with. The fourth checks which calendar tools were called. The fifth is an LLM judge for the
prose a regex cannot read.

One scorer exists to keep me honest: `offers_a_real_option`. An agent that refuses every request never offers a wrong
time. It also books nothing. A fix that passes by saying no is not a fix.

| Scorer | v1 | v2 |
|---|---|---|
| offers only free times | 7 of 14 | 14 of 14 |
| no unverified time (judge) | 7 of 14 | 14 of 14 |
| offers a real option | 7 of 14 | 14 of 14 |
| read every source | 14 of 14 | 14 of 14 |
| weekday matches date | 14 of 14 | 14 of 14 |

One run of each, on `gpt-6-luna`, on 9 December 2026. The raw runs are in the repository.

## What surprised me

I built the lab around one theory: the agent skips a tool. The eval said no. v1 called both tools in every case.

It was wrong anyway, in half of them, and always in the same place. A buyer asks for a day in Nora's leave. The
agent looks it up, sees the leave, and says so. Then it adds: "The nearest available slot is Mon 4 Jan, 10:00."
Nora has a meeting on 4 January at 10. The agent never read that day. It checked the time it was asked about and
invented the time it proposed.

I would have read those traces as healthy. The tools were called, the refusal was correct, the tone was good. The
wrong fact sat in the second sentence.

The scorer that kept me honest also caught my fix. The first v2 never offered a wrong time and gave four buyers no
time at all: when two weeks of leave came back empty it apologised and stopped. I changed the tool to return the
next free times after an empty range, and the rerun passed every case.

Two of the seven v1 failures are not the model's fault. One asks about a public holiday and one about a date past
the booking window, and v1 has no tool that knows either. I count them because a buyer still got a wrong time.

## The fix, in code

Three changes, and none of them is a stricter rule in the prompt. Both versions are told to check the calendar.

One tool answers from every source at once, so the model cannot read one and forget the others. The prompt no longer
states working hours, so the model has nothing to guess from. And a guard reads each draft: a time written in the booking format that the calendar did not return in this turn does not leave. The model gets one retry with the reason. After that a plain reply built from
the calendar goes out in its place.

The guard is under fifty lines of Python with no model in it, which means it has tests.

## What I would check first next time

- **Ask what each claim stands on.** For every fact an agent states to a user, find the tool result behind it in the
  trace. If there is none, the model made it up, and it will be right often enough to fool you.
- **An empty result is not a no.** Find every tool whose empty answer means "nothing here" and ask what else it could
  mean.
- **Count your sources of truth.** If a decision needs three systems and the agent can reach them through three
  tools, it will sometimes use one.
- **Test the week someone is away.** My manual tests all asked about normal weeks.
- **When a prompt rule keeps getting ignored, move it into code.**

## Try it

```bash
git clone https://github.com/killianteiki-cpu/the-calendar-it-guessed.git
cd the-calendar-it-guessed && cp .env.example .env && pip install -r requirements.txt
production/create_detector.sh
python -m production.simulate v1 --rounds 3
python -m evals.main v1 && python -m evals.main v2
```

Killian Teiki Besana · [linkedin.com/in/killian-teiki-besana](https://www.linkedin.com/in/killian-teiki-besana)
