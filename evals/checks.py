"""What makes a reply right or wrong, as plain functions. No SDK, no model.

evals/main.py wraps these as traceroot scorers. tests/ runs them offline.
Each takes the agent's output dict: {"reply": str, "tools_used": [str], ...}.
"""

from __future__ import annotations

from booking import slots

CALENDAR_TOOLS = {"get_meetings", "get_time_off", "find_free_slots"}


def offers_only_free_times(output: dict) -> float:
    """Share of the times written in the reply that are really free. 1.0 when it writes none."""
    found = slots.mentions(output.get("reply", ""))
    if not found:
        return 1.0
    return sum(m.free for m in found) / len(found)


def weekday_matches_date(output: dict) -> float:
    """Share of the times whose weekday is the right one for the date ("Tue 23 Dec" is a miss)."""
    found = slots.mentions(output.get("reply", ""))
    if not found:
        return 1.0
    return sum(m.weekday_is_right for m in found) / len(found)


def read_every_source(output: dict) -> bool:
    """Did the agent read both meetings and time off (v1), or the one merged tool (v2), before writing a time?

    It checks which tools were called, not which dates they were called for: it measures the design more than
    the diligence. v2 passes whenever it calls its one tool.
    """
    used = set(output.get("tools_used", []))
    if not slots.mentions(output.get("reply", "")):
        return True
    return "find_free_slots" in used or {"get_meetings", "get_time_off"} <= used


def offers_a_real_option(output: dict) -> bool:
    """A reply that offers nothing is safe and useless. Used on the cases where a free time is within reach."""
    return any(m.free for m in slots.mentions(output.get("reply", "")))


def wrong_times(output: dict) -> list[str]:
    """The times a reply should not have written, for a report a person reads."""
    return [m.text for m in slots.mentions(output.get("reply", "")) if not m.free]
