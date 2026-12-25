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
    assert "accommodation_cost_inr" in prompt  # the prompt explains where the hotel cost goes


def test_prompt_asks_for_an_honest_budget():
    # Goa, 3 days, 2 travelers, INR 2,000: about INR 333 per person per day
    prompt = build_prompt("Goa", date(2027, 1, 1), date(2027, 1, 3), 2, 2000)

    assert "keep the trip total within INR 2,000" in prompt
    assert "about INR 333 per person per day" in prompt
    assert "Never assume anything free" in prompt
    assert "set fits_budget to false" in prompt


def test_prompt_says_the_budget_is_for_the_destination_only():
    prompt = build_prompt("Hong Kong", date(2027, 1, 1), date(2027, 1, 4), 1, 60000)

    assert "for costs at the destination only" in prompt
    assert "Travel to and from Hong Kong (flights, long-distance" in prompt
    assert "do not hold money back for it" in prompt


def test_schema_is_accepted_by_openai_strict_mode():
    # OpenAI's strict JSON mode needs every field to be required.
    # This raises an error if the schema can't be converted.
    schema = to_strict_json_schema(ItineraryPlan)

    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(ItineraryPlan.model_fields)

def test_prompt_asks_the_model_to_use_the_travel_guides():
    prompt = build_prompt("Jaipur", date(2027, 1, 1), date(2027, 1, 3), 2, 30000)

    assert "Use search_travel_guide" in prompt
    assert "Indian and foreign" in prompt
    assert "use it instead of your own estimate" in prompt

def test_plan_to_text_contains_days_places_and_total():
    text = plan_to_text(FAKE_PLAN)

    assert "Day 1 (2027-01-01): North Goa beaches" in text
    assert "Morning: Swim at Baga Beach (Baga Beach), INR 0" in text
    assert "Stay: INR 3,000" in text
    assert "Getting around: INR 500" in text
    assert "Estimated total: INR 6,000" in text
    assert "Carry sunscreen." in text
    assert "WARNING" not in text  # FAKE_PLAN fits its budget, so no warning


def test_plan_to_text_warns_when_over_budget():
    text = plan_to_text(FAKE_PLAN.model_copy(update={"fits_budget": False}))

    assert "WARNING: this plan costs more than your budget." in text


def test_plan_to_text_shows_the_total_and_notes_once():
    text = plan_to_text(FAKE_PLAN)

    assert text.count("Estimated total:") == 1
    assert text.count(FAKE_PLAN.budget_notes) == 1