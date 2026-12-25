"""Tests for the travel guide search tool, with a fake embedding and a fake database."""

import asyncio

import guide_search
from guide_search import normalize_city, search, to_pgvector

SECTION = {
    "title": "Amber Fort (Amer Fort)",
    "text": "- Entry from 1 January 2026: ₹200 for Indian visitors, ₹1,000 for foreign visitors.",
    "sources": ["[Pink City Post](https://example.org)"],
    "checked": "2026-12-22",
}


async def fake_embed(question):
    return [0.1, 0.2, 0.3]


def fake_find(sections):
    """A fake database search that records what it was asked."""
    calls = []

    async def find(city, embedding):
        calls.append((city, embedding))
        return sections

    find.calls = calls
    return find


def test_normalize_city_handles_extra_words_case_and_aliases():
    assert normalize_city("Jaipur") == "jaipur"
    assert normalize_city("  JAIPUR, Rajasthan ") == "jaipur"
    assert normalize_city("Cochin") == "kochi"
    assert normalize_city("Fort Kochi") == "kochi"


def test_to_pgvector_uses_pgvector_text_format():
    assert to_pgvector([0.1, 2, -3.5]) == "[0.1,2,-3.5]"


def test_database_url_drops_the_sqlalchemy_driver_name(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://trip:trip@db:5432/trip_planner")
    assert guide_search.database_url() == "postgresql://trip:trip@db:5432/trip_planner"


def test_search_returns_the_city_sections_with_sources():
    find = fake_find([SECTION])

    result = asyncio.run(search("Jaipur, Rajasthan", "Amber Fort entry fee", fake_embed, find))

    assert result["found"] is True
    assert result["results"] == [SECTION]
    assert find.calls == [("jaipur", [0.1, 0.2, 0.3])]  # filtered by the normalized city


def test_search_says_honestly_when_there_is_no_guide():
    result = asyncio.run(search("Hong Kong", "Peak Tram price", fake_embed, fake_find([])))

    assert result["found"] is False
    assert "No verified guide" in result["message"]


def test_the_tool_is_registered_with_a_useful_description():
    from server import mcp

    tools = {tool.name: tool for tool in asyncio.run(mcp.list_tools())}
    assert "search_travel_guide" in tools
    assert "Indian and foreign" in tools["search_travel_guide"].description