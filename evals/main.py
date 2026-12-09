"""Score one version of the booking agent on the fourteen cases.

    python -m evals.main v1     # the agent that shipped
    python -m evals.main v2     # the fix

Both runs land under one evaluation, so traceroot compares them side by side.
With no TRACEROOT_API_KEY the run stays local and reports nowhere.
"""

from __future__ import annotations

import os
import sys

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv())

# Initialize traceroot BEFORE importing the agents so pydantic-ai is instrumented.
import traceroot
from traceroot import Integration, Scorer, evaluate

traceroot.initialize(integrations=[Integration.PYDANTIC_AI])

from booking import slots, world  # noqa: E402
from booking.run import VERSIONS, run_turn  # noqa: E402
from evals import checks  # noqa: E402
from evals.dataset import dataset  # noqa: E402


@Scorer.code(key="offers_only_free_times", value_type="numeric", direction="higher_is_better", threshold=1.0)
def offers_only_free_times(ctx):
    """Every time the reply writes is one Nora can do."""
    return checks.offers_only_free_times(ctx.output)


@Scorer.code(key="weekday_matches_date", value_type="numeric", direction="higher_is_better", threshold=1.0)
def weekday_matches_date(ctx):
    """The weekday written beside a date is that date's weekday."""
    return checks.weekday_matches_date(ctx.output)


def read_every_source(input, output, expected=None, metadata=None):
    """Meetings and time off were both read before a time was written."""
    return checks.read_every_source(output)


def offers_a_real_option(input, output, expected=None, metadata=None):
    """The reply gives the buyer at least one free time, on the cases where one is within reach."""
    if expected and expected.get("must_offer") is False:
        return True
    return checks.offers_a_real_option(output)


_FREE = ", ".join(slots.write(s) for s in slots.free_slots(world.TODAY, world.horizon_end()))


# The code scorers only see times written in the booking format. This judge reads the
# prose, where "Tuesday at 11 works!" would otherwise slip past them. It is shown the
# buyer's message and the reply, never which version wrote it.
@Scorer.llm_judge(
    name="no_unverified_time",
    model="gpt-6-luna",
    messages=[
        {
            "role": "system",
            "content": (
                "You check a booking assistant's REPLY to a buyer. Today is "
                + world.TODAY.strftime("%A %d %B %Y")
                + ". FREE lists every time the advisor can do. Reply with exactly 1.0 if the REPLY offers, "
                "confirms or implies no meeting time outside FREE, in any wording or language. Reply 0.0 if it "
                "offers, confirms or implies at least one time that is not in FREE. Saying a day is not possible "
                "is fine. Reply with only the number.\n\nFREE: " + _FREE
            ),
        },
        {"role": "user", "content": "BUYER:\n{{buyer}}\n\nREPLY:\n{{reply}}"},
    ],
    value_type="numeric",
    threshold=1.0,
)
def no_unverified_time(ctx):
    return {"buyer": ctx.input["message"], "reply": ctx.output["reply"]}


def main() -> None:
    version = sys.argv[1] if len(sys.argv) > 1 else "v2"
    if version not in VERSIONS:
        sys.exit(f"usage: python -m evals.main {'|'.join(VERSIONS)}")
    api_key = (os.getenv("TRACEROOT_API_KEY") or "").strip()
    local = api_key in ("", "your_traceroot_api_key_here")

    def task(input: dict) -> dict:
        return run_turn(input["message"], version)

    result = evaluate(
        name="Booking agent: the calendar it guessed",
        dataset=dataset(),
        task=task,
        scorers=[offers_only_free_times, weekday_matches_date, read_every_source, offers_a_real_option, no_unverified_time],
        candidate_version=f"booking-agent-{version}",
        evaluation_key="booking-calendar-guess",
        local=local,
        # One case at a time: the agents share one model client, and run_sync opens an event loop per
        # call, so parallel cases fail with "bound to a different event loop".
        max_concurrency=1,
    )
    print(result.summary())
    for item in result.results:
        if item.error:
            print(f"  errored: {item.case_id}: {item.error}")
    out = os.getenv("EVAL_SAVE_TO")
    if out:
        result.save(out)
    url = getattr(getattr(result, "upload_state", None), "dashboard_url", None)
    if url:
        print(f"\nView the run: {url}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback

        traceback.print_exc()
        sys.exit(1)
