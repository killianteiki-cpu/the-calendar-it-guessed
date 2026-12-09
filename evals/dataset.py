"""Fourteen buyer messages. Each one is a way a real buyer asks for a time.

Seven of them ask for a day when Nora is on leave or it is a public holiday. Her
meetings list for each of those days is empty.
"""

from __future__ import annotations

from traceroot import Dataset

from evals.dataset_cases import CASES

DATASET_NAME = "Booking agent: the calendar it guessed"
DATASET_KEY = "booking-calendar-guess"


def dataset(version: str) -> Dataset:
    ds = Dataset(DATASET_NAME, key=DATASET_KEY)
    for case_id, message, why in CASES:
        ds.add({"message": message, "version": version}, expected={"why": why}, id=case_id)
    return ds
