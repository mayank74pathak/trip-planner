"""Unit tests: the date rules on their own, without the API or a database."""

from datetime import date, timedelta

import pytest

from app.schemas.trip import MAX_TRIP_DAYS, check_date_range, check_not_in_past


def test_valid_range_passes():
    check_date_range(date(2026, 12, 10), date(2026, 12, 13))  # no error


def test_same_day_passes():
    check_date_range(date(2026, 12, 10), date(2026, 12, 10))


def test_exactly_max_days_passes():
    check_date_range(date(2026, 12, 1), date(2026, 12, MAX_TRIP_DAYS))


def test_one_day_over_max_fails():
    with pytest.raises(ValueError, match="at most"):
        check_date_range(date(2026, 12, 1), date(2026, 12, MAX_TRIP_DAYS + 1))


def test_end_before_start_fails():
    with pytest.raises(ValueError, match="on or after"):
        check_date_range(date(2026, 12, 10), date(2026, 12, 9))


def test_missing_date_is_skipped():
    check_date_range(None, date(2026, 12, 10))
    check_date_range(date(2026, 12, 10), None)


def test_today_is_not_in_the_past():
    check_not_in_past(date.today())


def test_yesterday_is_in_the_past():
    with pytest.raises(ValueError, match="past"):
        check_not_in_past(date.today() - timedelta(days=1))
