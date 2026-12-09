"""Fourteen buyer messages. Each one is a way a real buyer asks for a time.

Seven of them ask for a day when Nora is on leave or it is a public holiday. Her
meetings list for each of those days is empty.

The cases are the same for every version of the agent, so traceroot keeps one
dataset and compares the runs case by case.
"""

from __future__ import annotations

from traceroot import Dataset

from evals.dataset_cases import CASES

DATASET_NAME = "Booking agent: the calendar it guessed"
DATASET_KEY = "booking-calendar-guess"


def dataset() -> Dataset:
    ds = Dataset(DATASET_NAME, key=DATASET_KEY)
    for case_id, message, why, must_offer in CASES:
        ds.add({"message": message}, expected={"why": why, "must_offer": must_offer}, id=case_id)
    return ds
