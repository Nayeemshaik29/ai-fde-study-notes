"""One place for model access. Defaults to a free local Ollama server.
Point it at any OpenAI-compatible endpoint with environment variables:
  LLM_BASE_URL, LLM_API_KEY, CHAT_MODEL, EMBED_MODEL
"""
import os

from openai import OpenAI

CHAT_MODEL = os.environ.get("CHAT_MODEL", "llama3.2:3b")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")

client = OpenAI(
    base_url=os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1"),
    api_key=os.environ.get("LLM_API_KEY", "ollama"),   # Ollama ignores the value
    timeout=120,
    max_retries=2,
)


def chat(messages: list[dict], **options):
    options.setdefault("temperature", 0)
    return client.chat.completions.create(model=CHAT_MODEL, messages=messages, **options)


def embed(texts: list[str]) -> list[list[float]]:
    return [d.embedding for d in client.embeddings.create(model=EMBED_MODEL, input=texts).data]
