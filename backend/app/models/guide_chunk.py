from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, Column, Integer, String, Text

from app.database import Base

# text-embedding-3-small returns 1536 numbers per text. The column size is fixed in the
# database, so a model with a different size needs a new migration.
EMBEDDING_DIMENSIONS = 1536


class GuideChunk(Base):
    """One section of a city guide, with its embedding, for RAG search."""

    __tablename__ = "guide_chunks"

    id = Column(Integer, primary_key=True)
    city = Column(String(100), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    text = Column(Text, nullable=False)
    sources = Column(JSON, nullable=False)  # the section's source links
    checked = Column(String(10), nullable=False)  # when the guide was checked (YYYY-MM-DD)
    embedding = Column(Vector(EMBEDDING_DIMENSIONS), nullable=False)