"""Itinerary tests. OpenAI and the MCP server are replaced with fakes,
so these tests are free, fast and work without internet."""

from datetime import date
from unittest.mock import AsyncMock

import pytest
from openai import OpenAIError

from app.schemas.itinerary import Activity, DayPlan, ItineraryPlan
from app.services.itinerary_format import plan_to_text

FAKE_PLAN = ItineraryPlan(
    summary="Three relaxed days of beaches and forts in Goa.",
    days=[
        DayPlan(
            day_number=1,
            date="2027-01-01",
            theme="North Goa beaches",
            activities=[
                Activity(
                    time_of_day="morning",
                    title="Swim at Baga Beach",
                    place="Baga Beach",
                    description="Start the trip with a swim.",
                    estimated_cost_inr=0,
                ),
                Activity(
                    time_of_day="evening",
                    title="Seafood dinner",
                    place="Britto's",
                    description="Dinner by the sea.",
                    estimated_cost_inr=2500,
                ),
            ],
            accommodation_cost_inr=3000,
            transport_cost_inr=500,
            estimated_day_cost_inr=6000,
        
        ),
    ],
    estimated_total_cost_inr=6000,
    fits_budget=True,
    budget_notes="Well within budget.",
    tips=["Carry sunscreen."],
)
FAKE_ITINERARY = plan_to_text(FAKE_PLAN)


@pytest.fixture
def fake_ai(monkeypatch):
    """Replace the real AI call with a fake that returns FAKE_ITINERARY."""
    fake = AsyncMock(return_value=FAKE_PLAN)
    # Patch the name the route actually uses (where it's imported, not where it's defined)
    monkeypatch.setattr("app.routes.trips.generate_itinerary", fake)
    return fake


def test_generate_itinerary_saves_and_returns_it(client, auth_headers, trip, fake_ai):
    response = client.post(f"/trips/{trip['id']}/generate-itinerary", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["itinerary"] == FAKE_ITINERARY
    assert response.json()["plan"] == FAKE_PLAN.model_dump(mode="json")

    saved = client.get(f"/trips/{trip['id']}/itinerary", headers=auth_headers)
    assert saved.json()["itinerary"] == FAKE_ITINERARY
    assert saved.json()["plan"]["days"][0]["activities"][0]["place"] == "Baga Beach"


def test_generate_itinerary_sends_trip_details_to_ai(client, auth_headers, trip, fake_ai):
    client.post(f"/trips/{trip['id']}/generate-itinerary", headers=auth_headers)

    fake_ai.assert_awaited_once_with(
        destination="Goa",
        start_date=date.fromisoformat(trip["start_date"]),
        end_date=date.fromisoformat(trip["end_date"]),
        travelers=2,
        budget=30000.0,
    )


def test_regenerating_replaces_the_itinerary(client, auth_headers, trip, fake_ai):
    first = client.post(f"/trips/{trip['id']}/generate-itinerary", headers=auth_headers)

    new_plan = FAKE_PLAN.model_copy(update={"summary": "A brand new plan"})
    fake_ai.return_value = new_plan
    second = client.post(f"/trips/{trip['id']}/generate-itinerary", headers=auth_headers)

    # Same row updated, not a second itinerary
    assert second.json()["itinerary_id"] == first.json()["itinerary_id"]
    saved = client.get(f"/trips/{trip['id']}/itinerary", headers=auth_headers)
    assert saved.json()["plan"]["summary"] == "A brand new plan"


def test_get_itinerary_before_generating_returns_404(client, auth_headers, trip):
    response = client.get(f"/trips/{trip['id']}/itinerary", headers=auth_headers)

    assert response.status_code == 404


def test_empty_ai_response_returns_502(client, auth_headers, trip, fake_ai):
    fake_ai.return_value = FAKE_PLAN.model_copy(update={"days": []})

    response = client.post(f"/trips/{trip['id']}/generate-itinerary", headers=auth_headers)

    assert response.status_code == 502


def test_openai_error_returns_502(client, auth_headers, trip, fake_ai):
    fake_ai.side_effect = OpenAIError("rate limited")

    response = client.post(f"/trips/{trip['id']}/generate-itinerary", headers=auth_headers)

    assert response.status_code == 502
    assert "AI provider" in response.json()["detail"]


def test_mcp_server_down_returns_502(client, auth_headers, trip, fake_ai):
    fake_ai.side_effect = ConnectionError("MCP server unreachable")

    response = client.post(f"/trips/{trip['id']}/generate-itinerary", headers=auth_headers)

    assert response.status_code == 502
    assert "MCP" in response.json()["detail"]


def test_deleting_trip_also_deletes_itinerary(client, auth_headers, trip, fake_ai, db_session):
    from app.models.itinerary import Itinerary

    client.post(f"/trips/{trip['id']}/generate-itinerary", headers=auth_headers)
    client.delete(f"/trips/{trip['id']}", headers=auth_headers)

    assert db_session.query(Itinerary).count() == 0


def test_cannot_generate_for_another_users_trip(client, trip, fake_ai):
    from tests.conftest import register_and_login

    other = register_and_login(client, email="other@example.com")
    other_headers = {"Authorization": f"Bearer {other['access_token']}"}

    response = client.post(f"/trips/{trip['id']}/generate-itinerary", headers=other_headers)

    assert response.status_code == 404
    fake_ai.assert_not_awaited()  # no OpenAI money spent on someone else's trip
