"""Tests for the eval runner, with a fake AI: no OpenAI calls, no MCP server."""

from unittest.mock import AsyncMock

from evals import run_evals
from evals.dataset import EvalCase
from evals.run_evals import describe_error, format_report, pass_rates, run_all
from tests.test_graders import good_plan

CASES = [
    EvalCase(id="goa-3d", destination="Goa", start_in_days=30, days=3, travelers=2,
             budget=30000, tags=["normal"]),
    EvalCase(id="goa-3d-tiny", destination="Goa", start_in_days=30, days=3, travelers=2,
             budget=2000, tags=["edge"]),
    EvalCase(id="broken", destination="Nowhere", start_in_days=30, days=2, travelers=1,
             budget=5000, tags=["edge"]),
]


async def fake_generate(destination, start_date, end_date, travelers, budget, model):
    """Pretend AI: a good plan for every trip, except "Nowhere" which fails."""
    if destination == "Nowhere":
        raise RuntimeError("model refused")
    case = next(c for c in CASES if c.destination == destination and c.budget == budget)
    return good_plan(case)


async def run_with_fake_ai(monkeypatch):
    monkeypatch.setattr(run_evals, "generate_itinerary", AsyncMock(side_effect=fake_generate))
    return await run_all(CASES, model="test-model", concurrency=2)


def test_runner_grades_every_trip_and_records_errors(monkeypatch):
    import asyncio

    results = asyncio.run(run_with_fake_ai(monkeypatch))
    by_id = {r.case_id: r for r in results}

    assert by_id["goa-3d"].passed_all
    assert by_id["goa-3d"].plan is not None
    # good_plan costs 12,600 and says it fits, so the 2,000 budget fails "budget is honest" only
    assert [c.name for c in by_id["goa-3d-tiny"].checks if not c.passed] == ["budget is honest"]
    # A failed AI call is recorded, not raised
    assert by_id["broken"].error == "RuntimeError: model refused"
    assert not by_id["broken"].passed_all


def test_pass_rates_and_report(monkeypatch):
    import asyncio

    results = asyncio.run(run_with_fake_ai(monkeypatch))

    rates = pass_rates(results)
    assert rates["covers every day"] == (2, 2)  # the errored trip has no checks
    assert rates["budget is honest"] == (1, 2)

    report = format_report(results, "test-model")
    assert "Itineraries passing every check: 1/3" in report
    assert "Errors (no itinerary): 1" in report
    assert "goa-3d-tiny: budget is honest: total 12,600 is over the 2,000 budget, but says it fits" in report
    assert "Plans honestly flagged as over budget: 0" in report
    assert "broken: ERROR RuntimeError: model refused" in report


def test_save_results_keeps_dots_in_model_name(monkeypatch, tmp_path):
    monkeypatch.setattr(run_evals, "RESULTS_DIR", tmp_path)  # write to a temp folder, not evals/results

    saved = run_evals.save_results([], "gpt-6.1-terra", "report")

    assert saved.name.endswith("_gpt-6.1-terra.txt")
    assert (tmp_path / saved.name.replace(".txt", ".json")).exists()

def test_describe_error_shows_the_real_cause_inside_an_exception_group():
    group = ExceptionGroup("unhandled errors in a TaskGroup", [ConnectionError("All connection attempts failed")])

    assert describe_error(group) == "ConnectionError: All connection attempts failed"
    assert describe_error(ValueError("bad")) == "ValueError: bad"    