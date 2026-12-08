import os
import secrets
from dataclasses import dataclass, field


def env(name: str, default: str):
    return field(default_factory=lambda: os.environ.get(name, default))


@dataclass(frozen=True)
class Settings:
    db_path: str = env("DB_PATH", "support.db")
    llm_base_url: str = env("LLM_BASE_URL", "http://127.0.0.1:11434/v1")
    llm_api_key: str = env("LLM_API_KEY", "ollama")
    chat_model: str = env("CHAT_MODEL", "llama3.2:3b")
    embed_model: str = env("EMBED_MODEL", "nomic-embed-text")
    jwt_secret: str = field(default_factory=lambda: os.environ.get("JWT_SECRET") or secrets.token_hex(32))
