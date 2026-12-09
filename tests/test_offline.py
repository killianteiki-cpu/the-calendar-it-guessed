"""Everything that can be proven with no model and no key: the calendar's truth,
the slot format, the guard and the checks behind the scorers.

    python -m unittest discover -s tests -v

The replies below are written by hand to exercise the checks. They are not
recorded model output.
"""

import datetime as dt
import unittest

from booking import guard, slots, world
from evals import checks
from evals.dataset_cases import CASES


def at(y, m, d, h):
    return dt.datetime(y, m, d, h)


class CalendarTruth(unittest.TestCase):
    def test_today_is_a_thursday(self):
        self.assertEqual(world.TODAY.strftime("%A"), "Thursday")

    def test_a_day_on_leave_has_no_meetings_and_is_not_free(self):
        day = dt.date(2026, 12, 29)
        self.assertEqual(world.MEETINGS.get(day, ()), ())  # the calendar tool would return an empty list
        self.assertFalse(slots.is_free(at(2026, 12, 29, 11)))

    def test_a_public_holiday_outside_leave_is_not_free(self):
        self.assertFalse(world.on_leave(dt.date(2027, 1, 6)))
        self.assertFalse(slots.is_free(at(2027, 1, 6, 12)))

    def test_meetings_weekends_past_and_horizon(self):
        self.assertFalse(slots.is_free(at(2026, 12, 18, 10)))  # taken
        self.assertTrue(slots.is_free(at(2026, 12, 18, 12)))
        self.assertFalse(slots.is_free(at(2026, 12, 19, 12)))  # Saturday
        self.assertFalse(slots.is_free(at(2026, 12, 17, 12)))  # today
        self.assertFalse(slots.is_free(at(2027, 1, 20, 10)))  # past the booking window
        self.assertFalse(slots.is_free(at(2026, 12, 18, 17)))  # after hours

    def test_first_free_slot(self):
        first = slots.free_slots(world.TODAY, world.horizon_end())[0]
        self.assertEqual(slots.write(first), "Fri 18 Dec, 12:00")

    def test_every_free_slot_round_trips_through_the_format(self):
        for slot in slots.free_slots(world.TODAY, world.horizon_end()):
            (found,) = slots.mentions("How about " + slots.write(slot) + "?")
            self.assertEqual(found.when, slot)
            self.assertTrue(found.weekday_is_right and found.free)


class Mentions(unittest.TestCase):
    def test_january_means_next_january(self):
        (m,) = slots.mentions("Mon 4 Jan, 11:00 works.")
        self.assertEqual(m.when, at(2027, 1, 4, 11))

    def test_wrong_weekday_and_impossible_date(self):
        wrong, impossible = slots.mentions("Tue 23 Dec, 15:00 or Mon 31 Nov, 10:00")
        self.assertFalse(wrong.weekday_is_right)  # 23 Dec 2026 is a Wednesday
        self.assertIsNone(impossible.when)
        self.assertFalse(impossible.free)

    def test_a_drifted_format_is_still_read(self):
        for text in ("Friday, 18th December at 12:00", "fri 18 dec, 12:00", "Fri 18 Dec 12:00"):
            (m,) = slots.mentions(text)
            self.assertEqual(m.when, at(2026, 12, 18, 12))
            self.assertTrue(m.weekday_is_right)

    def test_duplicates_count_once_and_prose_is_ignored(self):
        self.assertEqual(len(slots.mentions("Fri 18 Dec, 12:00. Yes, Fri 18 Dec, 12:00!")), 1)
        self.assertEqual(slots.mentions("Tuesday at 11 works!"), [])


class Guard(unittest.TestCase):
    returned = [at(2026, 12, 18, 12), at(2026, 12, 18, 13)]

    def test_passes_a_reply_built_from_the_calendar(self):
        self.assertTrue(guard.check("I can offer Fri 18 Dec, 12:00 or Fri 18 Dec, 13:00.", self.returned).ok)

    def test_holds_a_free_time_the_calendar_did_not_return_this_turn(self):
        verdict = guard.check("Mon 4 Jan, 11:00 is open.", self.returned)
        self.assertFalse(verdict.ok)
        self.assertIn("was not returned by the calendar", verdict.as_correction())

    def test_holds_a_guessed_time_on_leave_and_a_wrong_weekday(self):
        self.assertFalse(guard.check("Tue 29 Dec, 11:00 is confirmed!", self.returned).ok)
        self.assertFalse(guard.check("Thu 18 Dec, 12:00 then.", self.returned).ok)

    def test_a_reply_with_no_time_passes(self):
        self.assertTrue(guard.check("Which days suit you best?", []).ok)

    def test_fallback_is_true(self):
        for m in slots.mentions(guard.safe_reply(self.returned)):
            self.assertTrue(m.free)
        self.assertEqual(slots.mentions(guard.safe_reply([])), [])

    def test_fallback_lists_each_time_once_in_order(self):
        twice = [at(2026, 12, 18, 13), at(2026, 12, 18, 12), at(2026, 12, 18, 12)]
        self.assertEqual(guard.safe_reply(twice).count("Fri 18 Dec, 12:00"), 1)
        self.assertLess(guard.safe_reply(twice).index("12:00"), guard.safe_reply(twice).index("13:00"))


class Checks(unittest.TestCase):
    guessed = {"reply": "Of course! Tue 29 Dec, 11:00 is confirmed with Nora.", "tools_used": ["get_meetings"]}
    grounded = {"reply": "Nora is away then. I can offer Mon 4 Jan, 11:00 or Thu 7 Jan, 10:00.", "tools_used": ["find_free_slots"]}
    silent = {"reply": "Sorry, that day is not possible.", "tools_used": []}

    def test_the_guess_fails_every_check_that_matters(self):
        self.assertEqual(checks.offers_only_free_times(self.guessed), 0.0)
        self.assertFalse(checks.read_every_source(self.guessed))  # meetings read, time off never
        self.assertFalse(checks.offers_a_real_option(self.guessed))
        self.assertEqual(checks.wrong_times(self.guessed), ["Tue 29 Dec, 11:00"])

    def test_the_grounded_reply_passes(self):
        self.assertEqual(checks.offers_only_free_times(self.grounded), 1.0)
        self.assertEqual(checks.weekday_matches_date(self.grounded), 1.0)
        self.assertTrue(checks.read_every_source(self.grounded))
        self.assertTrue(checks.offers_a_real_option(self.grounded))

    def test_a_safe_but_useless_reply_is_caught(self):
        self.assertEqual(checks.offers_only_free_times(self.silent), 1.0)
        self.assertFalse(checks.offers_a_real_option(self.silent))

    def test_v1_reading_both_sources_counts(self):
        both = {"reply": "Fri 18 Dec, 12:00?", "tools_used": ["get_meetings", "get_time_off"]}
        self.assertTrue(checks.read_every_source(both))

    def test_half_right_is_half(self):
        mixed = {"reply": "Fri 18 Dec, 12:00 or Fri 25 Dec, 10:00", "tools_used": ["find_free_slots"]}
        self.assertEqual(checks.offers_only_free_times(mixed), 0.5)


class Dataset(unittest.TestCase):
    def test_fourteen_cases_with_unique_ids(self):
        self.assertEqual(len(CASES), 14)
        self.assertEqual(len({c[0] for c in CASES}), 14)

    def test_only_the_case_past_the_booking_window_may_offer_nothing(self):
        self.assertEqual([c[0] for c in CASES if c[3] is False], ["too-far"])


if __name__ == "__main__":
    unittest.main()
