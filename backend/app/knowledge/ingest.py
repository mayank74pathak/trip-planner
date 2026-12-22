"""Embed the city guides and store them in Postgres (pgvector) for RAG search.

Run it after adding or changing a guide:

    python -m app.knowledge.ingest

It replaces everything stored before, so the database always matches the guide files.
"""

from openai import OpenAI
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app import config
from app.knowledge.guides import GuideSection, load_guides
from app.models.guide_chunk import GuideChunk


def embedding_text(section: GuideSection) -> str:
    """The text that gets embedded. Adding the city and title helps a question like
    "Amber Fort ticket price" match, even when the section text only says "Entry"."""
    return f"{section.city}: {section.title}\n\n{section.text}"


def embed(texts: list[str], client: OpenAI) -> list[list[float]]:
    """One embedding (a list of 1536 numbers) per text, in the same order."""
    response = client.embeddings.create(model=config.EMBEDDING_MODEL, input=texts)
    return [item.embedding for item in response.data]


def ingest(sections: list[GuideSection], db: Session, client: OpenAI) -> int:
    """Replace all stored guide chunks with freshly embedded ones.

    The embeddings are created first: if that fails, nothing in the database changes.
    """
    vectors = embed([embedding_text(section) for section in sections], client)

    db.execute(delete(GuideChunk))
    db.add_all(
        GuideChunk(
            city=section.city,
            title=section.title,
            text=section.text,
            sources=section.sources,
            checked=section.checked,
            embedding=vector,
        )
        for section, vector in zip(sections, vectors, strict=True)
    )
    db.commit()
    return len(sections)


def main() -> None:
    from app.database import SessionLocal  # needs DATABASE_URL, so imported only when run

    sections = load_guides()
    with SessionLocal() as db:
        stored = ingest(sections, db, OpenAI())
    cities = sorted({section.city for section in sections})
    print(f"Stored {stored} guide sections for {len(cities)} cities: {', '.join(cities)}")


if __name__ == "__main__":
    main()