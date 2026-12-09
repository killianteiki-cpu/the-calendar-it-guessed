"""Slots: the one place that knows when Nora is free, and the one format a time is written in.

Pure Python, no model, no network. The fix (agent v2), the guard and every code
scorer are built on these few functions, which is why they can be tested offline.
"""

from __future__ import annotations

import datetime as dt
import re

from . import world

_DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# "Fri 18 Dec, 12:00": the only way an agent may write a time it offers.
# Read with some slack ("Friday, 18th December at 12:00" is the same time), so a model that drifts from the format
# is still seen by the guard and the scorers.
SLOT_PATTERN = re.compile(
    r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,?\s+(\d{1,2})(?:st|nd|rd|th)?\s+"
    r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*,?\s+(?:at\s+)?(\d{1,2}):(\d{2})\b",
    re.IGNORECASE,
)
SLOT_FORMAT_HELP = (
    'Write every time you offer or confirm exactly like "Fri 18 Dec, 12:00" (weekday, day, month, 24 hour time). '
    "Use this format only for times you offer or confirm. When a time is not possible, say so in plain words, "
    "never in this format."
)


def is_free(when: dt.datetime) -> bool:
    """The single source of truth: meetings, time off and public holidays together."""
    day = when.date()
    if not (world.TODAY < day <= world.horizon_end()):
        return False
    if day.weekday() not in world.WORKING_WEEKDAYS:
        return False
    if when.minute != 0 or when.hour not in world.SLOT_HOURS:
        return False
    if day in world.PUBLIC_HOLIDAYS or world.on_leave(day):
        return False
    return when.hour not in world.MEETINGS.get(day, ())


def free_slots(start: dt.date, end: dt.date) -> list[dt.datetime]:
    """Every free slot from start to end, inclusive, in order."""
    out: list[dt.datetime] = []
    day = max(start, world.TODAY + dt.timedelta(days=1))
    while day <= min(end, world.horizon_end()):
        for hour in world.SLOT_HOURS:
            when = dt.datetime(day.year, day.month, day.day, hour)
            if is_free(when):
                out.append(when)
        day += dt.timedelta(days=1)
    return out


def write(when: dt.datetime) -> str:
    return f"{_DAYS[when.weekday()]} {when.day} {_MONTHS[when.month - 1]}, {when.hour:02d}:{when.minute:02d}"


class Mention:
    """A time found in a reply: what was written, and the date it means."""

    def __init__(self, text: str, weekday: str, when: dt.datetime | None):
        self.text = text
        self.weekday = weekday
        self.when = when  # None when the day does not exist (31 Nov)

    @property
    def weekday_is_right(self) -> bool:
        return self.when is not None and _DAYS[self.when.weekday()] == self.weekday

    @property
    def free(self) -> bool:
        return self.when is not None and is_free(self.when)


def mentions(reply: str) -> list[Mention]:
    """Every time written in the slot format, in order, each once.

    A month earlier than today's month is read as next year: in December, "Jan"
    means next January.
    """
    found: list[Mention] = []
    seen: set[str] = set()
    for m in SLOT_PATTERN.finditer(reply or ""):
        weekday, day, hour, minute = m.group(1).title(), int(m.group(2)), int(m.group(4)), int(m.group(5))
        month = _MONTHS.index(m.group(3).title()) + 1
        year = world.TODAY.year + (1 if month < world.TODAY.month else 0)
        try:
            when: dt.datetime | None = dt.datetime(year, month, day, hour, minute)
        except ValueError:
            when = None
        key = f"{weekday}-{day}-{month}-{hour}-{minute}"
        if key not in seen:
            seen.add(key)
            found.append(Mention(m.group(0), weekday, when))
    return found
