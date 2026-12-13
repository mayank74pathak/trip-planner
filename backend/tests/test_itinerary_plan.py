"""Unit tests for the structured itinerary: the prompt, dates and text formatting."""

from datetime import date

from openai.lib._pydantic import to_strict_json_schema

from app.schemas.itinerary import ItineraryPlan
from app.services.itinerary_format import plan_to_text
from app.services.itinerary_service import build_prompt, trip_dates
from tests.test_itinerary import FAKE_PLAN


def test_trip_dates_includes_first_and_last_day():
    dates = trip_dates(date(2027, 1, 1), date(2027, 1, 3))

    assert dates == [date(2027, 1, 1), date(2027, 1, 2), date(2027, 1, 3)]


def test_one_day_trip_has_one_date():
    assert trip_dates(date(2027, 1, 1), date(2027, 1, 1)) == [date(2027, 1, 1)]


def test_prompt_lists_every_date_and_the_budget():
    prompt = build_prompt("Goa", date(2027, 1, 1), date(2027, 1, 3), 2, 30000)

    assert "3 days" in prompt
    assert "2027-01-01, 2027-01-02, 2027-01-03" in prompt
    assert "INR 30,000" in prompt
    assert "accommodation_cost_inr" in prompt  # NEW: the prompt explains where the hotel cost goes
def test_prompt_makes_the_budget_a_hard_limit():
    # Goa, 3 days, 2 travelers, INR 2,000: about INR 333 per person per day
    prompt = build_prompt("Goa", date(2027, 1, 1), date(2027, 1, 3), 2, 2000)

    assert "MUST NOT be more than INR 2,000" in prompt
    assert "about INR 333 per person per day" in prompt

def test_schema_is_accepted_by_openai_strict_mode():
    # OpenAI's strict JSON mode needs every field to be required.
    # This raises an error if the schema can't be converted.
    schema = to_strict_json_schema(ItineraryPlan)

    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(ItineraryPlan.model_fields)


def test_plan_to_text_contains_days_places_and_total():
    text = plan_to_text(FAKE_PLAN)

    assert "Day 1 (2027-01-01): North Goa beaches" in text
    assert "Morning: Swim at Baga Beach (Baga Beach), INR 0" in text
    assert "Stay: INR 3,000" in text  # NEW
    assert "Getting around: INR 500" in text  # NEW
    assert "Estimated total: INR 6,000" in text  # CHANGED: was INR 2,500
    assert "Carry sunscreen." in text