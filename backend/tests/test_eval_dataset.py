"""Check the eval dataset itself, so a typo never breaks an eval run halfway through."""

from collections import Counter

import pytest

from app.schemas.trip import TripCreate
from evals.dataset import load_cases

CASES = load_cases()


def test_dataset_has_enough_cases():
    assert len(CASES) >= 30


def test_case_ids_are_unique():
    duplicates = [i for i, n in Counter(case.id for case in CASES).items() if n > 1]
    assert duplicates == []


def test_dataset_has_normal_and_edge_cases():
    tags = Counter(tag for case in CASES for tag in case.tags)
    assert tags["normal"] >= 15
    assert tags["edge"] >= 8
def test_dataset_has_international_trips():
    international = load_cases(tag="international")
    assert len(international) >= 5
    assert any("edge" in case.tags for case in international)

@pytest.mark.parametrize("case", CASES, ids=[case.id for case in CASES])
def test_every_case_is_a_valid_trip(case):
    # The same validation the API uses: if this passes, the app would accept the trip.
    TripCreate(
        destination=case.destination,
        start_date=case.start_date(),
        end_date=case.end_date(),
        travelers=case.travelers,
        budget=case.budget,
    )


def test_filter_by_tag():
    one_day_trips = load_cases(tag="one-day")
    assert one_day_trips
    assert all(case.days == 1 for case in one_day_trips)