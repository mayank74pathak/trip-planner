"""Tests for retrying when the MCP server can't be reached."""

import asyncio
from datetime import date
from unittest.mock import AsyncMock

import anyio
import httpx
import pytest

from app.services import itinerary_service
from app.services.itinerary_service import generate_itinerary, is_connection_error
from tests.test_graders import good_plan

TRIP = ("Goa", date(2027, 1, 1), date(2027, 1, 3), 2, 30000)


def wrapped(error: Exception) -> ExceptionGroup:
    """How the MCP library delivers errors: inside nested ExceptionGroups."""
    return ExceptionGroup("unhandled errors in a TaskGroup", [ExceptionGroup("inner", [error])])


@pytest.fixture
def fake_ai(monkeypatch):
    monkeypatch.setattr(itinerary_service, "RETRY_DELAY_SECONDS", 0)  # no waiting in tests
    fake = AsyncMock()
    monkeypatch.setattr(itinerary_service, "generate_with_mcp", fake)
    return fake


def test_connection_errors_are_recognised_inside_exception_groups():
    assert is_connection_error(wrapped(httpx.ConnectTimeout("timed out")))
    assert is_connection_error(wrapped(anyio.BrokenResourceError()))
    assert is_connection_error(httpx.ConnectError("refused"))
    assert not is_connection_error(wrapped(ValueError("bad itinerary")))


def test_a_connection_blip_is_retried_once(fake_ai):
    fake_ai.side_effect = [wrapped(httpx.ConnectTimeout("timed out")), good_plan()]

    plan = asyncio.run(generate_itinerary(*TRIP))

    assert plan.estimated_total_cost_inr == 12600
    assert fake_ai.call_count == 2


def test_other_errors_are_not_retried(fake_ai):
    fake_ai.side_effect = RuntimeError("OpenAI did not return a valid itinerary.")

    with pytest.raises(RuntimeError):
        asyncio.run(generate_itinerary(*TRIP))
    assert fake_ai.call_count == 1  # retrying would only cost money


def test_gives_up_after_the_second_connection_failure(fake_ai):
    fake_ai.side_effect = [wrapped(httpx.ConnectTimeout("timed out"))] * 2

    with pytest.raises(ExceptionGroup):
        asyncio.run(generate_itinerary(*TRIP))
    assert fake_ai.call_count == 2