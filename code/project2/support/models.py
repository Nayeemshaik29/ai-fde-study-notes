"""Chat with tool calling, and embeddings. A scripted fake makes the tests offline and repeatable."""
import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from typing import Protocol

from openai import OpenAI

from support.config import Settings


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str                     # raw JSON text from the model: never trust it


@dataclass
class Reply:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tokens: int = 0


class Models(Protocol):
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...
    def chat(self, messages: list[dict], tools: list[dict]) -> Reply: ...


class OpenAICompatibleModels:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key,
                             timeout=60, max_retries=2)

    def _embed(self, texts):
        return [d.embedding for d in self.client.embeddings.create(model=self.settings.embed_model, input=texts).data]

    def embed_documents(self, texts):
        return self._embed([f"search_document: {t}" for t in texts])

    def embed_query(self, text):
        return self._embed([f"search_query: {text}"])[0]

    def chat(self, messages, tools):
        extra = {"tools": tools} if tools else {}
        res = self.client.chat.completions.create(model=self.settings.chat_model, messages=messages,
                                                  temperature=0, max_tokens=300, **extra)
        msg = res.choices[0].message
        calls = [ToolCall(c.id, c.function.name, c.function.arguments) for c in (msg.tool_calls or [])]
        return Reply(msg.content or "", calls, res.usage.total_tokens)


class FakeModels:
    """Plays the model's part with fixed rules, so tests exercise OUR code."""

    def embed_documents(self, texts):
        return [self.embed_query(t) for t in texts]

    def embed_query(self, text):
        vec = [0.0] * 128
        for word in re.findall(r"[a-z]{4,}", text.lower()):
            vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % 128] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def chat(self, messages, tools):
        last = messages[-1]
        if last["role"] == "tool":
            return Reply(f"Here is what I found: {last['content']}", tokens=10)
        text = last["content"]
        order = re.search(r"\b[AB]\d{3}\b", text)
        if order and "refund" in text.lower():
            name, args = "request_refund", {"order_id": order[0], "reason": text}
        elif order:
            name, args = "get_order", {"order_id": order[0]}
        elif "human" in text.lower():
            name, args = "create_ticket", {"summary": text}
        else:
            name, args = "search_policy", {"query": text}
        return Reply(tool_calls=[ToolCall("call-1", name, json.dumps(args))], tokens=10)
