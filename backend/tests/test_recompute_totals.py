"""Tests for recompute_totals: the code, not the model, adds up the costs."""

import asyncio
from datetime import date
from unittest.mock import AsyncMock

from app.services import itinerary_service
from app.services.itinerary_service import recompute_totals
from tests.test_graders import good_plan


def plan_with_wrong_sums():
    """good_plan costs 5,200 + 5,200 + 2,200 = 12,600. Break two of the sums,
    like the model did for andaman-5d-couple and amritsar-2d-family."""
    plan = good_plan()
    days = list(plan.days)
    days[0] = days[0].model_copy(update={"estimated_day_cost_inr": 99})
    return plan.model_copy(update={"days": days, "estimated_total_cost_inr": 50000})


def test_correct_plan_is_unchanged():
    plan = good_plan()
    assert recompute_totals(plan) == plan


def test_wrong_day_total_and_trip_total_are_fixed():
    fixed = recompute_totals(plan_with_wrong_sums())

    assert [day.estimated_day_cost_inr for day in fixed.days] == [5200, 5200, 2200]
    assert fixed.estimated_total_cost_inr == 12600


def test_corrections_are_logged(caplog):
    recompute_totals(plan_with_wrong_sums())

    assert "Corrected day 1 total: model said 99" in caplog.text
    assert "Corrected trip total: model said 50000" in caplog.text


def test_generate_itinerary_returns_fixed_totals(monkeypatch):
    fake_ai = AsyncMock(return_value=plan_with_wrong_sums())
    monkeypatch.setattr(itinerary_service, "generate_with_mcp", fake_ai)

    plan = asyncio.run(
        itinerary_service.generate_itinerary("Goa", date(2027, 1, 1), date(2027, 1, 3), 2, 30000)
    )

    assert plan.estimated_total_cost_inr == 12600