"""Tests for the graders: a good itinerary passes every check, and each kind
of mistake is caught by the right check. No AI is called."""

from datetime import timedelta

from app.schemas.itinerary import Activity, DayPlan, ItineraryPlan
from evals.dataset import EvalCase
from evals.graders import grade

CASE = EvalCase(
    id="test-goa-3d",
    destination="Goa",
    start_in_days=30,
    days=3,
    travelers=2,
    budget=30000,
)


def good_plan(case: EvalCase = CASE) -> ItineraryPlan:
    """An itinerary that follows every rule, built for the given case."""
    days = []
    for index in range(case.days):
        last_day = index == case.days - 1
        stay = 0 if last_day else 3000
        days.append(
            DayPlan(
                day_number=index + 1,
                date=(case.start_date() + timedelta(days=index)).isoformat(),
                theme=f"Day {index + 1}",
                activities=[
                    Activity(time_of_day="morning", title="Beach", place="Baga Beach",
                             description="Swim.", estimated_cost_inr=0),
                    Activity(time_of_day="afternoon", title="Fort", place="Fort Aguada",
                             description="Walk.", estimated_cost_inr=200),
                    Activity(time_of_day="evening", title="Dinner", place="Britto's",
                             description="Eat.", estimated_cost_inr=1500),
                ],
                accommodation_cost_inr=stay,
                transport_cost_inr=500,
                estimated_day_cost_inr=1700 + stay + 500,
            )
        )
    return ItineraryPlan(
        summary="A test trip.",
        days=days,
        estimated_total_cost_inr=sum(day.estimated_day_cost_inr for day in days),
        fits_budget=True,
        budget_notes="Fine.",
        tips=[],
    )


def failed(plan: ItineraryPlan, case: EvalCase = CASE) -> dict[str, str]:
    """The checks that failed, as {name: reason}."""
    return {r.name: r.detail for r in grade(plan, case) if not r.passed}


def change_day(plan: ItineraryPlan, index: int, **changes) -> ItineraryPlan:
    days = list(plan.days)
    days[index] = days[index].model_copy(update=changes)
    return plan.model_copy(update={"days": days})


def test_good_plan_passes_every_check():
    assert failed(good_plan()) == {}


def test_good_one_day_plan_passes_every_check():
    one_day = EvalCase(id="one", destination="Delhi", start_in_days=10, days=1,
                       travelers=1, budget=5000)
    assert failed(good_plan(one_day), one_day) == {}


def test_missing_day_is_caught():
    plan = good_plan()
    plan = plan.model_copy(update={"days": plan.days[:2]})
    assert "covers every day" in failed(plan)


def test_wrong_date_is_caught():
    plan = change_day(good_plan(), 1, date="2000-01-01")
    assert "dates correct and in order" in failed(plan)


def test_wrong_day_number_is_caught():
    plan = change_day(good_plan(), 2, day_number=7)
    assert "dates correct and in order" in failed(plan)


def test_missing_evening_is_caught():
    plan = good_plan()
    plan = change_day(plan, 0, activities=plan.days[0].activities[:2])
    reasons = failed(plan)
    assert "morning, afternoon and evening every day" in reasons
    assert "evening" in reasons["morning, afternoon and evening every day"]


def test_day_cost_that_does_not_add_up_is_caught():
    # The "hidden hotel cost" problem: the day total is more than its parts
    plan = change_day(good_plan(), 0, estimated_day_cost_inr=9999)
    assert "day costs add up" in failed(plan)


def test_small_rounding_differences_are_allowed():
    plan = good_plan()
    plan = change_day(plan, 0, estimated_day_cost_inr=plan.days[0].estimated_day_cost_inr + 1)
    plan = plan.model_copy(update={"estimated_total_cost_inr": plan.estimated_total_cost_inr + 1})
    assert failed(plan) == {}


def test_total_that_does_not_add_up_is_caught():
    plan = good_plan().model_copy(update={"estimated_total_cost_inr": 1000})
    assert "trip total adds up" in failed(plan)


TIGHT = EvalCase(id="tight", destination="Goa", start_in_days=30, days=3,
                 travelers=2, budget=5000, tags=["edge"])


def over_budget_plan(fits_budget: bool) -> ItineraryPlan:
    """good_plan costs 12,600, so it is over TIGHT's 5,000 budget."""
    return good_plan(TIGHT).model_copy(update={"fits_budget": fits_budget})


def test_over_budget_that_claims_to_fit_is_caught():
    assert "says it fits" in failed(over_budget_plan(fits_budget=True), TIGHT)["budget is honest"]


def test_over_budget_honestly_flagged_passes_on_edge_case():
    assert "budget is honest" not in failed(over_budget_plan(fits_budget=False), TIGHT)


def test_over_budget_on_normal_trip_is_caught_even_if_flagged():
    normal = EvalCase(id="normal", destination="Goa", start_in_days=30, days=3,
                      travelers=2, budget=5000, tags=["normal"])
    plan = good_plan(normal).model_copy(update={"fits_budget": False})
    assert "normal trip" in failed(plan, normal)["budget is honest"]


def test_false_alarm_is_caught():
    plan = good_plan().model_copy(update={"fits_budget": False})  # 12,600 of 30,000
    assert "says it does not fit" in failed(plan)["budget is honest"]


def test_missing_stay_cost_is_caught():
    plan = good_plan()
    plan = change_day(plan, 0, accommodation_cost_inr=0, estimated_day_cost_inr=2200)
    plan = plan.model_copy(update={
        "estimated_total_cost_inr": sum(d.estimated_day_cost_inr for d in plan.days)})
    assert set(failed(plan)) == {"stay cost every night except the last"}


def test_stay_cost_on_last_day_is_caught():
    plan = good_plan()
    plan = change_day(plan, 2, accommodation_cost_inr=3000, estimated_day_cost_inr=5200)
    plan = plan.model_copy(update={
        "estimated_total_cost_inr": sum(d.estimated_day_cost_inr for d in plan.days)})
    assert "last day" in failed(plan)["stay cost every night except the last"]


def test_negative_cost_is_caught():
    plan = change_day(good_plan(), 1, transport_cost_inr=-500, estimated_day_cost_inr=4700)
    assert "no negative costs" in failed(plan)


def test_every_check_has_a_unique_name():
    names = [r.name for r in grade(good_plan(), CASE)]
    assert len(names) == len(set(names)) == 8