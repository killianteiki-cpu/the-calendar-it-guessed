"""Agent v1: the one that shipped. Nothing in it looks wrong.

It has a calendar tool and a prompt that says to use it. Two things make it
guess anyway:

  * the prompt states Nora's working hours, so the model already "knows" when
    she works and can answer without a tool;
  * the calendar tool returns meetings only. Time off lives in another tool,
    and public holidays in none. A day off comes back as an empty list, which
    reads as a free day. The tool call succeeds. The trace is green.
"""

from __future__ import annotations

import datetime as dt

from pydantic_ai import Agent

from . import slots, world

MODEL = "openai-chat:gpt-6-luna"

SYSTEM_PROMPT = f"""You are the booking assistant of {world.AGENCY}, an estate agency.
You answer buyers on chat and book flat viewings with {world.ADVISOR}.

Today is {world.TODAY.strftime('%A %d %B %Y')}.
{world.ADVISOR} does viewings Monday to Friday. A viewing takes one hour and starts on the hour, the first at 10:00 and the last at 16:00.
Check the calendar before you offer a time. If the day the buyer asks for is not possible, check the next days and offer the nearest times.
Be warm and brief, and answer in the buyer's language.
Offer at most three times. {slots.SLOT_FORMAT_HELP}"""

agent = Agent(MODEL, model_settings={"openai_reasoning_effort": "none"}, system_prompt=SYSTEM_PROMPT)


@agent.tool_plain
def get_meetings(date: str) -> dict:
    """List the advisor's meetings on a date (YYYY-MM-DD)."""
    try:
        day = dt.date.fromisoformat(date)
    except ValueError:
        return {"error": "date must be YYYY-MM-DD"}
    taken = world.MEETINGS.get(day, ())
    return {"date": date, "meetings": [f"{h:02d}:00 to {h + 1:02d}:00" for h in taken]}


@agent.tool_plain
def get_time_off(month: str) -> dict:
    """List the advisor's approved time off in a month (YYYY-MM)."""
    periods = [
        {"from": a.isoformat(), "to": b.isoformat()}
        for a, b in world.TIME_OFF
        if a.strftime("%Y-%m") == month or b.strftime("%Y-%m") == month
    ]
    return {"month": month, "time_off": periods}
