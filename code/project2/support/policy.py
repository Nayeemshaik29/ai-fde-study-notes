"""Small RAG over policy files: one chunk per '##' section, vectors held in memory."""
import pathlib
import re

from support.models import Models


class PolicyIndex:
    def __init__(self, folder: pathlib.Path, models: Models):
        self.models = models
        self.chunks: list[dict] = []
        for path in sorted(folder.glob("*.md")):
            for block in re.split(r"(?m)^## ", path.read_text())[1:]:
                section, _, body = block.partition("\n")
                self.chunks.append({"source": path.name, "section": section.strip(), "text": body.strip()})
        self.vectors = models.embed_documents([f"{c['section']}: {c['text']}" for c in self.chunks])

    def search(self, query: str, k: int = 2) -> list[dict]:
        q = self.models.embed_query(query)
        # Vectors are length 1, so the dot product is the cosine similarity.
        scored = sorted(((sum(a * b for a, b in zip(q, v)), i) for i, v in enumerate(self.vectors)), reverse=True)
        return [self.chunks[i] for _, i in scored[:k]]
