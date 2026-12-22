"""Application settings, read once from environment variables."""

import os

from dotenv import load_dotenv

load_dotenv()


def _int_env(name: str, default: int) -> int:
    """Read an environment variable as a number, or use the default."""
    value = os.getenv(name)
    return int(value) if value else default


# Database
DATABASE_URL = os.getenv("DATABASE_URL")

# JWT (used in Step 3)
SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = _int_env("ACCESS_TOKEN_EXPIRE_MINUTES", 1)
REFRESH_TOKEN_EXPIRE_DAYS = _int_env("REFRESH_TOKEN_EXPIRE_DAYS", 7)

# Websites allowed to call this API, comma-separated in the env variable
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,"
         ,
    ).split(",")
    if origin.strip()
]

# AI
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-6.1-terra")
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8001/mcp")
# LLM judge for evals (empty = same model and OpenAI account as the app)
JUDGE_MODEL = os.getenv("JUDGE_MODEL") or OPENAI_MODEL
JUDGE_BASE_URL = os.getenv("JUDGE_BASE_URL") or None  # e.g. https://api.groq.com/openai/v1
JUDGE_API_KEY = os.getenv("JUDGE_API_KEY") or None  # None = use OPENAI_API_KEY
# RAG: the model that turns guide sections and search questions into vectors
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL") or "text-embedding-3-small"