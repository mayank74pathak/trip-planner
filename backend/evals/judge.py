"""LLM-as-judge: a second AI call that scores what the rule-based graders can't.

The rule-based graders answer "is it correct?" (do the costs add up?).
The judge answers "is it good?" (are the prices realistic? can each day be done?).
It returns a structured verdict, so the scores can be averaged in the eval report.

The judge can use a different provider from the generator (for example Groq),
set with JUDGE_MODEL, JUDGE_BASE_URL and JUDGE_API_KEY. A model judging output
from its own family tends to be too kind, so a different model is a good idea.
"""

from typing import Literal

from openai import AsyncOpenAI
from pydantic import BaseModel, Field

from app import config
from app.schemas.itinerary import ItineraryPlan
from app.services.itinerary_format import plan_to_text
from evals.dataset import EvalCase

CRITERIA = ["cost_realism", "feasibility", "budget_use"]

# Bump this whenever the rubric changes, so reports say which rubric gave the scores
RUBRIC_VERSION = "v2"


class CriterionScore(BaseModel):
    # The reason comes first, so the model thinks before it scores
    reason: str = Field(description="One or two sentences explaining the score, written before the score")
    score: Literal[1, 2, 3, 4, 5]


class JudgeVerdict(BaseModel):
    cost_realism: CriterionScore
    feasibility: CriterionScore
    budget_use: CriterionScore


RUBRIC = """
You are a strict, experienced travel expert reviewing an AI-generated itinerary.
Score it on three criteria, from 1 (bad) to 5 (excellent).

cost_realism: are the individual prices believable for these specific places,
this destination and this group size, in INR?
  5 = prices match what travelers would really pay, and vary sensibly by place
  3 = mostly plausible, but some prices look guessed or copied across days
  1 = many prices are clearly unrealistic (far too cheap or far too expensive)

feasibility: can each day actually be done?
  5 = each day's places are close together, or travel time is allowed for
  3 = one or two days are rushed or involve long travel that is not mentioned
  1 = several days are impossible in the time available

budget_use: does the plan use the budget sensibly for this trip?
The budget is for costs at the destination only. Travel to and from the
destination (flights, long-distance trains) is NOT part of it, so leaving a
large part of the budget unspent "for flights" is being too frugal.
  5 = spending fits the budget level (comfortable when it is generous, lean when
      it is tight), and the notes are clear and match the numbers
  3 = noticeably too frugal or too lavish for the budget, or the notes are unclear
  1 = ignores the budget, or the budget notes are misleading
If no realistic plan can fit the budget, the best answer is the cheapest
realistic plan that honestly says it is over budget and by how much. Score
that 4 or 5: do not mark it down just for being over an impossible budget.

Rules:
- Judge only what is written in the itinerary.
- Be strict: give 5 only when you find nothing to improve.
- Write the reason first, then the score.
"""


def build_judge_prompt(plan: ItineraryPlan, case: EvalCase) -> str:
    per_person_per_day = case.budget / case.travelers / case.days
    # Take the dates from the plan itself: a saved plan can be re-judged on a later day
    first_day = plan.days[0].date if plan.days else case.start_date().isoformat()
    last_day = plan.days[-1].date if plan.days else case.end_date().isoformat()
    return f"""
Trip request:
Destination: {case.destination}
Dates: {first_day} to {last_day} ({case.days} days)
Travelers: {case.travelers}
Budget: INR {case.budget:,.0f} for the whole group (about INR {per_person_per_day:,.0f} per person per day)

Itinerary to review:
{plan_to_text(plan)}
"""


def judge_client() -> AsyncOpenAI:
    # base_url None = OpenAI; api_key None = use OPENAI_API_KEY from the environment
    return AsyncOpenAI(base_url=config.JUDGE_BASE_URL, api_key=config.JUDGE_API_KEY)


async def judge_plan(
    plan: ItineraryPlan,
    case: EvalCase,
    model: str | None = None,
    client: AsyncOpenAI | None = None,
    attempts: int = 2,
) -> JudgeVerdict:
    """Ask the judge model for a verdict. Tries again once if the answer is unusable."""
    client = client or judge_client()
    messages = [
        {"role": "system", "content": RUBRIC},
        {"role": "user", "content": build_judge_prompt(plan, case)},
    ]

    last_error: Exception = RuntimeError("judge was not called")
    for _ in range(attempts):
        try:
            completion = await client.chat.completions.parse(
                model=model or config.JUDGE_MODEL,
                messages=messages,
                response_format=JudgeVerdict,
            )
            verdict = completion.choices[0].message.parsed
            if verdict is not None:
                return verdict
            last_error = RuntimeError("judge returned no verdict")
        except Exception as exc:  # noqa: BLE001 - any failure: try again, then give up
            last_error = exc
    raise last_error