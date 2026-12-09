# The contribution to traceroot-ai/traceroot

Not part of the lab. Notes for the issue and the pull request, kept here until they are opened.

## Issue first

traceroot's CONTRIBUTING.md asks for an issue before larger work. Title:

`docs: an end to end example of the trace, detect, verify loop on one failure`

Body: the examples folder shows how to connect each framework. None shows the loop the README describes on a single
failure, from a production trace to a compared eval. Offer this lab as `examples/python/improvement-loop/`, and ask
whether they would rather have it in the repo or linked from the docs.

## Pull request, if they say yes

| From this repository | To traceroot |
|---|---|
| `booking/`, `evals/`, `production/`, `tests/`, `requirements.txt`, `.env.example` | `examples/python/improvement-loop/` |
| a shortened `README.md` in the style of `examples/python/agent-eval/README.md` | `examples/python/improvement-loop/README.md` |

Commit title in Conventional Commit style: `docs(examples): add an improvement loop example on a booking agent`.
The CLA is signed once at https://cla-assistant.io/traceroot-ai/traceroot.

## A smaller first pull request

Bugs and docs issues need no approval to start. Open candidates seen on 9 Dec 2026 (check they are still open and
unassigned): #3724 (the CLI docs never mention the `traceroot loops` commands), #3722 (`formatRelativeTime` renders
"Invalid Date"), #3696 (`formatDate` renders NaN for unparseable timestamps).
