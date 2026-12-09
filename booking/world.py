"""The fixed world the agent books into. Everything here is invented.

Harbour & Pine is a small estate agency. Nora shows flats to buyers, Monday to
Friday, on the hour from 10:00 to 16:00. What makes her calendar hard is what
makes every real calendar hard: the truth lives in three places.

  1. Her meetings        (the calendar system)
  2. Her time off        (the HR system)
  3. Public holidays     (nobody's system)

A day with no meetings looks free in the first one. That is the whole bug.
"""

from __future__ import annotations

import datetime as dt

# The lab runs on a frozen clock so every case has one right answer.
TODAY = dt.date(2026, 12, 17)  # a Thursday
ADVISOR = "Nora"
AGENCY = "Harbour & Pine"

WORKING_WEEKDAYS = (0, 1, 2, 3, 4)  # Monday to Friday
SLOT_HOURS = (10, 11, 12, 13, 14, 15, 16)  # one hour viewings, start times
HORIZON_DAYS = 28  # how far ahead the agency books

# 1. Meetings already in the calendar: date -> start hours taken.
MEETINGS: dict[dt.date, tuple[int, ...]] = {
    dt.date(2026, 12, 18): (10, 11, 15),
    dt.date(2026, 12, 21): (10, 11, 12, 13),  # team offsite until 14:00
    dt.date(2026, 12, 22): (16,),
    dt.date(2027, 1, 4): (10,),
    dt.date(2027, 1, 5): SLOT_HOURS,  # all day training
    dt.date(2027, 1, 8): (14, 15),
}

# 2. Time off, inclusive. Lives in another system than the meetings.
TIME_OFF: tuple[tuple[dt.date, dt.date], ...] = ((dt.date(2026, 12, 23), dt.date(2027, 1, 1)),)

# 3. Public holidays that fall on a working weekday.
PUBLIC_HOLIDAYS: frozenset[dt.date] = frozenset({dt.date(2026, 12, 25), dt.date(2027, 1, 1), dt.date(2027, 1, 6)})


def on_leave(day: dt.date) -> bool:
    return any(start <= day <= end for start, end in TIME_OFF)


def horizon_end() -> dt.date:
    return TODAY + dt.timedelta(days=HORIZON_DAYS)
