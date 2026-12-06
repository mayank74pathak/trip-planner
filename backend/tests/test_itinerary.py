"""Itinerary tests. OpenAI and the MCP server are replaced with fakes,
so these tests are free, fast and work without internet."""

from unittest.mock import AsyncMock

import pytest
from openai import OpenAIError

FAKE_ITINERARY = "Day 1: Baga Beach\nDay 2: Fort Aguada"


@pytest.fixture
def fake_ai(monkeypatch):
    """Replace the real AI call with a fake that returns FAKE_ITINERARY."""
    fake = AsyncMock(return_value=FAKE_ITINERARY)
    # Patch the name the route actually uses (where it's imported, not where it's defined)
    monkeypatch.setattr("app.routes.trips.generate_itinerary", fake)
    return fake


def test_generate_itinerary_saves_and_returns_it(client, auth_headers, trip, fake_ai):
    response = client.post(f"/trips/{trip['id']}/generate-itinerary", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["itinerary"] == FAKE_ITINERARY

    saved = client.get(f"/trips/{trip['id']}/itinerary", headers=auth_headers)
    assert saved.json()["itinerary"] == FAKE_ITINERARY


def test_generate_itinerary_sends_trip_details_to_ai(client, auth_headers, trip, fake_ai):
    client.post(f"/trips/{trip['id']}/generate-itinerary", headers=auth_headers)

    fake_ai.assert_awaited_once_with(
        destination="Goa",
        start_date=trip["start_date"],
        end_date=trip["end_date"],
        travelers=2,
        budget=30000.0,
    )


def test_regenerating_replaces_the_itinerary(client, auth_headers, trip, fake_ai):
    first = client.post(f"/trips/{trip['id']}/generate-itinerary", headers=auth_headers)

    fake_ai.return_value = "A brand new plan"
    second = client.post(f"/trips/{trip['id']}/generate-itinerary", headers=auth_headers)

    # Same row updated, not a second itinerary
    assert second.json()["itinerary_id"] == first.json()["itinerary_id"]
    saved = client.get(f"/trips/{trip['id']}/itinerary", headers=auth_headers)
    assert saved.json()["itinerary"] == "A brand new plan"


def test_get_itinerary_before_generating_returns_404(client, auth_headers, trip):
    response = client.get(f"/trips/{trip['id']}/itinerary", headers=auth_headers)

    assert response.status_code == 404


def test_empty_ai_response_returns_502(client, auth_headers, trip, fake_ai):
    fake_ai.return_value = "   "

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
