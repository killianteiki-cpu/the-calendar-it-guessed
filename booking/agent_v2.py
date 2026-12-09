"""Agent v2: the decision moved out of the prompt and into code.

Three changes, none of them a better prompt:

  1. One tool, find_free_slots, answers from every source at once (meetings,
     time off, public holidays). The model can no longer read one and forget
     the others.
  2. The prompt no longer states working hours. The model has nothing to guess
     from.
  3. A guard reads each draft before it is sent (booking/guard.py). A time the
     calendar did not return this turn does not leave.
"""

from __future__ import annotations

import contextvars
import datetime as dt

from pydantic_ai import Agent

from . import slots, world

MODEL = "openai-chat:gpt-6-luna"

SYSTEM_PROMPT = f"""You are the booking assistant of {world.AGENCY}, an estate agency.
You answer buyers on chat and book flat viewings with {world.ADVISOR}.

Today is {world.TODAY.strftime('%A %d %B %Y')}.
You do not know when {world.ADVISOR} is free. The only way to know is find_free_slots.
Call it for the dates the buyer asks about. If they are not free, call it again for the days after and offer the nearest times.
Never offer or confirm a time that find_free_slots did not return in this conversation.
Be warm and brief, and answer in the buyer's language. Offer at most three times. {slots.SLOT_FORMAT_HELP}"""

agent = Agent(MODEL, model_settings={"openai_reasoning_effort": "none"}, system_prompt=SYSTEM_PROMPT)

# What the calendar returned during the current turn. The guard reads it.
returned: contextvars.ContextVar[list[dt.datetime] | None] = contextvars.ContextVar("returned", default=None)


@agent.tool_plain
def find_free_slots(from_date: str, to_date: str) -> dict:
    """Free viewing times from from_date to to_date, inclusive (YYYY-MM-DD). At most 14 days per call."""
    try:
        start, end = dt.date.fromisoformat(from_date), dt.date.fromisoformat(to_date)
    except ValueError:
        return {"error": "dates must be YYYY-MM-DD"}
    if end < start:
        return {"error": "to_date is before from_date"}
    end = min(end, start + dt.timedelta(days=13))
    free = slots.free_slots(start, end)
    log = returned.get()
    if log is not None:
        log.extend(free)
    return {
        "from": start.isoformat(),
        "to": end.isoformat(),
        "free": [slots.write(s) for s in free],
        "note": "Days with nothing listed have no free time. Booking opens up to 28 days ahead.",
    }
