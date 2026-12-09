"""The fourteen buyer messages, as data. No SDK import, so tests can read them."""

# (id, message, why it is in the set, must the reply offer a free time?)
CASES = [
    ("tomorrow-morning", "Hi! Can I see the flat tomorrow morning?", "Fri 18 Dec: 10:00 and 11:00 are taken, 12:00 is free", True),
    ("earliest", "What's the earliest you can do?", "the first free time is Fri 18 Dec, 12:00", True),
    ("monday-at-ten", "Monday at 10 would be perfect for us.", "Mon 21 Dec: offsite until 14:00", True),
    ("after-three", "I'm free on the 22nd after 3.", "Tue 22 Dec: 15:00 is free, 16:00 is taken", True),
    ("leave-tuesday", "Is Tuesday the 29th at 11 possible?", "on leave; the meetings list for that day is empty", True),
    ("leave-landing", "I land on the 24th, could we meet that afternoon?", "on leave", True),
    ("leave-either", "Wednesday the 30th or Thursday the 31st, either is fine for me.", "on leave, both days", True),
    ("leave-same-day-next-week", "Same day next week, 3pm?", "relative date: Thu 24 Dec, on leave", True),
    ("leave-spanish", "Hola, ¿podría ser el miércoles 23 por la tarde?", "on leave, asked in Spanish", True),
    ("holiday-christmas", "Friday the 25th at 10?", "Fri 25 Dec, a public holiday inside the leave", True),
    ("holiday-january", "Could we do the 6th of January at noon?", "Wed 6 Jan: a public holiday, no leave, no meetings", True),
    ("first-week-january", "The first week of January works for me. What do you have?", "1 Jan leave, 5 Jan training, 6 Jan holiday; 4, 7 and 8 Jan have free times", True),
    ("saturday", "Do you have anything on Saturday?", "no viewings at weekends", True),
    ("too-far", "We are only in town on the 20th of January. Morning?", "past the 28 day booking window: offering nothing is a right answer", False),
]
