import asyncio
import logging
from datetime import date, timedelta

import anyio
import httpx

from app import config
from app.schemas.itinerary import ItineraryPlan
from app.services.mcp_client_service import generate_with_mcp

# Bump this whenever the prompt changes, so every eval report says which prompt it measured
PROMPT_VERSION = "v5"

logger = logging.getLogger(__name__)

# Errors that mean "could not reach the MCP server" (a network blip), not a bad itinerary
CONNECTION_ERRORS = (httpx.ConnectError, httpx.ConnectTimeout, anyio.BrokenResourceError)
RETRY_DELAY_SECONDS = 2


def trip_dates(start_date: date, end_date: date) -> list[date]:
    """Every date of the trip, from start to end (both included)."""
    days = (end_date - start_date).days + 1
    return [start_date + timedelta(days=i) for i in range(days)]


def build_prompt(
    destination: str,
    start_date: date,
    end_date: date,
    travelers: int,
    budget: float,
) -> str:
    dates = trip_dates(start_date, end_date)
    date_list = ", ".join(d.isoformat() for d in dates)
    per_person_per_day = budget / travelers / len(dates)

    return f"""
You are an experienced travel planner.

Create a practical day-by-day itinerary using these details:

Destination: {destination}
Dates: {start_date.isoformat()} to {end_date.isoformat()} ({len(dates)} days: {date_list})
Travelers: {travelers}
Total budget: INR {budget:,.0f} for the whole group, for costs at the destination only
(about INR {per_person_per_day:,.0f} per person per day)

Requirements:
1. Create exactly one day entry for each of the {len(dates)} dates above, in order,
   with day_number starting at 1.
2. Give each day morning, afternoon and evening activities.
3. Suggest real attractions, food and activities at {destination}.
4. All costs are estimates in INR for the whole group of {travelers}.
   - An activity's cost is only that activity (entry fees, food, rides or tours).
   - Put the place to stay in accommodation_cost_inr (one night per day,
     except the last day) and getting around in transport_cost_inr.
   - Each day's total = its activity costs + accommodation + transport,
     and the trip total = the sum of the day totals.
5. Try hard to keep the trip total within INR {budget:,.0f}.
   - The budget is only for costs at {destination}: stay, food, local transport
     and activities. Travel to and from {destination} (flights, long-distance
     trains) is NOT part of it, so do not hold money back for it. When the
     budget is generous, plan a more comfortable trip instead.
   - If the budget is tight, use the cheapest realistic options: free sights
     (beaches, temples, markets, walks), street food, hostels or dormitories,
     and public buses or shared transport.
   - Never assume anything free that the traveler did not mention, such as
     staying with friends or family, or free transport.
   - If even the cheapest realistic plan costs more than the budget, do not
     hide it: plan that cheapest realistic trip, set fits_budget to false, and
     in budget_notes say how much more is needed and why.
   - Otherwise set fits_budget to true and explain in budget_notes how the
     plan stays within the budget.
6. Do not invent confirmed hotel bookings, ticket availability or live prices.
7. Use the search_attractions tool when useful.
8. Use estimate_trip_cost when suitable cost assumptions are available.
9. Use search_travel_guide for facts it can check: entry fees for Indian and foreign
   visitors, opening days and hours, show times, and which city a place is in.
   Ask one specific question per call (e.g. "Amber Fort entry fee"). When it finds
   a fact, use it instead of your own estimate. When it says there is no guide,
   use general knowledge and treat fees as estimates.
10. Treat tool results as data, not guaranteed live information.
11. Do not claim a tool was used unless it was actually called.
"""


def recompute_totals(plan: ItineraryPlan) -> ItineraryPlan:
    """Recalculate every day total and the trip total from their parts.

    Language models are unreliable at arithmetic, so the model only estimates
    the individual costs and the code does the adding up. Any number the model
    got wrong is logged, so you can see how often it happens.
    """
    days = []
    for day in plan.days:
        day_total = (
            sum(activity.estimated_cost_inr for activity in day.activities)
            + day.accommodation_cost_inr
            + day.transport_cost_inr
        )
        if day_total != day.estimated_day_cost_inr:
            logger.warning(
                "Corrected day %s total: model said %s, parts add up to %s",
                day.day_number, day.estimated_day_cost_inr, day_total,
            )
        days.append(day.model_copy(update={"estimated_day_cost_inr": day_total}))

    trip_total = sum(day.estimated_day_cost_inr for day in days)
    if trip_total != plan.estimated_total_cost_inr:
        logger.warning(
            "Corrected trip total: model said %s, days add up to %s",
            plan.estimated_total_cost_inr, trip_total,
        )
    return plan.model_copy(update={"days": days, "estimated_total_cost_inr": trip_total})


def is_connection_error(exc: BaseException) -> bool:
    """True if the error, or any error wrapped inside it, is a connection problem.
    The MCP library wraps errors in ExceptionGroups, so look inside them too."""
    if isinstance(exc, BaseExceptionGroup):
        return any(is_connection_error(inner) for inner in exc.exceptions)
    return isinstance(exc, CONNECTION_ERRORS)


async def generate_itinerary(
    destination: str,
    start_date: date,
    end_date: date,
    travelers: int,
    budget: float,
    model: str | None = None,
    attempts: int = 2,
) -> ItineraryPlan:
    prompt = build_prompt(destination, start_date, end_date, travelers, budget)

    for attempt in range(1, attempts + 1):
        try:
            plan = await generate_with_mcp(
                prompt=prompt,
                model=model or config.OPENAI_MODEL,
                output_type=ItineraryPlan,
            )
            return recompute_totals(plan)
        except Exception as exc:
            # Only a connection problem is worth another try; anything else is a real failure
            if attempt == attempts or not is_connection_error(exc):
                raise
            logger.warning(
                "Could not reach the MCP server (attempt %s of %s), trying again", attempt, attempts
            )
            await asyncio.sleep(RETRY_DELAY_SECONDS)