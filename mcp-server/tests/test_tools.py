"""Tests for the MCP tools. They're plain Python functions, so we call them directly."""

import pytest

from server import estimate_trip_cost, search_attractions


def cost(**changes):
    """Call estimate_trip_cost with sensible defaults, overriding any argument."""
    args = {
        "nights": 3,
        "travelers": 2,
        "accommodation_per_night": 2000,
        "food_per_person_per_day": 500,
        "transport_total": 4000,
        "activities_per_person": 1000,
        "budget": 30000,
    }
    args.update(changes)
    return estimate_trip_cost(**args)


# ---------------- estimate_trip_cost ----------------

def test_cost_breakdown_is_correct():
    result = cost()

    assert result["accommodation"] == 6000   # 3 nights x 2000
    assert result["food"] == 4000            # (3 + 1) days x 2 people x 500
    assert result["transport"] == 4000
    assert result["activities"] == 2000      # 2 people x 1000
    assert result["estimated_total"] == 16000
    assert result["remaining_budget"] == 14000
    assert result["within_budget"] is True
    assert result["currency"] == "INR"


def test_over_budget_is_flagged():
    result = cost(budget=10000)

    assert result["within_budget"] is False
    assert result["remaining_budget"] == -6000


def test_exactly_on_budget_counts_as_within():
    result = cost(budget=16000)

    assert result["within_budget"] is True


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"nights": 0}, "Nights"),
        ({"travelers": 0}, "Travelers"),
        ({"budget": -1}, "negative"),
        ({"transport_total": -100}, "negative"),
    ],
)
def test_invalid_cost_input_raises(changes, message):
    with pytest.raises(ValueError, match=message):
        cost(**changes)


# ---------------- search_attractions ----------------

def test_known_destination_returns_attractions():
    result = search_attractions("Goa")

    assert result["count"] == 4
    assert "Baga Beach" in [a["name"] for a in result["attractions"]]


def test_destination_search_ignores_case_and_spaces():
    assert search_attractions("  JAIPUR ")["count"] == 3


def test_unknown_destination_returns_empty_list():
    result = search_attractions("Atlantis")

    assert result["count"] == 0
    assert result["attractions"] == []
    assert "No sample attractions" in result["message"]
