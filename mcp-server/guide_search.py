"""RAG search over the verified city guides stored in Postgres (pgvector).

The backend's ingest script (python -m app.knowledge.ingest) embeds each guide section
and stores it in the guide_chunks table. This module answers a question about one
destination: it embeds the question and returns the closest sections of that city's
guide, each with its sources.
"""

import os
from collections.abc import Awaitable, Callable

import psycopg
from openai import AsyncOpenAI

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL") or "text-embedding-3-small"
RESULTS = 3

# Other names people use for the same city
CITY_ALIASES = {"cochin": "kochi", "fort kochi": "kochi", "amer": "jaipur"}

# <=> is pgvector's cosine distance: 0 means the same meaning, larger means less related.
# The WHERE clause is the metadata filter: only this city's guide is searched.
SEARCH_SQL = """
    SELECT title, text, sources, checked
    FROM guide_chunks
    WHERE lower(city) = %s
    ORDER BY embedding <=> %s::vector
    LIMIT %s
"""


def normalize_city(destination: str) -> str:
    """'Jaipur, Rajasthan' -> 'jaipur'; 'Cochin' -> 'kochi'."""
    city = destination.split(",")[0].strip().lower()
    return CITY_ALIASES.get(city, city)


def database_url() -> str:
    # The backend's URL names its driver ("postgresql+psycopg://"); plain psycopg doesn't
    return os.getenv("DATABASE_URL", "").replace("postgresql+psycopg://", "postgresql://")


def to_pgvector(embedding: list[float]) -> str:
    """pgvector's text format: '[0.1,0.2,...]'."""
    return "[" + ",".join(str(value) for value in embedding) + "]"


async def embed_question(question: str) -> list[float]:
    async with AsyncOpenAI() as client:
        response = await client.embeddings.create(model=EMBEDDING_MODEL, input=question)
    return response.data[0].embedding


async def find_sections(city: str, embedding: list[float], limit: int = RESULTS) -> list[dict]:
    async with await psycopg.AsyncConnection.connect(database_url()) as conn:
        cursor = await conn.execute(SEARCH_SQL, (city, to_pgvector(embedding), limit))
        rows = await cursor.fetchall()
    return [
        {"title": title, "text": text, "sources": sources, "checked": checked}
        for title, text, sources, checked in rows
    ]


async def search(
    destination: str,
    question: str,
    embed: Callable[[str], Awaitable[list[float]]] = embed_question,
    find: Callable[[str, list[float]], Awaitable[list[dict]]] = find_sections,
) -> dict:
    """Search one destination's guide. `embed` and `find` can be replaced in tests."""
    city = normalize_city(destination)
    sections = await find(city, await embed(question))

    if not sections:
        return {
            "found": False,
            "destination": destination,
            "message": (
                "No verified guide for this destination. Use general knowledge and treat "
                "prices, opening days and fees as estimates to check."
            ),
        }
    return {
        "found": True,
        "destination": destination,
        "results": sections,
        "note": (
            "Facts from verified guides, with sources. Prefer them over memory, and keep "
            "prices for Indian and foreign visitors separate."
        ),
    }