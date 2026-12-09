"""The guard: code that reads a drafted reply before a buyer does.

The model writes the words. It does not get the last say on a time. A reply
leaves only when every time it writes in the booking format is one the calendar
returned in this same turn. Pure Python, tested offline.
"""

from __future__ import annotations

import datetime as dt

from . import slots


class Verdict:
    def __init__(self, ok: bool, problems: list[str]):
        self.ok = ok
        self.problems = problems

    def as_correction(self) -> str:
        return (
            "Your draft was not sent. "
            + " ".join(self.problems)
            + " Rewrite it using only times returned by find_free_slots in this conversation. "
            + slots.SLOT_FORMAT_HELP
        )


def check(reply: str, returned_this_turn: list[dt.datetime]) -> Verdict:
    """A draft passes when each time it writes was returned by the calendar this turn."""
    allowed = set(returned_this_turn)
    problems: list[str] = []
    for mention in slots.mentions(reply):
        if mention.when is None:
            problems.append(f'"{mention.text}" is not a real date.')
        elif not mention.weekday_is_right:
            problems.append(f'"{mention.text}" has the wrong weekday for that date.')
        elif mention.when not in allowed:
            problems.append(f'"{mention.text}" was not returned by the calendar.')
    return Verdict(not problems, problems)


def safe_reply(returned_this_turn: list[dt.datetime]) -> str:
    """What is sent when the model fails the guard twice: plain, and true."""
    if not returned_this_turn:
        return "Let me check the calendar and come back to you with times that work."
    first = ", ".join(slots.write(s) for s in sorted(set(returned_this_turn))[:3])
    return f"Here are the next times that are free: {first}. Which one suits you?"
