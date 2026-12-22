"""Tests for storing the city guides with their embeddings (fake embeddings, no OpenAI)."""

from types import SimpleNamespace

import pytest

from app.knowledge.guides import GuideSection, load_guides
from app.knowledge.ingest import embedding_text, ingest
from app.models.guide_chunk import EMBEDDING_DIMENSIONS, GuideChunk


def fake_openai(fail: bool = False):
    """A stand-in for OpenAI(): returns one fake 1536-number vector per input text."""

    def create(model, input):
        if fail:
            raise RuntimeError("OpenAI is down")
        data = [SimpleNamespace(embedding=[i / 100] * EMBEDDING_DIMENSIONS) for i in range(len(input))]
        return SimpleNamespace(data=data)

    return SimpleNamespace(embeddings=SimpleNamespace(create=create))


SECTION = GuideSection(city="Jaipur", title="Amber Fort", text="- Entry ₹200.",
                       checked="2026-12-22", sources=["[Pink City Post](https://example.org)"])


def test_embedding_text_includes_city_and_title():
    assert embedding_text(SECTION) == "Jaipur: Amber Fort\n\n- Entry ₹200."


def test_ingest_stores_one_row_per_section(db_session):
    sections = load_guides()

    stored = ingest(sections, db_session, fake_openai())

    rows = db_session.query(GuideChunk).all()
    assert stored == len(rows) == len(sections)
    assert {row.city for row in rows} == {section.city for section in sections}
    assert len(rows[0].embedding) == EMBEDDING_DIMENSIONS


def test_ingest_again_replaces_instead_of_adding(db_session):
    ingest(load_guides(), db_session, fake_openai())
    ingest([SECTION], db_session, fake_openai())

    rows = db_session.query(GuideChunk).all()
    assert [(row.city, row.title) for row in rows] == [("Jaipur", "Amber Fort")]


def test_a_failed_embedding_call_keeps_the_old_data(db_session):
    ingest([SECTION], db_session, fake_openai())

    with pytest.raises(RuntimeError):
        ingest(load_guides(), db_session, fake_openai(fail=True))

    assert db_session.query(GuideChunk).count() == 1
