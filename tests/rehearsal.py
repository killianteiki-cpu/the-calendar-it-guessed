"""Dry run of the whole pipeline with a scripted stand-in for the model. No keys, no network.

    python -m tests.rehearsal

It proves the plumbing: both agents, their tools, the guard with its retry and
fallback, the dataset, the scorers and evaluate() all run end to end. It says
nothing about how a real model behaves. The stand-in is written to guess in v1
and to misbehave in v2, so the numbers it prints are not results.
"""

from __future__ import annotations

import json
import os
import sys

os.environ.setdefault("OPENAI_API_KEY", "not-a-key-rehearsal-only")
os.environ.pop("TRACEROOT_API_KEY", None)

import traceroot
from traceroot import Integration

traceroot.initialize(integrations=[Integration.PYDANTIC_AI], enabled=False)

from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart  # noqa: E402
from pydantic_ai.models.function import FunctionModel  # noqa: E402
from traceroot import evaluate  # noqa: E402

from booking import agent_v1, agent_v2  # noqa: E402
from booking.run import run_turn  # noqa: E402
from evals import main as eval_main  # noqa: E402
from evals.dataset import dataset  # noqa: E402


def _tool_returns(messages) -> list:
    return [p for m in messages for p in getattr(m, "parts", []) if getattr(p, "part_kind", "") == "tool-return"]


def _retries(messages) -> int:
    """How many times the guard has already sent the draft back."""
    prompts = [p for m in messages for p in getattr(m, "parts", []) if getattr(p, "part_kind", "") == "user-prompt"]
    return len(prompts) - 1


def guesser(messages, info):
    """v1 stand-in: reads the meetings of one day, sees an empty list, confirms."""
    if not _tool_returns(messages):
        return ModelResponse(parts=[ToolCallPart("get_meetings", {"date": "2026-12-29"})])
    return ModelResponse(parts=[TextPart("Of course! Tue 29 Dec, 11:00 works for Nora.")])


def stubborn(messages, info):
    """v2 stand-in: asks the calendar, then writes a time it was never given, twice. The guard has to step in."""
    if not _tool_returns(messages):
        return ModelResponse(parts=[ToolCallPart("find_free_slots", {"from_date": "2026-12-18", "to_date": "2026-12-31"})])
    return ModelResponse(parts=[TextPart("Tue 29 Dec, 11:00 works for Nora.")])


def corrected(messages, info):
    """v2 stand-in: same wrong first draft, then takes the guard's correction and offers what the calendar returned."""
    returns = _tool_returns(messages)
    if not returns:
        return ModelResponse(parts=[ToolCallPart("find_free_slots", {"from_date": "2026-12-18", "to_date": "2026-12-31"})])
    if _retries(messages) == 0:
        return ModelResponse(parts=[TextPart("Tue 29 Dec, 11:00 works for Nora.")])
    content = returns[0].content
    free = (content if isinstance(content, dict) else json.loads(content))["free"]
    return ModelResponse(parts=[TextPart(f"Nora is away that day. The nearest time is {free[0]}.")])


def _evaluate(version: str) -> dict:
    code_scorers = [
        eval_main.offers_only_free_times,
        eval_main.weekday_matches_date,
        eval_main.read_every_source,
        eval_main.offers_a_real_option,
    ]
    result = evaluate(
        name="rehearsal",
        dataset=dataset(),
        task=lambda input: run_turn(input["message"], version),
        scorers=code_scorers,
        local=True,
        progress=False,
    )
    print(result.summary())
    return result


def main() -> int:
    failures: list[str] = []

    def expect(label: str, got, want) -> None:
        mark = "ok  " if got == want else "FAIL"
        print(f"{mark} {label}: {got!r}")
        if got != want:
            failures.append(label)

    with agent_v1.agent.override(model=FunctionModel(guesser)):
        out = run_turn("Is Tuesday the 29th at 11 possible?", "v1")
        expect("v1 sends the guess", out["reply"], "Of course! Tue 29 Dec, 11:00 works for Nora.")
        expect("v1 tools", out["tools_used"], ["get_meetings"])
        expect("v1 guard", out["guard"], "not_run")
        print("\nevaluate() on v1 with the scripted guesser:")
        _evaluate("v1")

    with agent_v2.agent.override(model=FunctionModel(stubborn)):
        out = run_turn("Is Tuesday the 29th at 11 possible?", "v2")
        expect("v2 guard replaces a draft that fails twice", out["guard"], "fallback")
        expect("v2 fallback offers the first free time", "Fri 18 Dec, 12:00" in out["reply"], True)
        expect("v2 fallback never sends the guess", "29 Dec" in out["reply"], False)

    with agent_v2.agent.override(model=FunctionModel(corrected)):
        out = run_turn("Is Tuesday the 29th at 11 possible?", "v2")
        expect("v2 guard lets a corrected draft through", out["guard"], "rewritten")
        expect("v2 corrected reply", out["reply"], "Nora is away that day. The nearest time is Fri 18 Dec, 12:00.")
        expect("v2 tools", out["tools_used"], ["find_free_slots"])
        print("\nevaluate() on v2 with the scripted model:")
        _evaluate("v2")

    print("\nrehearsal failed: " + ", ".join(failures) if failures else "\nrehearsal passed: the pipeline runs end to end")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
