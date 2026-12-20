"""Tests for the LLM judge, with a fake judge model: no real AI calls."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from openai.lib._pydantic import to_strict_json_schema

from evals import run_evals
from evals.dataset import EvalCase
from evals.judge import RUBRIC, JudgeVerdict, build_judge_prompt, judge_plan
from evals.run_evals import format_report, run_all
from tests.test_graders import CASE, good_plan
from tests.test_run_evals import CASES, fake_generate

VERDICT = JudgeVerdict.model_validate({
    "cost_realism": {"reason": "Every dinner costs the same 1,500.", "score": 3},
    "feasibility": {"reason": "Each day stays in one area.", "score": 5},
    "budget_use": {"reason": "Comfortable, and the notes are clear.", "score": 4},
})


def fake_judge_client(*answers):
    """A stand-in for AsyncOpenAI: each call returns (or raises) the next answer."""
    responses = [
        answer if isinstance(answer, Exception)
        else SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(parsed=answer))])
        for answer in answers
    ]
    parse = AsyncMock(side_effect=responses)
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse)))


def test_verdict_schema_is_accepted_by_openai_strict_mode():
    schema = to_strict_json_schema(JudgeVerdict)
    assert set(schema["required"]) == {"cost_realism", "feasibility", "budget_use"}


def test_judge_prompt_has_the_trip_and_the_itinerary():
    prompt = build_judge_prompt(good_plan(), CASE)

    assert "Destination: Goa" in prompt
    assert "INR 30,000" in prompt
    assert "Baga Beach" in prompt  # the itinerary text itself
    assert "Stay: INR 3,000" in prompt


def test_judge_prompt_uses_the_dates_in_the_plan():
    # A saved plan re-judged on a later day: the dates must still match the plan
    later = EvalCase(id="later", destination="Goa", start_in_days=99, days=3, travelers=2, budget=30000)
    plan = good_plan()

    prompt = build_judge_prompt(plan, later)

    assert f"Dates: {plan.days[0].date} to {plan.days[-1].date}" in prompt


def test_rubric_treats_flights_and_impossible_budgets_clearly():
    assert "budget is for costs at the destination only" in RUBRIC
    assert "do not mark it down just for being over an impossible budget" in RUBRIC


def test_judge_returns_the_verdict():
    client = fake_judge_client(VERDICT)

    verdict = asyncio.run(judge_plan(good_plan(), CASE, model="judge-model", client=client))

    assert verdict.cost_realism.score == 3
    assert client.chat.completions.parse.call_args.kwargs["model"] == "judge-model"


def test_judge_tries_again_once_after_a_bad_answer():
    client = fake_judge_client(ValueError("invalid JSON"), VERDICT)

    verdict = asyncio.run(judge_plan(good_plan(), CASE, model="judge-model", client=client))

    assert verdict == VERDICT
    assert client.chat.completions.parse.call_count == 2


def test_judge_gives_up_after_two_bad_answers():
    client = fake_judge_client(ValueError("invalid JSON"), None)

    with pytest.raises(RuntimeError, match="no verdict"):
        asyncio.run(judge_plan(good_plan(), CASE, model="judge-model", client=client))


def test_report_includes_judge_scores(monkeypatch):
    monkeypatch.setattr(run_evals, "generate_itinerary", AsyncMock(side_effect=fake_generate))
    monkeypatch.setattr(run_evals, "judge_plan", AsyncMock(return_value=VERDICT))

    results = asyncio.run(run_all(CASES, model="test-model", concurrency=2, judge_model="judge-model"))
    report = format_report(results, "test-model", "judge-model")

    assert results[0].judge["feasibility"]["score"] == 5
    assert "LLM judge (judge-model, rubric v2): 2 itineraries scored 1-5" in report  # errored trip not judged
    assert "cost_realism         3.0" in report
    assert "goa-3d: cost_realism 3/5: Every dinner costs the same 1,500." in report


def test_judge_failure_keeps_the_itinerary(monkeypatch):
    monkeypatch.setattr(run_evals, "generate_itinerary", AsyncMock(side_effect=fake_generate))
    monkeypatch.setattr(run_evals, "judge_plan", AsyncMock(side_effect=RuntimeError("rate limited")))

    results = asyncio.run(run_all(CASES[:1], model="test-model", concurrency=1, judge_model="judge-model"))

    assert results[0].plan is not None
    assert results[0].passed_all
    assert results[0].judge_error == "RuntimeError: rate limited"