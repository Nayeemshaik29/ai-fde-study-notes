"""Settings come from environment variables. Safe local defaults; no secrets in code."""
import os
import secrets
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=lambda: os.environ.get(
        "DATABASE_URL", "postgresql://postgres:dev@127.0.0.1:5499/notes"))
    llm_base_url: str = field(default_factory=lambda: os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1"))
    llm_api_key: str = field(default_factory=lambda: os.environ.get("LLM_API_KEY", "ollama"))
    chat_model: str = field(default_factory=lambda: os.environ.get("CHAT_MODEL", "llama3.2:3b"))
    embed_model: str = field(default_factory=lambda: os.environ.get("EMBED_MODEL", "nomic-embed-text"))
    jwt_secret: str = field(default_factory=lambda: os.environ.get("JWT_SECRET") or secrets.token_hex(32))
    min_similarity: float = field(default_factory=lambda: float(os.environ.get("MIN_SIMILARITY", "0.55")))
    schema: str = field(default_factory=lambda: os.environ.get("KB_SCHEMA", "kb"))
