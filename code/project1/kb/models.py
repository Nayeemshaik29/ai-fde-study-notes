"""Model access behind a small interface, so tests can use a fake and production can swap providers."""
import hashlib
import math
import re
from typing import Protocol

from openai import OpenAI

from kb.config import Settings


class Models(Protocol):
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...
    def complete(self, system: str, user: str) -> tuple[str, int, int]: ...   # text, tokens in, tokens out


class OpenAICompatibleModels:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key,
                             timeout=60, max_retries=2)

    def _embed(self, texts: list[str]) -> list[list[float]]:
        data = self.client.embeddings.create(model=self.settings.embed_model, input=texts).data
        return [d.embedding for d in data]

    def embed_documents(self, texts):              # prefixes are specific to nomic-embed-text
        return self._embed([f"search_document: {t}" for t in texts])

    def embed_query(self, text):
        return self._embed([f"search_query: {text}"])[0]

    def complete(self, system, user):
        reply = self.client.chat.completions.create(
            model=self.settings.chat_model, temperature=0, max_tokens=250,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        return (reply.choices[0].message.content or "", reply.usage.prompt_tokens,
                reply.usage.completion_tokens)


class FakeModels:
    """Deterministic and offline: word-hash embeddings, and an 'LLM' that quotes source 1."""
    DIM = 256

    def _vector(self, text: str) -> list[float]:
        vec = [0.0] * self.DIM
        for word in re.findall(r"[a-z0-9]{3,}", text.lower()):
            vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % self.DIM] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts):
        return [self._vector(t) for t in texts]

    def embed_query(self, text):
        return self._vector(text)

    def complete(self, system, user):
        first = user.split("[1] ", 1)[1].split("\n", 1)[0]
        return f"{first} [1]", len(user.split()), len(first.split())
