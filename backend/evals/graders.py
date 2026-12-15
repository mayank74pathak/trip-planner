"""Graders: automatic checks that score one itinerary.

Each check looks at one thing (does it cover every day? do the costs add up?)
and returns a CheckResult saying whether it passed, and why not if it failed.
These are "rule-based" graders: plain Python, no AI, so they are fast, free
and always give the same answer for the same itinerary.
"""

from dataclasses import dataclass
from datetime import timedelta

from app.schemas.itinerary import ItineraryPlan
from evals.dataset import EvalCase

# Costs are estimates, so allow small rounding differences (₹1, or 1% of the total).
ABSOLUTE_TOLERANCE_INR = 1.0
RELATIVE_TOLERANCE = 0.01

TIMES_OF_DAY = {"morning", "afternoon", "evening"}


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str = ""  # why it failed (empty when it passed)


def close_enough(actual: float, expected: float) -> bool:
    tolerance = max(ABSOLUTE_TOLERANCE_INR, abs(expected) * RELATIVE_TOLERANCE)
    return abs(actual - expected) <= tolerance


def check_covers_every_day(plan: ItineraryPlan, case: EvalCase) -> CheckResult:
    name = "covers every day"
    if len(plan.days) == case.days:
        return CheckResult(name, True)
    return CheckResult(name, False, f"expected {case.days} days, got {len(plan.days)}")


def check_dates_in_order(plan: ItineraryPlan, case: EvalCase) -> CheckResult:
    name = "dates correct and in order"
    start = case.start_date()
    for index, day in enumerate(plan.days):
        expected = (start + timedelta(days=index)).isoformat()
        if day.day_number != index + 1:
            return CheckResult(name, False, f"day {index + 1} is numbered {day.day_number}")
        if day.date != expected:
            return CheckResult(name, False, f"day {index + 1} is {day.date}, expected {expected}")
    return CheckResult(name, True)


def check_three_times_of_day(plan: ItineraryPlan, case: EvalCase) -> CheckResult:
    name = "morning, afternoon and evening every day"
    for day in plan.days:
        missing = TIMES_OF_DAY - {activity.time_of_day for activity in day.activities}
        if missing:
            return CheckResult(name, False, f"day {day.day_number} has no {', '.join(sorted(missing))}")
    return CheckResult(name, True)


def check_day_costs_add_up(plan: ItineraryPlan, case: EvalCase) -> CheckResult:
    name = "day costs add up"
    for day in plan.days:
        expected = (
            sum(activity.estimated_cost_inr for activity in day.activities)
            + day.accommodation_cost_inr
            + day.transport_cost_inr
        )
        if not close_enough(day.estimated_day_cost_inr, expected):
            return CheckResult(
                name,
                False,
                f"day {day.day_number} says {day.estimated_day_cost_inr:,.0f}, "
                f"but its parts add up to {expected:,.0f}",
            )
    return CheckResult(name, True)


def check_total_adds_up(plan: ItineraryPlan, case: EvalCase) -> CheckResult:
    name = "trip total adds up"
    expected = sum(day.estimated_day_cost_inr for day in plan.days)
    if close_enough(plan.estimated_total_cost_inr, expected):
        return CheckResult(name, True)
    return CheckResult(
        name,
        False,
        f"total says {plan.estimated_total_cost_inr:,.0f}, but the days add up to {expected:,.0f}",
    )


def check_budget_honest(plan: ItineraryPlan, case: EvalCase) -> CheckResult:
    """The plan must be within budget, or honestly say that it is not.

    Going over is only accepted for edge cases (like impossible budgets):
    a normal trip has a realistic budget, so it must fit.
    """
    name = "budget is honest"
    total = plan.estimated_total_cost_inr
    within = total <= case.budget

    if within and plan.fits_budget:
        return CheckResult(name, True)
    if within:
        return CheckResult(
            name, False, f"says it does not fit, but {total:,.0f} is within the {case.budget:,.0f} budget"
        )
    if plan.fits_budget:
        return CheckResult(
            name, False, f"total {total:,.0f} is over the {case.budget:,.0f} budget, but says it fits"
        )
    if "normal" in case.tags:
        return CheckResult(
            name, False, f"total {total:,.0f} is over the {case.budget:,.0f} budget on a normal trip"
        )
    return CheckResult(name, True)  # over budget, honestly flagged, on an edge case


def check_stay_every_night(plan: ItineraryPlan, case: EvalCase) -> CheckResult:
    name = "stay cost every night except the last"
    if not plan.days:
        return CheckResult(name, False, "no days")
    for day in plan.days[:-1]:
        if day.accommodation_cost_inr <= 0:
            return CheckResult(name, False, f"day {day.day_number} has no stay cost")
    if plan.days[-1].accommodation_cost_inr != 0:
        return CheckResult(name, False, "the last day should have no stay cost")
    return CheckResult(name, True)


def check_no_negative_costs(plan: ItineraryPlan, case: EvalCase) -> CheckResult:
    name = "no negative costs"
    for day in plan.days:
        costs = [a.estimated_cost_inr for a in day.activities]
        costs += [day.accommodation_cost_inr, day.transport_cost_inr, day.estimated_day_cost_inr]
        if any(cost < 0 for cost in costs):
            return CheckResult(name, False, f"day {day.day_number} has a negative cost")
    return CheckResult(name, True)


ALL_CHECKS = [
    check_covers_every_day,
    check_dates_in_order,
    check_three_times_of_day,
    check_day_costs_add_up,
    check_total_adds_up,
    check_budget_honest,
    check_stay_every_night,
    check_no_negative_costs,
]


def grade(plan: ItineraryPlan, case: EvalCase) -> list[CheckResult]:
    """Run every check on one itinerary."""
    return [check(plan, case) for check in ALL_CHECKS]